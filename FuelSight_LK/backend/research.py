"""Seeded synthetic simulation; no actual station records."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, f1_score, brier_score_loss, roc_auc_score, average_precision_score, confusion_matrix
from xgboost import XGBClassifier
ROOT=Path(__file__).resolve().parents[1]
GRADES=['Petrol 92','Petrol 95','Auto Diesel','Super Diesel']
FEATURES=['observed_stock','capacity','mean_hourly_sales','recent_hourly_sales','hours_to_delivery','planned_litres','update_age_hours','hour_sin','hour_cos','weekend','grade_code','alternative_km']
LABELS=['Reported stock (L)','Tank capacity (L)','Historical hourly sales (L)','Recent hourly sales (L)','Hours to planned delivery','Planned delivery (L)','Age of stock update (h)','Hour (sin)','Hour (cos)','Weekend','Fuel grade','Alternative station distance (km)']
START=pd.Timestamp('2025-01-01'); SCENARIOS=['normal','surge','delays','missing','combined']
def catalog():
    rng=np.random.default_rng(42); rows=[]
    for i in range(10):
        for g,grade in enumerate(GRADES):
            offered=g in (0,2) or (i+g)%3!=0
            rows.append(dict(station_id=f'FS{i+1:02}',station_name=f'Fictional Station {i+1:02}',area=['Palawatta area','Walallawita area','Meegahathenna area'][i%3],grade=grade,grade_code=g,offered=offered,capacity=int(rng.choice([4000,6000,8000,10000])) if offered else 0,base_rate=round(float(rng.uniform(19,54)*(1 if g in (0,2) else .48)),2) if offered else 0,alternative_km=round(3+(i*3.7)%22,1),depot_km=round(15+(i*6.2)%46,1)))
    return pd.DataFrame(rows)
def exogenous(seed,days,scenario):
    rng=np.random.default_rng(seed); c=catalog().query('offered').reset_index(drop=True); n=len(c); T=days*24; h=np.arange(T)
    daily=.60+.82*np.exp(-((h%24-11)/5)**2)+.62*np.exp(-((h%24-17)/4)**2); factor={'normal':1,'surge':1.43,'delays':1.08,'missing':1.08,'combined':1.35}[scenario]
    demand=rng.poisson(daily[:,None]*c.base_rate.to_numpy()*1.18*factor*(1+.12*((h//24+2)%7>=5))[:,None]*rng.lognormal(0,.25,(T,n)))
    for _ in range(max(3,days//3)):
        a=int(rng.integers(0,max(1,T-36))); j=int(rng.integers(n)); d=int(rng.integers(8,36)); demand[a:a+d,j]=(demand[a:a+d,j]*rng.uniform(1.5,2.8)).astype(int)
    delay=rng.integers(0,7,(T,n))+rng.binomial(1,.17,(T,n))*rng.integers(8,37,(T,n)); delay=(4+delay*(2.4 if scenario in ('delays','combined') else 1)).astype(int)
    updates=rng.random((T,n))>(.65 if scenario in ('missing','combined') else .12)
    if scenario in ('missing','combined'):
        for _ in range(days//2):
            a=int(rng.integers(T)); j=int(rng.integers(n)); updates[a:a+int(rng.integers(8,40)),j]=False
    return c,demand,delay,updates,(c.capacity.to_numpy()*rng.uniform(.33,.82,n)).astype(int)
def simulate(seed,days,scenario='normal',policy='stock',predictor=None,keep=True):
    c,demand,delays,updates,stock=exogenous(seed,days,scenario); T,n=demand.shape; cap=c.capacity.to_numpy(); hist=c.base_rate.to_numpy().copy(); recent=hist.copy(); g=c.grade_code.to_numpy(); alt=c.alternative_km.to_numpy(); depot=c.depot_km.to_numpy(); obs=stock.copy(); age=np.zeros(n,int); due=np.full(n,-1,int); planned=due.copy(); qty=np.zeros(n,int); chunks=[]; unmet=empty_hours=distance=dispatched=delivered=overflow=0
    def feats(t):
        return np.column_stack([obs,cap,hist,recent,np.where(planned>=0,np.maximum(0,planned-t),168),np.where(planned>=0,qty,0),age,np.full(n,np.sin(2*np.pi*(t%24)/24)),np.full(n,np.cos(2*np.pi*(t%24)/24)),np.full(n,int((t//24+2)%7>=5)),g,alt])
    for t in range(T):
        opening=stock.copy(); arrival=due==t; amount=np.where(arrival,qty,0); received=np.minimum(amount,cap-stock); stock+=received; delivered+=int(received.sum()); overflow+=int((amount-received).sum()); due[arrival]=-1; planned[arrival]=-1; qty[arrival]=0
        sales=np.minimum(stock,demand[t]); stock-=sales; unserved=demand[t]-sales; unmet+=int(unserved.sum()); empty_hours+=int((stock==0).sum()); age=np.where(updates[t],0,age+1); obs=np.where(updates[t],stock,obs); hist=.985*hist+.015*sales; recent=.86*recent+.14*sales
        # Snapshot at cutoff BEFORE new dispatch decisions; no actual future arrival feature.
        X=feats(t)
        if keep: chunks.append(np.column_stack([np.full(n,t),np.arange(n),opening,received,demand[t],sales,stock,unserved,stock==0,planned,due,arrival,X]))
        if t%6==0:
            candidates=np.where((due<0)&(obs<cap*.80))[0]
            if len(candidates):
                priority=.55*predictor(X)+.40*(1-obs/cap)+.05*alt/25 if policy=='risk' else 1-obs/cap
                for j in sorted(candidates,key=lambda j:(-priority[j],j))[:2]:
                    qty[j]=min(3500,int(cap[j]-obs[j])); planned[j]=t+8; due[j]=t+int(delays[t,j]); dispatched+=int(qty[j]); distance+=2*float(depot[j])
    metrics=dict(seed=seed,scenario=scenario,policy=policy,unmet_litres=unmet,stockout_hours=empty_hours,delivery_distance_km=round(distance,2),dispatched_litres=dispatched,delivered_litres=delivered,overflow_litres=overflow)
    if not keep:return metrics
    cols=['hour','unit','opening_stock','arrived_litres','demand','sales','closing_stock','unmet_litres','empty','planned_arrival_hour','actual_arrival_hour_pending','delivery_arrived',*FEATURES]; df=pd.DataFrame(np.concatenate(chunks),columns=cols); df[['hour','unit']]=df[['hour','unit']].astype(int); df['station_id']=c.station_id.to_numpy()[df.unit]; df['grade']=c.grade.to_numpy()[df.unit]; df['timestamp']=(START+pd.to_timedelta(df.hour,unit='h')).astype(str); df['scenario_seed']=seed; df['scenario']=scenario
    empt=df['empty'].to_numpy().reshape(T,n); lead=np.zeros((T,n),int)
    for h in range(24,0,-1):lead[:-h]=np.where(empt[h:]>0,h,lead[:-h])
    df['first_empty_lead']=lead.ravel(); label=(lead>0).astype(float); label[-24:]=np.nan; df['stockout_24h']=label.ravel()
    assert (df.opening_stock+df.arrived_litres-df.sales==df.closing_stock).all() and (df.closing_stock>=0).all() and (df.closing_stock<=df.capacity).all() and (df.sales<=df.demand).all()
    return df,metrics
def sigmoid(x):return 1/(1+np.exp(-np.clip(x,-50,50)))
def predict_probs(model,meta,X):return sigmoid(meta['calibration_coef']*model.predict(np.asarray(X),output_margin=True)+meta['calibration_intercept'])
def baseline(X,kind):
    stock,cap,hist,recent,eta,qty,age=np.asarray(X)[:,:7].T
    if kind=='Inventory threshold':return np.clip(1-stock/np.maximum(cap,1),0,1)
    gap=np.maximum(hist*np.minimum(eta,24)-stock,hist*24-stock-np.where(eta<=24,qty,0)); return sigmoid(gap/np.maximum(6*hist,100))
def metrics(df,p,cut):
    y=df.stockout_24h.astype(int).to_numpy(); pred=p>=cut; tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel(); good=df.first_empty_lead.to_numpy()[pred&(y==1)]
    return dict(samples=len(y),positives=int(y.sum()),precision=round(float(precision_score(y,pred,zero_division=0)),4),recall=round(float(recall_score(y,pred,zero_division=0)),4),f1=round(float(f1_score(y,pred,zero_division=0)),4),false_alarms=int(fp),false_alarm_rate=round(float(fp/max(1,fp+tn)),4),brier=round(float(brier_score_loss(y,p)),4),roc_auc=round(float(roc_auc_score(y,p)),4) if len(set(y))>1 else None,pr_auc=round(float(average_precision_score(y,p)),4) if y.sum()>0 else None,mean_warning_lead_hours=round(float(good.mean()),2) if len(good) else None,threshold=round(cut,4),tp=int(tp),tn=int(tn),fn=int(fn))
def prepared(d):return d[(d.hour%6==0)&d.stockout_24h.notna()].copy()
def build():
    for p in ('data','models','outputs'):(ROOT/p).mkdir(exist_ok=True)
    cat=catalog(); cat.to_csv(ROOT/'data/stations.csv',index=False); print('Generating 365 days...',flush=True); raw,_=simulate(2026,365); raw.to_csv(ROOT/'data/synthetic_hourly.csv.gz',index=False,compression='gzip'); df=prepared(raw)
    train=df[df.hour<240*24-24]; val=df[(df.hour>=240*24)&(df.hour<300*24-24)]; test=df[df.hour>=300*24]; X=lambda d:d[FEATURES].to_numpy(); y=lambda d:d.stockout_24h.astype(int).to_numpy()
    print('Training XGBoost...',flush=True); model=XGBClassifier(n_estimators=120,max_depth=4,learning_rate=.08,subsample=.85,colsample_bytree=.9,random_state=2026,n_jobs=2,eval_metric='logloss'); model.fit(X(train),y(train)); model.save_model(ROOT/'models/stockout.json'); cal=LogisticRegression().fit(model.predict(X(val),output_margin=True).reshape(-1,1),y(val)); meta={'features':FEATURES,'feature_labels':LABELS,'calibration_coef':float(cal.coef_[0,0]),'calibration_intercept':float(cal.intercept_[0]),'train_rows':len(train),'validation_rows':len(val),'test_rows':len(test),'seed':2026,'prediction_horizon_hours':24,'snapshot_interval_hours':6,'split':'Days 0–238 training, 240–298 validation, 300–363 test; 24h purges and censoring'}
    methods={'XGBoost':lambda x:predict_probs(model,meta,x),'Inventory threshold':lambda x:baseline(x,'Inventory threshold'),'Historical demand':lambda x:baseline(x,'Historical demand')}; cuts={};
    for k,f in methods.items():
        vp=f(X(val)); cuts[k]=float(max(np.linspace(.05,.95,37),key=lambda v:f1_score(y(val),vp>=v,zero_division=0)))
    meta['thresholds']=cuts; evaluations=[]; preds=[]
    def assess(name,d):
        for k,f in methods.items():
            p=f(X(d)); evaluations.append(dict(dataset=name,method=k,**metrics(d,p,cuts[k]))); preds.append(pd.DataFrame(dict(dataset=name,method=k,station_id=d.station_id,grade=d.grade,timestamp=d.timestamp,actual=y(d),probability_or_score=p,warning=p>=cuts[k])))
    assess('Chronological holdout',test)
    hp=methods['XGBoost'](X(test)); reliability=[]
    for lo in np.linspace(0,.9,10):
        mask=(hp>=lo)&(hp<(lo+.1) if lo<.89 else hp<=1);
        if mask.any():reliability.append(dict(lower=round(float(lo),1),upper=round(float(lo+.1),1),count=int(mask.sum()),mean_probability=round(float(hp[mask].mean()),4),observed_rate=round(float(y(test)[mask].mean()),4)))
    pd.DataFrame(reliability).to_csv(ROOT/'outputs/calibration.csv',index=False)
    for i,s in enumerate(SCENARIOS):
        print('Stress test:',s,flush=True); stress,_=simulate(4100+i,45,s); assess(s,prepared(stress))
    pd.concat(preds,ignore_index=True).to_csv(ROOT/'outputs/test_predictions.csv.gz',index=False,compression='gzip'); pd.DataFrame(evaluations).to_csv(ROOT/'outputs/prediction_metrics.csv',index=False)
    print('Matched replenishment experiments...',flush=True); runs=[]
    for i,s in enumerate(SCENARIOS):
        for rep in range(3):
            for policy in ['stock','risk']:runs.append(simulate(8100+i*100+rep,30,s,policy,methods['XGBoost'],False))
    d=pd.DataFrame(runs); d.to_csv(ROOT/'outputs/replenishment_runs.csv',index=False); pairs=[]
    for s in SCENARIOS:
        a=d[(d.scenario==s)&(d.policy=='stock')].sort_values('seed'); b=d[(d.scenario==s)&(d.policy=='risk')].sort_values('seed'); diff=a.unmet_litres.to_numpy()-b.unmet_litres.to_numpy(); pairs.append(dict(scenario=s,runs=len(diff),stock_unmet=round(float(a.unmet_litres.mean()),1),risk_unmet=round(float(b.unmet_litres.mean()),1),difference=round(float(diff.mean()),1),difference_sd=round(float(diff.std(ddof=1)),1),stock_hours=round(float(a.stockout_hours.mean()),1),risk_hours=round(float(b.stockout_hours.mean()),1),stock_distance=round(float(a.delivery_distance_km.mean()),1),risk_distance=round(float(b.delivery_distance_km.mean()),1)))
    pd.DataFrame(pairs).to_csv(ROOT/'outputs/replenishment_summary.csv',index=False)
    import shap
    exp=shap.TreeExplainer(model); vals=exp.shap_values(X(test.sample(min(500,len(test)),random_state=7))); imp=sorted([dict(feature=f,label=l,mean_abs_shap=round(float(v),5)) for f,l,v in zip(FEATURES,LABELS,np.abs(vals).mean(axis=0))],key=lambda a:-a['mean_abs_shap']); latest=raw[raw.hour==raw.hour.max()]; latest[['station_id','grade','timestamp','planned_arrival_hour',*FEATURES]].to_csv(ROOT/'data/demo_snapshot.csv',index=False); meta['demo_timestamp']=str(latest.timestamp.iloc[0]); (ROOT/'models/metadata.json').write_text(json.dumps(meta,indent=2)); report=dict(metadata=meta,prediction_metrics=evaluations,replenishment=pairs,shap_importance=imp,dataset_rows=len(raw),offered_station_grades=int(cat.offered.sum()),total_stations=10,days=365,replenishment_runs=len(runs),calibration=reliability,disclaimer='Synthetic simulation only. Baseline scores are heuristics; SHAP explains raw log-odds, not causality.'); (ROOT/'outputs/research_report.json').write_text(json.dumps(report,indent=2,allow_nan=False)); print('Research artifacts saved.',flush=True)
if __name__=='__main__':build()
