"""Map a fitted directed topology to a small HIA lookup. No train or test records required."""
from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def encode():
    slots={};dispatch={};digests={}
    for d,domain in enumerate(['airline','retail']):
        file=P.parent/'interaction'/('graph_select_'+domain+'.json')
        digests[domain]=sha(file.read_bytes())
        r=json.loads(file.read_text())
        for j,(s,lam) in enumerate(r['routes']['directed4']):
            k=domain+'/'+s+'/'+str(lam)
            dispatch[d,j]=slots.setdefault(k,len(slots)+1)
    assert len(slots)==9
    return slots,dispatch,digests
def asm(dispatch,kind):
    z=['hia-asm.v1 hepta.hia.program.v6 teacher_cell_dispatch','exports(cell_slot)',
       'fn cell_slot(d:u8,t:u8) -> (u8) effects() entry(entry)','block entry(d:u8,t:u8)']
    def emit(name,ty,body):
        z.append('  '+name+':'+ty+' = '+body)
        return name
    c=[emit('c'+str(i),'u8','const() {"value":'+str(i)+'}')for i in range(10)]
    d=[emit('d'+str(i),'bool',f'compare.eq(d,{c[i]})')for i in range(2)]
    t=[emit('t'+str(i),'bool',f'compare.eq(t,{c[i]})')for i in range(5)]
    last=c[0]
    if kind=='flat':
        for (u,v),slot in dispatch.items():
            key=str(u)+str(v)
            match=emit('ok'+key,'bool',f'bool.and({d[u]},{t[v]})')
            last=emit('out'+key,'u8',f'select({match},{c[slot]},{last})')
    else:
        for v in range(5):
            a,b=dispatch[0,v],dispatch[1,v]
            pick=emit('pick'+str(v),'u8',f'select(d0,{c[a]},{c[b]})')
            last=emit('out'+str(v),'u8',f'select({t[v]},{pick},{last})')
        ok=emit('ok','bool','compare.le(d,c1)')
        last=emit('checked','u8',f'select({ok},{last},c0)')
    return '\n'.join(z+['  ret('+last+')','end',''])
def generate():
    slots,dispatch,digests=encode()
    cases=[dict(arguments=[d,t],expected={'status':'returned','values':[dispatch.get((d,t),0)]},function='cell_slot')
           for d in (0,1,2,3,17,127,254,255)for t in (0,1,2,3,4,5,127,255)]
    w=dict(cases=cases,repetitions=1,schema='hepta.hia.agent.workload.v1',warmup_iterations=0)
    out={'workload.json':json.dumps(w,sort_keys=True,separators=(',',':'))+'\n',
         'slots.json':json.dumps(dict(slots=slots,input_digests=digests),sort_keys=True,indent=1)+'\n'}
    for k in ('flat','factored'):out[k+'.hia']=asm(dispatch,k)
    return out
if __name__=='__main__':
    for f,s in generate().items():(P/f).write_text(s)
