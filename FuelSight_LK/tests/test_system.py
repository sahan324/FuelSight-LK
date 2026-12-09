"""Functional integration tests use isolated temporary SQLite databases."""
import math
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from backend import main
from backend.research import ROOT, FEATURES, simulate, exogenous, predict_probs
@pytest.fixture(scope='module')
def client(tmp_path_factory):
    original=main.DB; main.DB=tmp_path_factory.mktemp('fs')/'test.sqlite3'
    with TestClient(main.app) as c:yield c
    main.DB=original

def login(c,username='admin',password='AdminDemo!2026'):
    r=c.post('/api/login',json={'username':username,'password':password});assert r.status_code==200,r.text;return {'Authorization':'Bearer '+r.json()['token']}

def test_health_public(client):
    assert client.get('/').status_code==200
    assert client.get('/api/health').json()['model_loaded']
    p=client.get('/api/public').json();assert len(p['records'])==40;assert len(set(r['station_id'] for r in p['records']))==10
    assert set(r['grade'] for r in p['records'])=={'Petrol 92','Petrol 95','Auto Diesel','Super Diesel'}
    assert all(r['status']=='not offered' for r in p['records'] if not r['offered'])
    assert all('stock' not in r for r in p['records'])

def test_auth_and_station_permissions(client):
    assert client.get('/api/inventory').status_code==401
    assert client.post('/api/login',json={'username':'admin','password':'bad'}).status_code==401
    op=login(client,'operator01','OperatorDemo!2026'); assert client.get('/api/predictions',headers=op).status_code==403
    assert client.get('/api/explain/FS01/Petrol%2092',headers=op).status_code==403
    assert client.post('/api/clock',json={'hours':24},headers=op).status_code==403
    inv=client.get('/api/inventory',headers=op).json();assert all(r['station_id']=='FS01' for r in inv['records']); assert len(inv['records'])==4
    assert client.post('/api/stock',headers=op,json={'station_id':'FS02','grade':'Petrol 92','litres':10}).status_code==403
    assert client.post('/api/logout',headers=op).status_code==200
    assert client.get('/api/inventory',headers=op).status_code==401

def test_stock_validation_and_status(client):
    op=login(client,'operator01','OperatorDemo!2026'); base={'station_id':'FS01','grade':'Petrol 92'}
    for bad,code in [(-1,422),(999999,400)]:assert client.post('/api/stock',headers=op,json={**base,'litres':bad}).status_code==code
    for stock,status in [(0,'unavailable'),(500,'available')]:
        assert client.post('/api/stock',headers=op,json={**base,'litres':stock}).status_code==200
        public=client.get('/api/public').json();r=next(r for r in public['records'] if r['station_id']=='FS01' and r['grade']=='Petrol 92');assert r['status']==status
    inv=client.get('/api/inventory',headers=op).json(); assert len(inv['audit'])>=2
    notoff=next((r for r in inv['records'] if not r['offered']),None)
    if notoff:assert client.post('/api/stock',headers=op,json={'station_id':'FS01','grade':notoff['grade'],'litres':5}).status_code==400

def test_deliveries_and_no_double_arrival(client):
    admin=login(client); inv=client.get('/api/inventory',headers=admin).json()
    pending={(r['station_id'],r['grade']) for r in inv['deliveries'] if r['status']!='arrived'}
    r=next(r for r in inv['records'] if r['offered'] and (r['station_id'],r['grade']) not in pending)
    base={'station_id':r['station_id'],'grade':r['grade']};assert client.post('/api/stock',headers=admin,json={**base,'litres':100}).status_code==200
    body={**base,'litres':200,'hours_from_now':12,'status':'estimated'}; assert client.post('/api/deliveries',headers=admin,json=body).status_code==200
    assert client.post('/api/deliveries',headers=admin,json=body).status_code==409
    inv=client.get('/api/inventory',headers=admin).json(); d=next(d for d in inv['deliveries'] if d['station_id']==base['station_id'] and d['grade']==base['grade'] and d['status']=='estimated');
    assert next(x for x in inv['records'] if all(x[k]==v for k,v in base.items()))['stock']==100
    path=f'/api/deliveries/{d["id"]}/arrive';assert client.post(path,headers=admin,json={}).status_code==200;assert client.post(path,headers=admin,json={}).status_code==409
    inv=client.get('/api/inventory',headers=admin).json();assert next(x for x in inv['records'] if all(x[k]==v for k,v in base.items()))['stock']==300
    assert next(x for x in inv['deliveries'] if x['id']==d['id'])['status']=='arrived'

def test_predictions_shap_and_stale_data(client):
    admin=login(client); p=client.get('/api/predictions',headers=admin).json();assert len(p['records'])==33; assert all(0<=r['risk']<=1 for r in p['records']);eligible=[r['priority'] for r in p['records'] if r['eligible']];assert eligible==sorted(eligible,reverse=True)
    r=p['records'][0]; e=client.get(f'/api/explain/{r["station_id"]}/{r["grade"]}',headers=admin).json();assert len(e['contributions'])==len(FEATURES);assert abs(e['base_margin']+sum(x['shap'] for x in e['contributions'])-e['raw_margin'])<1e-4;assert abs(e['risk']-r['risk'])<1e-6
    assert client.post('/api/clock',headers=admin,json={'hours':24}).status_code==200;assert all(r['status']=='unknown' for r in client.get('/api/public').json()['records'] if r['offered'])

def test_simulation_inventory_and_labels():
    d,_=simulate(135,4,'combined');assert (d.opening_stock+d.arrived_litres-d.sales==d.closing_stock).all();assert (d.closing_stock<=d.capacity).all();assert (d.sales<=d.demand).all();assert (d.unmet_litres==d.demand-d.sales).all()
    unit=d[d.unit==0].reset_index(drop=True);assert unit.stockout_24h.iloc[-24:].isna().all()
    for i in range(len(unit)-24):assert unit.stockout_24h.iloc[i]==int(unit['empty'].iloc[i+1:i+25].max())
    assert not {'closing_stock','demand','actual_arrival_hour_pending','stockout_24h','first_empty_lead'}&set(FEATURES)
    a=exogenous(42,3,'surge');b=exogenous(42,3,'surge');assert all(np.array_equal(x,y) for x,y in zip(a[1:],b[1:]))

def test_research_outputs_and_downloads(client):
    r=client.get('/api/research').json();assert r['dataset_rows']==289080;assert len(r['prediction_metrics'])==18;assert len(r['replenishment'])==5;assert sum(x['runs'] for x in r['replenishment'])==15
    runs=pd.read_csv(ROOT/'outputs/replenishment_runs.csv'); assert all(set(g.policy)=={'risk','stock'} for _,g in runs.groupby(['seed','scenario']))
    for name in ['prediction_metrics.csv','calibration.csv','research_report.json','replenishment_runs.csv','test_predictions.csv.gz']:
        assert client.get('/api/download/'+name).status_code==200
    assert client.get('/api/download/stockout.json').status_code==404
