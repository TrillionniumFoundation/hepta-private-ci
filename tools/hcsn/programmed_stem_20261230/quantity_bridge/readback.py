"""Check a physical layer readout and causal dependence. Reads no references or choices."""
import sys,re
from functools import cache
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from replay import (verified,need,pack,display,sha,MAIN,PANELS,PAGE,BITS,fixed,bare,protect,
                    json,Cell,image,SIZE,RULES,STEP)
from quantity_bridge.routes import CUES,normalize,encode
from quantity_bridge.model import repaired

SEALED="c2b4b623f9a01ce7385b342e44c9026eeb168c0a81c9f3748e2423c4b2ba94a6"
LAYER="f3f72bc5144b81aad498196227d5303cd1ab297fab54ec81159e592fb0e23bd9"

def unpack(bits,start,nbytes):
    z=bits[start:start+8*nbytes]
    need(len(z)==8*nbytes)
    return bytes(sum(v<<i for i,v in enumerate(z[j:j+8])) for j in range(0,len(z),8))

def bitset(a):
    return bytes((v>>i)&1 for v in a for i in range(8))

def fields(work):
    b=verified(work/"binding/bridge34.u8",LAYER)
    need(len(b)==71680 and set(b)=={0,1})
    old=unpack(b,35840,1062)
    page=unpack(b,56296,SIZE)
    need(b.count(bitset(old))==b.count(bitset(page))==1)
    need(old==verified(work/"binding/symbolic.bin",BITS))
    need(page==verified(work/"binding/bridge.bin",PAGE)==image())
    return old,page

def supports(cell,q,trace):
    if trace[0] is None:
        need(not trace[2],"observed conflict invalidates only-hits covering theorem")
        return 0
    s=repaired(normalize(q),cell.policy)
    x=encode(k for k,p in CUES.items() if re.search(p,s))
    hit=sum(1<<i for i,(u,v,t,k) in enumerate(cell.router.rows)
            if k and RULES[i][0] in trace[2] and (x&u).bit_count()-(x&v).bit_count()>=t)
    need(hit)
    return hit

def minimum(masks):
    # Exact transversal by conditioning on one required row of the shortest clause.
    sets=tuple(sorted(set(masks)-{0},key=lambda m:(m.bit_count(),m)))
    essential=tuple(m for m in sets if not any((z&m)==z and z!=m for z in sets))
    @cache
    def dfs(gs):
        if not gs:return 0
        row=gs[0]
        best=None
        while row:
            bit=row&(-row)
            row-=bit
            candidate=bit|dfs(tuple(z for z in gs if not z&bit))
            if best is None or candidate.bit_count()<best.bit_count():best=candidate
        return best
    chosen=dfs(essential)
    need(all(k&chosen for k in sets))
    # Explicit disjoint-clause lower bound, adequate on these particular streams.
    union=0
    bound=0
    for m in essential:
        if not union&m:
            union|=m
            bound+=1
    need(bound<=chosen.bit_count())
    return chosen,dict(clauses=len(sets),irredundant=len(essential),size=chosen.bit_count(),
                       distinct_singletons=sum(x.bit_count()==1 for x in sets),
                       disjoint_lower_bound=bound)

def physical(work):
    record=json.loads(verified(D/"SEALED.json",SEALED))
    need(record["plan"]==fixed(work))
    old,page=fields(work)
    cell=Cell(old,page)
    clipped=Cell(bytes(len(old)),page)
    stats={}
    masks=[]
    keep=[]
    panels=[]
    for group in PANELS:
        q,past=bare(work,group)
        traces=[cell.trace(s) for s in q]
        predictions=[t[0] for t in traces]
        prod=protect(past,predictions)
        outputs={"guarded":predictions,MAIN:prod}
        for mode in ("explicit","permissive"):
            alt=Cell(old,page,mode)
            v=[alt.answer(s) for s in q]
            outputs[mode]=v
            outputs["protect_"+mode]=protect(past,v)
        for arm,values in outputs.items():
            need(sha(pack(values))==record["panels"][group]["runs"][arm]["digest"])
        local=[supports(cell,s,t) for s,t in zip(q,traces,strict=True)]
        masks.extend(local)
        keep.extend([0 if z is not None else m for z,m in zip(past,local,strict=True)])
        missing=[clipped.answer(s) for s in q]
        stats[group]=dict(rows=len(q),equal_streams=len(outputs),main_issued=sum(x is not None for x in prod),
            raw_issued=sum(x is not None for x in predictions),
            single_row_dependence=sum(m.bit_count()==1 for m in local),
            multiple_support=sum(m.bit_count()>1 for m in local),
            old_field_zero_changes=sum(x!=y for x,y in zip(predictions,missing)),
            old_field_zero_new=sum(x is None and y is not None for x,y in zip(predictions,missing)))
        panels.append((q,past,predictions,prod))
    cost={}
    for k,vs in [("guarded",masks),(MAIN,keep)]:
        chosen,cost[k]=minimum(vs)
        # This diagnostic mask is selected after seeing the outputs. Do not deploy it.
        changes=[(STEP*(i+1)-1,page[STEP*(i+1)-1]) for i in range(len(RULES)) if not chosen&(1<<i)]
        edit=bytearray(page)
        for pos,v in changes:edit[pos]=0
        child=Cell(old,bytes(edit))
        # Repeat all questions after actual writes. Reverse the log at the end.
        for q,past,predictions,prod in panels:
            answers=[child.answer(s) for s in q]
            if k==MAIN:need(protect(past,answers)==prod)
            else:need(answers==predictions)
        for pos,v in reversed(changes):edit[pos]=v
        need(bytes(edit)==page)
        cost[k]["opcodes_muted"]=len(changes)
    return dict(artifact=SEALED,layer_readout=LAYER,bits=71680,parent_page=BITS,page=PAGE,
                offsets=[35840,56296],opcode_rows=len(RULES),panels=stats,post_hoc_cover=cost,
                restored=True,physical_matrix_multiply_in_this_script=False)


if __name__=="__main__":
    sys.stdout.buffer.write(display(physical(Path(sys.argv[1]).resolve())))
