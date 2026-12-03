"""Typed temporal graph traversal; no arbitrary Cypher or raw profile exports."""
import re, math
from collections import defaultdict, Counter
from .models import Snapshot, Query

class Graph:
    def __init__(self,snapshot:Snapshot,q:Query):
        self.nodes={n.id:n for n in snapshot.nodes}; self.out=defaultdict(list); self.inc=defaultdict(list)
        for e in snapshot.edges:
            if e.valid_from<=q.as_of and (e.valid_to is None or q.as_of<e.valid_to):
                self.out[e.source].append(e);self.inc[e.target].append(e)
        # Historical AND currently granted consent: revocations cannot be bypassed by backdating.
        latest={}; historical={}
        from datetime import datetime, timezone
        now=datetime.now(timezone.utc)
        for c in snapshot.consents:
            if c.purpose!=q.purpose: continue
            for cutoff,index in [(now,latest),(q.as_of,historical)]:
                if c.effective_at<=cutoff and (c.profile not in index or c.effective_at>index[c.profile].effective_at):index[c.profile]=c
        self.eligible={p for p,c in historical.items() if c.granted and p in latest and latest[p].granted}
    def members(self,a):return {e.source for e in self.inc[a] if e.relation=='MEMBER_OF'} & self.eligible
    def resolve(self,q):
        audiences=[n for n in self.nodes.values() if n.kind=='audience']; tokens=set(re.findall(r'\w+',q.question.lower()))
        def score(n):
            terms=set(re.findall(r'\w+',n.label.lower()));return len(terms&tokens)/math.sqrt(max(1,len(terms)*len(tokens)))
        ranked=sorted(audiences,key=lambda n:(-score(n),n.id));
        if q.audience is None:
            if not ranked or score(ranked[0])==0 or (len(ranked)>1 and score(ranked[0])==score(ranked[1])):raise ValueError('select an explicit audience; question has no unique lexical match')
            a=ranked[0].id
        else:a=q.audience
        for id in [a,q.compare_to]:
            if id is not None and (id not in self.nodes or self.nodes[id].kind!='audience'):raise ValueError('unknown audience')
        if a==q.compare_to:raise ValueError('choose distinct audiences')
        return a
    def related(self, members):
        # Audience <- profile -> event -> product (3 hops). Campaign paths are separate.
        products=defaultdict(set); campaigns=defaultdict(set); channels=defaultdict(set)
        for p in members:
            for e in self.out[p]:
                if e.relation=='PERFORMED':
                    for f in self.out[e.target]:
                        if f.relation=='ABOUT':products[f.target].add(p)
                elif e.relation=='EXPOSED_TO':
                    campaigns[e.target].add(p)
                    for f in self.out[e.target]:
                        if f.relation=='ON_CHANNEL':channels[f.target].add(p)
        return products,campaigns,channels
    def affinities(self,a,k):
        members=self.members(a)
        if len(members)<k:return []
        products,campaigns,channels=self.related(members)
        result=[]
        for group,path,kind in [(products,'audience <- MEMBER_OF - profile - PERFORMED -> event - ABOUT -> product','product'),(campaigns,'audience <- MEMBER_OF - profile - EXPOSED_TO -> campaign','campaign'),(channels,'audience <- MEMBER_OF - profile - EXPOSED_TO -> campaign - ON_CHANNEL -> channel','channel')]:
            for id,ps in sorted(group.items(),key=lambda v:(-len(v[1]),v[0])):
                # suppress both small cells and small complements
                if len(ps)>=k and (len(members)-len(ps)==0 or len(members)-len(ps)>=k):
                    result.append(dict(entity=id,label=self.nodes[id].label,kind=kind,count=len(ps),share=round(len(ps)/len(members),4),path=path))
        return result[:50]
    def overlap(self,a,b,k):
        if b is None:return None
        x,y=self.members(a),self.members(b); both=len(x&y); only_x=len(x-y);only_y=len(y-x)
        if min(len(x),len(y),both,only_x,only_y)<k:return {'suppressed':True}
        return {'suppressed':False,'other':b,'intersection':both,'union':len(x|y),'jaccard':round(both/len(x|y),4),'only_primary':only_x,'only_comparison':only_y}
