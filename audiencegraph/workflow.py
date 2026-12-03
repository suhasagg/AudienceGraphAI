"""Native LangGraph fan-out/fan-in with isolated subgraph outputs; explicit local fallback."""
from typing import TypedDict, Any
from .graph import Graph
from .models import Query, Snapshot

class State(TypedDict,total=False):
    graph: Graph
    query: Query
    k: int
    audience: str
    affinities: list
    overlap: dict|None
    opportunities: list
    evaluation: bool
    attempts: int
    result: dict

class AffinityState(TypedDict):
    graph: Graph
    audience: str
    k: int
    affinities: list
class OverlapState(TypedDict):
    graph: Graph
    audience: str
    query: Query
    k: int
    overlap: dict|None
class OpportunityState(TypedDict):
    graph: Graph
    audience: str
    k: int
    opportunities: list

def supervisor(s):return {'audience':s['graph'].resolve(s['query']),'attempts':s.get('attempts',0)+1}
def affinity(s):return {'affinities':s['graph'].affinities(s['audience'],s['k'])}
def overlap(s):return {'overlap':s['graph'].overlap(s['audience'],s['query'].compare_to,s['k'])}
def opportunity(s):
    g=s['graph']; a=s['audience'];k=s['k'];members=g.members(a)
    if len(members)<k:return {'opportunities':[]}
    products,_,_=g.related(members);result=[]
    for source,ps in sorted(products.items()):
        for edge in g.out[source]:
            if edge.relation!='RELATED_TO':continue
            candidates=ps-products.get(edge.target,set());n=len(candidates)
            if n>=k and (len(members)-n==0 or len(members)-n>=k):
                result.append({'source':source,'target':edge.target,'label':g.nodes[edge.target].label,'count':n,'path':'audience <- profile -> event -> product -> related product','hypothesis':'Explore related-product interest; not predicted conversion.'})
    return {'opportunities':sorted(result,key=lambda r:(-r['count'],r['target'],r['source']))[:20]}
def evaluator(s):
    # Replay all deterministic specialists; never trust generated counts or graph paths.
    return {'evaluation':all(s.get(key)==fn(s)[key] for key,fn in [('affinities',affinity),('overlap',overlap),('opportunities',opportunity)])}
def synthesize(s):
    g=s['graph'];a=s['audience'];n=len(g.members(a));k=s['k'];passed=s['evaluation']
    if not passed:raise RuntimeError('evidence evaluation failed')
    suppressed=n<k
    evidence=[]
    if not suppressed:
        for group in ('affinities','opportunities'):
            for item in s[group]:
                evidence.append({'id':f'E{len(evidence)+1}','type':group,'claim':item})
        if s['overlap'] and not s['overlap']['suppressed']:evidence.append({'id':f'E{len(evidence)+1}','type':'overlap','claim':s['overlap']})
    return {'result':{'audience':a,'label':g.nodes[a].label,'purpose':s['query'].purpose,'as_of':s['query'].as_of.isoformat(),'eligible_count':None if suppressed else n,'suppressed':suppressed,'minimum_cohort':k,'evidence':evidence,'overlap_suppressed':None if s['overlap'] is None else s['overlap']['suppressed'],'evaluation_passed':True,'attempts':s['attempts'],'summary':'Cohort suppressed.' if suppressed else f'{n} purpose-eligible profiles; {len(evidence)} aggregate graph findings. Associations do not establish causation.','activation_allowed':False}}

def native():
    from langgraph.graph import StateGraph, START, END
    def sub(schema,output_key,fn):
        # Narrow output prevents concurrent writes of shared input channels.
        output=TypedDict(f'{output_key.title()}Output',{output_key:Any})
        b=StateGraph(schema,output_schema=output);b.add_node('compute',fn);b.add_edge(START,'compute');b.add_edge('compute',END);return b.compile()
    g=StateGraph(State)
    for name,fn in [('supervisor',supervisor),('affinity',sub(AffinityState,'affinities',affinity)),('overlap',sub(OverlapState,'overlap',overlap)),('opportunity',sub(OpportunityState,'opportunities',opportunity)),('evaluator',evaluator),('synthesize',synthesize)]:g.add_node(name,fn)
    g.add_edge(START,'supervisor')
    for name in ['affinity','overlap','opportunity']:g.add_edge('supervisor',name)
    g.add_edge(['affinity','overlap','opportunity'],'evaluator')
    g.add_conditional_edges('evaluator',lambda s:'retry' if not s['evaluation'] and s['attempts']<2 else 'finish',{'retry':'supervisor','finish':'synthesize'})
    g.add_edge('synthesize',END);return g.compile()

def run(snapshot:Snapshot,q:Query,k=5,engine='local'):
    if k<5:raise ValueError('minimum cohort must be at least five')
    initial={'graph':Graph(snapshot,q),'query':q,'k':k,'attempts':0}
    if engine=='langgraph':s=native().invoke(initial,config={'recursion_limit':20})
    elif engine=='local':
        s=initial
        for _ in range(2):
            for fn in (supervisor,affinity,overlap,opportunity,evaluator):s.update(fn(s))
            if s['evaluation']:break
        s.update(synthesize(s))
    else:raise ValueError('unknown workflow engine')
    from .llm import advisory
    return {**s['result'],'engine':engine,'advisory':advisory(s['result'],q.question)}
