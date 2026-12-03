import json,hashlib,importlib.util
from datetime import datetime,timezone
import pytest
from fastapi.testclient import TestClient
from audiencegraph.demo import snapshot
from audiencegraph.models import Snapshot,Query
from audiencegraph.workflow import run
from audiencegraph.graph import Graph
from audiencegraph.store import Store
from audiencegraph.api import create_app

NOW=datetime(2026,1,1,tzinfo=timezone.utc)
def q(**kw):return Query(question='Loyal customers',as_of=NOW,**kw)
def test_graph_path():
    r=run(snapshot(),q(audience='loyal'));assert r['eligible_count']==17
    assert any(e['claim'].get('entity')=='camera' and e['claim']['count']==17 for e in r['evidence'])
    assert all('profile' not in e['claim'].get('entity','') for e in r['evidence'])
def test_overlap():
    r=run(snapshot(),q(audience='loyal',compare_to='intent'));e=next(e['claim'] for e in r['evidence'] if e['type']=='overlap');assert e['intersection']==10 and e['union']==25 and e['jaccard']==.4
def test_consent():assert run(snapshot(),q(audience='loyal',purpose='email'))['eligible_count']==14
def test_revocation_backdated():
    g=Graph(snapshot(),Query(question='loyal',purpose='email',as_of='2025-02-01T00:00:00Z'));assert 'p05' not in g.members('loyal')
def test_opportunity():
    r=run(snapshot(),q(audience='loyal'));assert any(e['type']=='opportunities' and e['claim']['target']=='lens' for e in r['evidence'])
def test_small_cohort():
    r=run(snapshot(),q(audience='new'),k=10);assert r['eligible_count'] is None and r['evidence']==[]
def test_overlap_suppression():assert run(snapshot(),q(audience='loyal',compare_to='new'))['overlap_suppressed'] is True
def test_unknown():
    with pytest.raises(ValueError):run(snapshot(),q(audience='bad'))
def test_invalid_edge():
    d=snapshot().model_dump();d['edges'][0]['source']='missing'
    with pytest.raises(ValueError):Snapshot.model_validate(d)
def test_temporal():
    r=run(snapshot(),Query(question='Loyal',as_of='2024-01-01T00:00:00Z'));assert r['suppressed']
def test_no_activation_or_pii():
    r=run(snapshot(),q(audience='loyal'));assert r['activation_allowed'] is False;assert 'p01' not in json.dumps(r)
def test_stale_revision(tmp_path):
    s=Store(tmp_path/'a.db');rev=s.replace('a',snapshot());s.replace('a',snapshot())
    with pytest.raises(RuntimeError):s.record('a','actor',rev,'analytics',{})
def test_tenant(tmp_path):
    s=Store(tmp_path/'a.db');s.replace('a',snapshot())
    with pytest.raises(LookupError):s.load('b')
def test_api(tmp_path,monkeypatch):
    config={hashlib.sha256(key.encode()).hexdigest():{'tenant':tenant,'actor':key,'role':role,'purposes':['analytics']} for key,tenant,role in [('a','a','admin'),('b','b','admin'),('analyst','a','analyst')]}
    monkeypatch.setenv('AUDIENCE_KEYS',json.dumps(config));monkeypatch.setenv('DATABASE_PATH',str(tmp_path/'api.db'));monkeypatch.setenv('ENABLE_DEMO','true');monkeypatch.setenv('WORKFLOW_ENGINE','local');c=TestClient(create_app());a={'X-API-Key':'a'};b={'X-API-Key':'b'};an={'X-API-Key':'analyst'}
    assert c.post('/v1/demo',headers=an).status_code==403
    assert c.post('/v1/demo',headers=a).status_code==200
    assert c.get('/v1/audiences',headers=b).status_code==404
    assert c.get('/v1/audiences').status_code==401
    assert c.post('/v1/intelligence',headers=an,json={'question':'loyal','purpose':'email'}).status_code==403
    r=c.post('/v1/intelligence',headers=an,json={'question':'loyal'});assert r.status_code==200 and r.json()['eligible_count']==17
    assert c.get('/v1/adobe/definitions',headers=a).status_code==403
    assert c.get('/').status_code==200
@pytest.mark.skipif(importlib.util.find_spec('langgraph') is None,reason='native dependency unavailable')
def test_native_parity():
    a=run(snapshot(),q(audience='loyal',compare_to='intent'));b=run(snapshot(),q(audience='loyal',compare_to='intent'),engine='langgraph');assert {k:v for k,v in a.items() if k!='engine'}=={k:v for k,v in b.items() if k!='engine'}
def test_llm_rejects_unknown_evidence(monkeypatch):
    from audiencegraph.llm import advisory
    import httpx
    monkeypatch.setenv('LLM_API_KEY','test');monkeypatch.setenv('LLM_MODEL','test')
    class Fake:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,*args,**kwargs):
            return httpx.Response(200,json={'choices':[{'message':{'content':'{"ids":["E999"]}'}}]},request=httpx.Request('POST','https://example.com'))
    monkeypatch.setattr(httpx,'Client',Fake)
    assert advisory({'suppressed':False,'evidence':[{'id':'E1'}]},'test')['mode']=='model_unavailable'
