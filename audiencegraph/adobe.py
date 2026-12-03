"""Read-only AEP segment metadata adapter. Does not download customer profiles or activate audiences."""
import os, httpx

def definitions():
    names=['AEP_ACCESS_TOKEN','AEP_CLIENT_ID','AEP_ORG_ID','AEP_SANDBOX']
    if not all(os.getenv(k) for k in names):raise ValueError('Adobe credentials not configured')
    token,client,org,sandbox=[os.environ[k] for k in names]
    headers={'Authorization':f'Bearer {token}','x-api-key':client,'x-gw-ims-org-id':org,'x-sandbox-name':sandbox,'Accept':'application/json'}
    with httpx.Client(timeout=15,follow_redirects=False) as c:
        r=c.get('https://platform.adobe.io/data/core/ups/segment/definitions',headers=headers,params={'limit':50});r.raise_for_status();data=r.json()
    rows=data.get('segments',[])
    if not isinstance(rows,list):raise ValueError('unexpected Adobe response')
    return {'definitions':[{'id':v.get('id'),'name':v.get('name')} for v in rows if isinstance(v,dict)],'first_page_only':True,'sandbox':sandbox}
