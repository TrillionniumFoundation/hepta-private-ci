"""Independent bit-mask and subset checks. These functions run only on sealed numerical outputs."""
from registry import *
from struct import pack as wire,unpack
sys.path[:0]=[str(FD),str(FW)]
from worlds import Weights
from native_world import Segment
from features import Basis

def raw_paths(q,p,u,widths,strict):
    a,n,*rs=q
    visits=macs=0
    def walk(xs,path):
        nonlocal visits,macs
        if len(path)==n:
            yield path,xs
            return
        r=rs[len(path)]
        key=xs[-1],r
        bucket=(xs[-1]-1)//128
        visits+=2
        macs+=37*(widths[bucket]+widths[30+bucket])
        sources=[u.get(key,p.get(key,()))] if strict else [u.get(key,()),p.get(key,())]
        for y in sorted({v[0] for v in sources if len(v)==1 and v[0] not in xs}):
            yield from walk(xs+(y,),path+((*key,y),))
    options=list(walk((a,),()))
    return options,visits,macs
class Oracle:
    def __init__(self,d,raw,seg):
        masks=Weights(d,raw,None,None)
        self.n=masks.n
        self.mapping={(a,r,b):(m,w) for a,rows in masks.by.items() for r,b,m,w in rows}
        self.basis=Basis(raw)
        self.seg=seg
        self.info=masks.info()
        self.consults=0
    def check(self,path):
        self.consults+=1
        pairs=[self.mapping.get(e,(0,0)) for e in path]
        active=0
        for _,a in pairs:active|=a
        compatible=self.seg.intersect([m for m,_ in pairs],active,self.n)
        direct=self.basis.witness(path)
        need(not direct or compatible)
        return bool(compatible),direct

def inspect(q,p,u,widths,epoch,oracle):
    a,n,*rs=q
    zero=[0]*5
    if not (1<=a<=3775 and 1<=n<=4 and all(r in REL for r in rs[:n]) and not any(rs[n:])):
        return [1,0,*zero,0,0]
    if epoch==4:return [5,0,*zero,0,0]
    options,reads,macs=raw_paths(q,p,u,widths,epoch in (1,8))
    selected=[]
    for path,xs in options:
        if epoch==1:
            selected.append(xs)
            continue
        any_support,writes=oracle.check(path)
        ok=any_support if epoch==2 else writes==n if epoch==9 else writes>0
        if ok:selected.append(xs)
    if len({v[-1] for v in selected})>1:return [4,0,*zero,reads,macs]
    if not selected:return [3 if options else 2,0,*zero,reads,macs]
    result=min(selected)
    return [0,result[-1],*result,*([0]*(5-len(result))),reads,macs]

def votes(items):
    # Conditional and exact when the role runs within the frozen budget.
    stream=[[16,0]]
    prev=16
    output=[]
    raw=[wire('<BH5HBI',1,0,0,0,0,0,0,0,0)]
    for item in items:
        status,y=item[:2]
        limbs=[((y-1)>>(4*j))&15 if y else 16 for j in range(3)]
        output.append([status,y,*limbs])
        raw.extend([wire('<BH5HBI',*item)]*6)
        for v in limbs:
            stream.append([v,0] if v==prev else [16,2<<24])
            stream.append([v,0])
            prev=v
    stream.append([16,0])
    raw.append(raw[-1])
    return output,stream,sha(b''.join(raw))

def verify(ordered,physical,raw,receipt,meta,d,p,u,groups,deps,tmp):
    with tempfile.TemporaryDirectory(dir=tmp) as td:
        seg=Segment(deps,Path(td))
        need(seg.identity==read(FW/'NATIVE.json')['identity'])
        atoms=[(e,) for e in sorted({e for g in groups for e in g})]
        arms=[Oracle(d,w,seg) for w in (groups,mixed(groups),atoms)]
        output=[]
        for k,(rows,s) in enumerate(zip(raw,receipt['stages'],strict=True),1):
            engine=arms[1 if k==6 else 2 if k==7 else 0]
            need(rows==[inspect(q,p,u,meta['widths'],k,engine) for q in ordered])
            index=dict(zip(ordered,rows,strict=True))
            surveys=[]
            for j,batch in enumerate(s['formal']):
                codes=physical[24*j:24*(j+1)]
                expected=votes([index[q] for q in codes])
                need((batch['formal'],batch['votes_error'],batch['drives'])==expected)
                need(batch['steps']==batch['role_replays']==batch['generic_denials']==146)
                need(batch['authority']=='DENY_ALL' and batch['weights']==s['weights'])
                need(batch['generation']==k and batch['gate_negative']==7 and batch['neuron_reopens']==2)
                need(batch['resource_overruns']==0 and batch['guard_cases']==sum(y[1]>0 for y in expected[0])*8)
                need(batch['nonabstained']==sum(ix!=16 for ix,e in expected[1]))
                if j==3:
                    need(all(expected[0][i]==expected[0][i+1] for i in range(0,24,2)))
                cost=lambda phase:sum(r['bytes'] for r in batch[phase].values())
                surveys.append(dict(start=cost('initial_files'),end=cost('final_files'),
                    answers=sum(y[1]>0 for y in expected[0]),ignored=batch['first_pass_ignored'],
                    guards=batch['guard_cases'],binding=batch['tuple']))
            need(s['packed']==meta['parameters']+16*s['groups'])
            output.append(dict(epoch=k,weights=s['weights'],address_digest=s['numeric'],packed=s['packed'],
                groups=s['groups'],visits=sum(r[-2] for r in rows),macs=sum(r[-1] for r in rows),batches=surveys))
        need(raw[2]==raw[4] and output[2]['weights']==output[4]['weights'])
        need(len({k['batches'][0]['binding'] for k in output})==9)
        for a,b in zip(receipt['stages'][2]['formal'],receipt['stages'][4]['formal'],strict=True):
            need(a['formal']==b['formal'] and a['votes_error']==b['votes_error'] and a['tuple']!=b['tuple'])
        need(all(not v[1] for v in raw[3]) and all(not q['answers'] for q in output[3]['batches']))
        return dict(stages=output,hias=seg.count,words=seg.words,
            reference=[dict(groups=w.n,mask_bytes=w.info['semantic_bits_bytes'],calls=w.consults) for w in arms])
