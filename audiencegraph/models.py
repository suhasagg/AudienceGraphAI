from datetime import datetime, timezone
from typing import Literal, Self
from pydantic import BaseModel, Field, ConfigDict, model_validator, field_validator

Kind = Literal['profile','audience','product','event','campaign','channel']
Relation = Literal['MEMBER_OF','PERFORMED','ABOUT','EXPOSED_TO','ON_CHANNEL','PROMOTES','RELATED_TO']
Purpose = Literal['analytics','email','advertising']
SCHEMA = {'MEMBER_OF':('profile','audience'), 'PERFORMED':('profile','event'), 'ABOUT':('event','product'), 'EXPOSED_TO':('profile','campaign'), 'ON_CHANNEL':('campaign','channel'), 'PROMOTES':('campaign','product'), 'RELATED_TO':('product','product')}

def utc(v: datetime) -> datetime:
    if v.tzinfo is None or v.utcoffset() is None: raise ValueError('timezone required')
    return v.astimezone(timezone.utc)

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, allow_inf_nan=False)

class Node(Strict):
    id: str = Field(pattern=r'^[a-zA-Z0-9_.:-]{1,100}$')
    kind: Kind
    label: str = Field(min_length=1,max_length=120)
    source: str = Field(min_length=1,max_length=200)
    @model_validator(mode='after')
    def private_profile(self) -> Self:
        if self.kind=='profile' and self.label!=self.id: raise ValueError('profile labels must be pseudonymous IDs')
        return self

class Edge(Strict):
    id: str = Field(pattern=r'^[a-zA-Z0-9_.:-]{1,100}$')
    source: str
    target: str
    relation: Relation
    valid_from: datetime
    valid_to: datetime|None=None
    evidence: str = Field(min_length=1,max_length=200)
    @field_validator('valid_from','valid_to')
    @classmethod
    def normalize(cls,v): return utc(v) if v is not None else None
    @model_validator(mode='after')
    def interval(self):
        if self.valid_to is not None and self.valid_to<=self.valid_from: raise ValueError('invalid interval')
        return self

class Consent(Strict):
    profile: str
    purpose: Purpose
    granted: bool
    effective_at: datetime
    @field_validator('effective_at')
    @classmethod
    def normalize(cls,v): return utc(v)

class Snapshot(Strict):
    nodes: tuple[Node,...] = Field(max_length=20000)
    edges: tuple[Edge,...] = Field(max_length=80000)
    consents: tuple[Consent,...] = Field(max_length=80000)
    @model_validator(mode='after')
    def integrity(self):
        nodes={n.id:n.kind for n in self.nodes}
        if len(nodes)!=len(self.nodes) or len({e.id for e in self.edges})!=len(self.edges): raise ValueError('duplicate ID')
        for e in self.edges:
            if (nodes.get(e.source),nodes.get(e.target))!=SCHEMA[e.relation]: raise ValueError('invalid edge endpoints')
        seen=set()
        for c in self.consents:
            k=(c.profile,c.purpose,c.effective_at)
            if nodes.get(c.profile)!='profile' or k in seen: raise ValueError('invalid or ambiguous consent')
            seen.add(k)
        return self

class Query(Strict):
    question: str = Field(min_length=1,max_length=500)
    audience: str|None = Field(default=None,max_length=100)
    compare_to: str|None = Field(default=None,max_length=100)
    purpose: Purpose='analytics'
    as_of: datetime=Field(default_factory=lambda:datetime.now(timezone.utc))
    @field_validator('as_of')
    @classmethod
    def normalize(cls,v): return utc(v)
    @model_validator(mode='after')
    def time_bound(self):
        if self.as_of>datetime.now(timezone.utc): raise ValueError('future queries not supported')
        return self
