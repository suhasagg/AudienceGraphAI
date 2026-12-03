from .models import Snapshot

def snapshot():
    nodes=[]; edges=[]; consents=[]
    def node(id,kind,label=None): nodes.append(dict(id=id,kind=kind,label=label or id,source='synthetic-demo'))
    def edge(s,t,r): edges.append(dict(id=f'e{len(edges)}',source=s,target=t,relation=r,valid_from='2025-01-01T00:00:00Z',evidence='synthetic-demo'))
    for a,label in [('loyal','Loyal customers'),('intent','High purchase intent'),('new','New customers')]: node(a,'audience',label)
    for p,label in [('camera','Cameras'),('lens','Lenses'),('bag','Camera bags')]: node(p,'product',label)
    for e,p,label in [('view-camera','camera','Camera view'),('view-lens','lens','Lens view'),('view-bag','bag','Bag view')]: node(e,'event',label);edge(e,p,'ABOUT')
    node('spring','campaign','Spring creative campaign');node('web','channel','Web');edge('spring','web','ON_CHANNEL');edge('spring','camera','PROMOTES');edge('camera','lens','RELATED_TO');edge('lens','bag','RELATED_TO')
    for i in range(1,31):
        p=f'p{i:02}';node(p,'profile')
        for a,ok in [('loyal',i<=18),('intent',9<=i<=26),('new',i>=23)]:
            if ok:edge(p,a,'MEMBER_OF')
        edge(p,'view-camera' if i<=20 else 'view-bag','PERFORMED')
        if i%2==0:edge(p,'view-lens','PERFORMED')
        if i<=16:edge(p,'spring','EXPOSED_TO')
        for purpose in ['analytics','email','advertising']:
            consents.append(dict(profile=p,purpose=purpose,granted=i not in ([2,4,6] if purpose=='email' else [3]),effective_at='2025-01-01T00:00:00Z'))
    consents.append(dict(profile='p05',purpose='email',granted=False,effective_at='2025-06-01T00:00:00Z'))
    return Snapshot(nodes=nodes,edges=edges,consents=consents)
