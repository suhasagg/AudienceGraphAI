import os, json, hashlib, hmac
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from .models import Snapshot,Query
from .store import Store
from .demo import snapshot
from .workflow import run
from .adobe import definitions

def create_app():
    app=FastAPI(title='AudienceGraph AI',version='1.0.0',docs_url=None,redoc_url=None)
    store=Store(os.environ.get('DATABASE_PATH','audiencegraph.db'))
    keys=json.loads(os.environ.get('AUDIENCE_KEYS','{}'));k=int(os.getenv('MIN_COHORT','5'));engine=os.getenv('WORKFLOW_ENGINE','local')
    if k<5 or not keys:raise RuntimeError('configure keys and MIN_COHORT >= 5')
    def auth(x_api_key:str=Header(default='')):
        digest=hashlib.sha256(x_api_key.encode()).hexdigest();match=None
        for key,actor in keys.items():
            if hmac.compare_digest(digest,key):match=actor
        if match is None:raise HTTPException(401,'invalid credentials')
        return match
    def admin(a=Depends(auth)):
        if a['role']!='admin':raise HTTPException(403,'admin required')
        return a
    @app.middleware('http')
    async def headers(request,call_next):
        response=await call_next(request);response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'";return response
    @app.get('/health')
    def health():return {'status':'ok','engine':engine}
    @app.post('/v1/graph')
    def ingest(body:Snapshot,a=Depends(admin)):return {'revision':store.replace(a['tenant'],body)}
    @app.post('/v1/demo')
    def demo(a=Depends(admin)):
        if os.getenv('ENABLE_DEMO','false').lower()!='true':raise HTTPException(403,'demo disabled')
        return {'revision':store.replace(a['tenant'],snapshot())}
    def load(a):
        try:return store.load(a['tenant'])
        except LookupError:raise HTTPException(404,'no graph loaded')
    @app.get('/v1/audiences')
    def audiences(a=Depends(auth)):
        rev,s=load(a);return {'revision':rev,'audiences':[{'id':n.id,'label':n.label} for n in s.nodes if n.kind=='audience']}
    @app.post('/v1/intelligence')
    def query(q:Query,a=Depends(auth)):
        if q.purpose not in a.get('purposes',[]):raise HTTPException(403,'purpose not authorized')
        rev,s=load(a)
        try:r=run(s,q,k,engine);id=store.record(a['tenant'],a['actor'],rev,q.purpose,r)
        except ValueError as exc:raise HTTPException(422,str(exc))
        except RuntimeError:raise HTTPException(409,'evaluation failed or graph changed')
        return {**r,'revision':rev,'audit_id':id}
    @app.get('/v1/adobe/definitions')
    def adobe(a=Depends(admin)):
        # Single Adobe credential set: bind it to exactly one local tenant.
        if a['tenant']!=os.getenv('AEP_TENANT'):raise HTTPException(403,'Adobe integration not enabled for this tenant')
        try:return definitions()
        except Exception:raise HTTPException(502,'Adobe metadata request failed')
    app.mount('/',StaticFiles(directory=Path(__file__).resolve().parent.parent/'web',html=True),name='dashboard')
    return app
