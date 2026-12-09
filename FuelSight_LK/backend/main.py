"""Local research demonstration API. Not a public production service."""
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from datetime import datetime,timedelta,timezone
import hashlib,hmac,secrets,sqlite3,json,os,math,threading
import numpy as np
import pandas as pd
from fastapi import FastAPI,HTTPException,Depends,Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from xgboost import XGBClassifier
import shap
from backend.research import ROOT,GRADES,FEATURES,LABELS,START,predict_probs
DB=Path(os.getenv('FUELSIGHT_DB',str(ROOT/'data/demo.sqlite3'))); MODEL=None; META=None; EXPLAINER=None; LOCK=threading.Lock()
@contextmanager
def db():
    DB.parent.mkdir(parents=True,exist_ok=True); conn=sqlite3.connect(DB,timeout=15); conn.row_factory=sqlite3.Row; conn.execute('PRAGMA foreign_keys=ON')
    try:
        yield conn; conn.commit()
    except: conn.rollback(); raise
    finally:conn.close()
def hashpass(p,salt):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),250000).hex()
def now(c):return datetime.fromisoformat(c.execute("SELECT value FROM settings WHERE key='clock'").fetchone()[0])
def iso(t):return t.isoformat(timespec='seconds')
def audit(c,user,action,sid,grade,detail):c.execute('INSERT INTO audit(actor,action,station_id,grade,detail,timestamp) VALUES(?,?,?,?,?,?)',(user['username'],action,sid,grade,detail,iso(now(c))))
def init():
    global MODEL,META,EXPLAINER
    META=json.loads((ROOT/'models/metadata.json').read_text()); MODEL=XGBClassifier(n_jobs=2); MODEL.load_model(ROOT/'models/stockout.json'); MODEL.set_params(n_jobs=2); EXPLAINER=shap.TreeExplainer(MODEL)
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY,salt TEXT NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL,station_id TEXT); CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,username TEXT REFERENCES users(username),expires TEXT NOT NULL); CREATE TABLE IF NOT EXISTS inventory(station_id TEXT,station_name TEXT,area TEXT,grade TEXT,grade_code INTEGER,offered INTEGER,capacity INTEGER,stock REAL,updated_at TEXT,mean_hourly_sales REAL,recent_hourly_sales REAL,alternative_km REAL,depot_km REAL,PRIMARY KEY(station_id,grade)); CREATE TABLE IF NOT EXISTS deliveries(id INTEGER PRIMARY KEY,station_id TEXT,grade TEXT,litres REAL,expected_at TEXT,status TEXT,arrived_at TEXT,FOREIGN KEY(station_id,grade) REFERENCES inventory(station_id,grade)); CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,action TEXT,station_id TEXT,grade TEXT,detail TEXT,timestamp TEXT);''')
        if c.execute('SELECT COUNT(*) FROM inventory').fetchone()[0]:return
        clock=datetime.fromisoformat(META['demo_timestamp']); c.execute('INSERT INTO settings VALUES(?,?)',('clock',iso(clock))); cat=pd.read_csv(ROOT/'data/stations.csv'); snap=pd.read_csv(ROOT/'data/demo_snapshot.csv').set_index(['station_id','grade'])
        for r in cat.to_dict('records'):
            s=snap.loc[(r['station_id'],r['grade'])] if r['offered'] else None
            c.execute('INSERT INTO inventory VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(r['station_id'],r['station_name'],r['area'],r['grade'],r['grade_code'],int(r['offered']),r['capacity'],float(s.observed_stock) if s is not None else None,iso(clock-timedelta(hours=float(s.update_age_hours))) if s is not None else None,float(s.mean_hourly_sales) if s is not None else 0,float(s.recent_hourly_sales) if s is not None else 0,r['alternative_km'],r['depot_km']))
            if s is not None and s.planned_arrival_hour>=0:c.execute('INSERT INTO deliveries(station_id,grade,litres,expected_at,status) VALUES(?,?,?,?,?)',(r['station_id'],r['grade'],float(s.planned_litres),iso(START.to_pydatetime()+timedelta(hours=float(s.planned_arrival_hour))),'scheduled'))
        for username,pw,role,sid in [('admin','AdminDemo!2026','admin',None)]+[(f'operator{i:02}','OperatorDemo!2026','operator',f'FS{i:02}') for i in range(1,11)]:
            salt=secrets.token_hex(16); c.execute('INSERT INTO users VALUES(?,?,?,?,?)',(username,salt,hashpass(pw,salt),role,sid))
@asynccontextmanager
async def lifespan(app):init(); yield
app=FastAPI(title='FuelSight LK',version='1.0.0',lifespan=lifespan)
class Login(BaseModel):username:str=Field(max_length=80); password:str=Field(max_length=128)
class Stock(BaseModel):station_id:str; grade:str; litres:float=Field(ge=0,allow_inf_nan=False)
class Delivery(BaseModel):station_id:str; grade:str; litres:float=Field(gt=0,allow_inf_nan=False); hours_from_now:int=Field(ge=1,le=168); status:str='scheduled'
class Clock(BaseModel):hours:int=Field(ge=1,le=168)
def user(authorization:str|None=Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '):raise HTTPException(401,'Sign in required')
    digest=hashlib.sha256(authorization[7:].encode()).hexdigest()
    with db() as c:r=c.execute('SELECT u.username,u.role,u.station_id FROM sessions s JOIN users u ON s.username=u.username WHERE s.token_hash=? AND s.expires>?',(digest,iso(datetime.now(timezone.utc).replace(tzinfo=None)))).fetchone()
    if not r:raise HTTPException(401,'Session expired or invalid')
    return dict(r)
def admin(u=Depends(user)):
    if u['role']!='admin':raise HTTPException(403,'Administrator access required')
    return u
def permit(u,sid):
    if u['role']!='admin' and u['station_id']!=sid:raise HTTPException(403,'This station is not assigned to you')
def inventory_row(c,sid,grade):
    r=c.execute('SELECT * FROM inventory WHERE station_id=? AND grade=?',(sid,grade)).fetchone()
    if not r:raise HTTPException(404,'Station or grade not found')
    if not r['offered']:raise HTTPException(400,'Fuel grade is not offered')
    return r
def delivery_for(c,r):
    return c.execute("SELECT * FROM deliveries WHERE station_id=? AND grade=? ORDER BY CASE WHEN status IN ('scheduled','estimated') THEN 0 ELSE 1 END, CASE WHEN status IN ('scheduled','estimated') THEN expected_at END ASC,id DESC LIMIT 1",(r['station_id'],r['grade'])).fetchone()
def rows(c):
    t=now(c); result=[]
    for rr in c.execute('SELECT * FROM inventory ORDER BY station_id,grade_code'):
        r=dict(rr); d=delivery_for(c,r); age=(t-datetime.fromisoformat(r['updated_at'])).total_seconds()/3600 if r['updated_at'] else None
        state='not offered' if not r['offered'] else 'unknown' if r['stock'] is None or age is None or age>12 else 'available' if r['stock']>0 else 'unavailable'
        result.append({**r,'status':state,'age_hours':age,'delivery':dict(d) if d else None})
    return result,t
def feature(r,t):
    d=r['delivery']; pending=d and d['status'] in ('scheduled','estimated'); eta=max(0,(datetime.fromisoformat(d['expected_at'])-t).total_seconds()/3600) if pending else 168
    return [r['stock'],r['capacity'],r['mean_hourly_sales'],r['recent_hourly_sales'],eta,d['litres'] if pending else 0,r['age_hours'],math.sin(2*math.pi*t.hour/24),math.cos(2*math.pi*t.hour/24),int(t.weekday()>=5),r['grade_code'],r['alternative_km']]
@app.get('/api/health')
def health():return {'status':'ok','model_loaded':MODEL is not None,'mode':'simulation'}
@app.post('/api/login')
def login(body:Login):
    with db() as c:
        r=c.execute('SELECT * FROM users WHERE username=?',(body.username.strip().lower(),)).fetchone()
        if not r or not hmac.compare_digest(hashpass(body.password,r['salt']),r['password_hash']):raise HTTPException(401,'Invalid username or password')
        token=secrets.token_urlsafe(32); c.execute('DELETE FROM sessions WHERE expires<=?',(iso(datetime.now(timezone.utc).replace(tzinfo=None)),)); c.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),r['username'],iso(datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(hours=8))))
        return {'token':token,'user':{k:r[k] for k in ('username','role','station_id')}}
@app.post('/api/logout')
def logout(authorization:str=Header(),u=Depends(user)):
    with db() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(authorization[7:].encode()).hexdigest(),))
    return {'ok':True}
@app.get('/api/public')
def public():
    with db() as c:rs,t=rows(c)
    return {'clock':iso(t),'mode':'simulation','grades':GRADES,'records':[{k:r[k] for k in ('station_id','station_name','area','grade','offered','status','updated_at','age_hours','delivery')} for r in rs]}
@app.get('/api/inventory')
def inventory(u=Depends(user)):
    with db() as c:rs,t=rows(c); ds=[dict(x) for x in c.execute('SELECT * FROM deliveries ORDER BY id DESC')]; logs=[dict(x) for x in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')]
    filt=lambda r:u['role']=='admin' or r['station_id']==u['station_id']
    return {'clock':iso(t),'records':[r for r in rs if filt(r)],'deliveries':[r for r in ds if filt(r)],'audit':[r for r in logs if filt(r)]}
@app.post('/api/stock')
def stock(body:Stock,u=Depends(user)):
    permit(u,body.station_id)
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); r=inventory_row(c,body.station_id,body.grade)
        if body.litres>r['capacity']:raise HTTPException(400,'Stock cannot exceed tank capacity')
        c.execute('UPDATE inventory SET stock=?,updated_at=? WHERE station_id=? AND grade=?',(body.litres,iso(now(c)),body.station_id,body.grade)); audit(c,u,'stock correction',body.station_id,body.grade,f'{r["stock"]} → {body.litres} L')
    return {'ok':True}
@app.post('/api/deliveries')
def schedule(body:Delivery,u=Depends(user)):
    permit(u,body.station_id)
    if body.status not in ('scheduled','estimated'):raise HTTPException(400,'Use scheduled or estimated')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); r=inventory_row(c,body.station_id,body.grade)
        if body.litres>r['capacity']:raise HTTPException(400,'Delivery exceeds tank capacity')
        if c.execute("SELECT 1 FROM deliveries WHERE station_id=? AND grade=? AND status IN ('scheduled','estimated')",(body.station_id,body.grade)).fetchone():raise HTTPException(409,'Complete the pending delivery before scheduling another')
        c.execute('INSERT INTO deliveries(station_id,grade,litres,expected_at,status) VALUES(?,?,?,?,?)',(body.station_id,body.grade,body.litres,iso(now(c)+timedelta(hours=body.hours_from_now)),body.status)); audit(c,u,'delivery scheduled',body.station_id,body.grade,f'{body.litres} L; {body.status}')
    return {'ok':True}
@app.post('/api/deliveries/{id}/arrive')
def arrive(id:int,u=Depends(user)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); d=c.execute('SELECT * FROM deliveries WHERE id=?',(id,)).fetchone()
        if not d:raise HTTPException(404,'Delivery not found')
        permit(u,d['station_id']); r=inventory_row(c,d['station_id'],d['grade'])
        if d['status']=='arrived':raise HTTPException(409,'Delivery already recorded')
        if r['stock']+d['litres']>r['capacity']:raise HTTPException(400,'Insufficient tank capacity; correct measured stock first')
        t=iso(now(c)); c.execute('UPDATE inventory SET stock=stock+?,updated_at=? WHERE station_id=? AND grade=?',(d['litres'],t,d['station_id'],d['grade'])); c.execute("UPDATE deliveries SET status='arrived',arrived_at=? WHERE id=?",(t,id)); audit(c,u,'delivery arrived',d['station_id'],d['grade'],f'{d["litres"]} L')
    return {'ok':True}
@app.post('/api/clock')
def advance(body:Clock,u=Depends(admin)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); c.execute("UPDATE settings SET value=? WHERE key='clock'",(iso(now(c)+timedelta(hours=body.hours)),)); audit(c,u,'clock advanced','ALL','ALL',f'{body.hours} hours; no automatic stock or delivery changes')
    return {'ok':True}
@app.get('/api/predictions')
def predictions(u=Depends(admin)):
    with db() as c:rs,t=rows(c)
    rs=[r for r in rs if r['offered'] and r['stock'] is not None]; X=np.array([feature(r,t) for r in rs]);
    with LOCK:p=predict_probs(MODEL,META,X)
    result=[]
    for r,prob in zip(rs,p):
        pending=r['delivery'] and r['delivery']['status'] in ('scheduled','estimated'); eligible=not pending and r['stock']<.8*r['capacity']; result.append({**r,'risk':float(prob),'warning':bool(prob>=META['thresholds']['XGBoost']),'priority':float(.55*prob+.40*(1-r['stock']/r['capacity'])+.05*r['alternative_km']/25) if eligible else None,'eligible':bool(eligible)})
    return {'clock':iso(t),'threshold':META['thresholds']['XGBoost'],'records':sorted(result,key=lambda r:-(r['priority'] if r['priority'] is not None else -1))}
@app.get('/api/explain/{station_id}/{grade}')
def explain(station_id:str,grade:str,u=Depends(admin)):
    with db() as c:rs,t=rows(c)
    r=next((r for r in rs if r['station_id']==station_id and r['grade']==grade and r['offered']),None)
    if not r:raise HTTPException(404,'Offered grade not found')
    X=np.array([feature(r,t)])
    with LOCK:
        values=EXPLAINER.shap_values(X)[0]; p=predict_probs(MODEL,META,X)[0]; base=float(EXPLAINER.expected_value); margin=float(MODEL.predict(X,output_margin=True)[0])
    return {'risk':float(p),'base_margin':base,'raw_margin':margin,'contributions':sorted([{'feature':f,'label':l,'value':float(x),'shap':float(v)} for f,l,x,v in zip(FEATURES,LABELS,X[0],values)],key=lambda r:-abs(r['shap'])),'note':'SHAP explains raw model log-odds, not causality or percentage points. Risk is separately calibrated.'}
@app.get('/api/research')
def research():return json.loads((ROOT/'outputs/research_report.json').read_text())
@app.get('/api/download/{name}')
def download(name:str):
    allowed={'prediction_metrics.csv','replenishment_runs.csv','replenishment_summary.csv','research_report.json','test_predictions.csv.gz','calibration.csv'}
    if name not in allowed:raise HTTPException(404,'File not found')
    return FileResponse(ROOT/'outputs'/name,filename=name)
app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')
