"""Directly authored sparse delay weights with an explicit observation clock."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

# Bounds from the declared canonical gene/state fields: <= 1,050,648 / 1,257,605 bytes.
MAX_SERIALIZED_BYTES = 1 << 21

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def integer(value,lo,hi):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError("exact bounded integer required")
    return value

def label(value):
    if type(value) is not str or not value or len(value)>128 or not value.isascii():
        raise ValueError("nonempty ASCII contract label required")
    return value

def digest_label(value):
    if type(value) is not str or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("lowercase SHA-256 identity required")
    return value

@dataclass(frozen=True)
class Gene:
    slots:int
    channels:int
    clock:str
    step_numerator:int
    step_denominator:int
    unit:str

    def __post_init__(self):
        integer(self.slots,2,4096)
        integer(self.channels,1,1024)
        if self.slots*self.channels>65536:
            raise ValueError("declared word budget exceeded")
        label(self.clock);label(self.unit)
        integer(self.step_numerator,1,2**32-1)
        integer(self.step_denominator,1,2**32-1)
        if Fraction(self.step_numerator,self.step_denominator).denominator!=self.step_denominator:
            raise ValueError("canonical positive clock step required")

    def document(self):
        c,n=self.channels,self.slots*self.channels
        return dict(schema="hepta.authored-clock-memory-gene.v1",
            slots=self.slots,channels=c,clock=self.clock,
            step=[self.step_numerator,self.step_denominator],unit=self.unit,
            codec="signed-i32-exact",state_shape=[n],
            state_weights=dict(shape=[n,n],implicit_value=0,
                entries=[[row,row-c,1] for row in range(c,n)]),
            input_weights=dict(shape=[n,c],implicit_value=0,
                entries=[[i,i,1] for i in range(c)]),
            availability="only actually ingested contiguous grid samples are readable",
            semantics="state[n+1]=F*state[n]+G*observation[n+1]; newest sample first",
            training_examples=0,gradient_steps=0,gpu_training=False)

    def dumps(self):
        return canonical(self.document())

    @property
    def identity(self):
        return sha(self.dumps())

@dataclass(frozen=True)
class Sample:
    tick:int
    values:tuple
    event:str

@dataclass(frozen=True)
class Memory:
    gene:Gene
    rows:tuple=()

    def __post_init__(self):
        if type(self.gene) is not Gene or type(self.rows) is not tuple or len(self.rows)>self.gene.slots:
            raise ValueError("immutable matching state required")
        for i,row in enumerate(self.rows):
            if type(row) is not Sample or type(row.values) is not tuple or len(row.values)!=self.gene.channels:
                raise ValueError("typed sample extent")
            integer(row.tick,0,2**63-1);digest_label(row.event)
            for value in row.values:integer(value,-(2**31),2**31-1)
            if i and row.tick!=self.rows[i-1].tick-1:
                raise ValueError("history gap or repeated grid tick")

    @property
    def cursor(self):
        return None if not self.rows else self.rows[0].tick

    def ingest(self,tick,values,event,*,clock,expected_state):
        if clock!=self.gene.clock or expected_state!=self.identity:
            raise ValueError("clock or external frontier mismatch")
        integer(tick,0,2**63-1)
        if self.cursor is not None and tick!=self.cursor+1:
            raise ValueError("one exact next grid sample required")
        if type(values) is not tuple or len(values)!=self.gene.channels:
            raise ValueError("immutable channel vector required")
        for value in values:integer(value,-(2**31),2**31-1)
        digest_label(event)
        c,n=self.gene.channels,self.gene.slots*self.gene.channels
        previous=[v for row in self.rows for v in row.values]
        previous.extend([0]*(n-len(previous)))
        output=[0]*n
        authored=self.gene.document()
        for dst,src,weight in authored["state_weights"]["entries"]:
            output[dst]+=weight*previous[src]
        for dst,src,weight in authored["input_weights"]["entries"]:
            output[dst]+=weight*values[src]
        metadata=[(tick,event)]+[(row.tick,row.event) for row in self.rows]
        rows=tuple(Sample(at,tuple(output[i*c:(i+1)*c]),event_id)
                   for i,(at,event_id) in enumerate(metadata[:self.gene.slots]))
        return Memory(self.gene,rows)

    def read(self,tick):
        integer(tick,0,2**63-1)
        for row in self.rows:
            if row.tick==tick:return row
        raise ValueError("requested history was not retained")

    def interpolate(self,tick_numerator,tick_denominator):
        integer(tick_numerator,0,(2**63-1)*(2**32-1))
        integer(tick_denominator,1,2**32-1)
        at=Fraction(tick_numerator,tick_denominator)
        left=at.numerator//at.denominator
        low=self.read(left)
        if at==left:return tuple(Fraction(v) for v in low.values)
        high=self.read(left+1)
        weight=at-left
        return tuple((1-weight)*a+weight*b for a,b in zip(low.values,high.values))

    def dumps(self):
        return canonical(dict(schema="hepta.authored-clock-memory-state.v1",
            gene=self.gene.identity,
            rows=[dict(tick=r.tick,values=list(r.values),event=r.event) for r in self.rows]))

    @property
    def identity(self):
        return sha(self.dumps())

    def resize(self,gene):
        if type(gene) is not Gene or (gene.channels,gene.clock,gene.step_numerator,gene.step_denominator,gene.unit)!=(
                self.gene.channels,self.gene.clock,self.gene.step_numerator,self.gene.step_denominator,self.gene.unit):
            raise ValueError("capacity edit cannot change observation semantics")
        after=Memory(gene,self.rows[:gene.slots])
        receipt=dict(parent_gene=self.gene.identity,child_gene=gene.identity,
            parent_state=self.identity,child_state=after.identity,
            retained_samples=len(after.rows),dropped_ticks=[r.tick for r in self.rows[gene.slots:]],
            fabricated_samples=0,history_backfilled=False,new_knowledge_claim=False)
        return after,receipt

def restore(gene,data,*,expected_state,expected_cursor):
    if expected_cursor is not None:
        integer(expected_cursor,0,2**63-1)
    if (type(gene) is not Gene or type(data) is not bytes
            or not 0 < len(data) <= MAX_SERIALIZED_BYTES
            or sha(data)!=digest_label(expected_state)):
        raise ValueError("external state identity mismatch")
    obj=json.loads(data)
    if type(obj) is not dict or set(obj)!={"schema","gene","rows"}:
        raise ValueError("state envelope")
    if obj["schema"]!="hepta.authored-clock-memory-state.v1" or obj["gene"]!=gene.identity or type(obj["rows"]) is not list:
        raise ValueError("state semantics")
    rows=[]
    for row in obj["rows"]:
        if type(row) is not dict or set(row)!={"tick","values","event"} or type(row["values"]) is not list:
            raise ValueError("sample envelope")
        rows.append(Sample(row["tick"],tuple(row["values"]),row["event"]))
    state=Memory(gene,tuple(rows))
    if state.dumps()!=data or state.cursor!=expected_cursor:
        raise ValueError("noncanonical bytes or external cursor mismatch")
    return state

def restore_gene(data,*,expected_identity):
    if (type(data) is not bytes or not 0 < len(data) <= MAX_SERIALIZED_BYTES
            or sha(data)!=digest_label(expected_identity)):
        raise ValueError("external gene identity mismatch")
    obj=json.loads(data)
    if type(obj) is not dict or obj.get("schema")!="hepta.authored-clock-memory-gene.v1":
        raise ValueError("gene schema")
    step=obj.get("step")
    if type(step) is not list or len(step)!=2:
        raise ValueError("clock step")
    gene=Gene(obj["slots"],obj["channels"],obj["clock"],step[0],step[1],obj["unit"])
    if gene.dumps()!=data:
        raise ValueError("noncanonical or different authored weights")
    return gene

