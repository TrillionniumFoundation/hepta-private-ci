"""Cold and warm byte-level scoring. No corpus identifiers given to the predictor."""
import sys,json,tempfile,os,re
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from structure import ARMS,h,run,check,sha,P,R,judge,bench,streams,build,evaluate
from audit import inspect

def seal():
    body=(D/'SOURCE.sha256').read_bytes()
    for line in body.decode().splitlines():
        digest,name=line.split()
        assert name==Path(name).name
        check(D/name,digest)
    return sha(body)
def values_overlap(work,values):
    # Audit only the named corpus files, without opening any unrelated data.
    sources=[work/'story31/source.txt']+[work/'books31'/(str(b)+'.txt') for b in h.inputs.order]
    for folder,sroot in [(R,'joint_context_rank'),(P,'joint_context_projection'),(P.parent/'joint_context_return','context_return')]:
        reg=json.loads((folder/'REGISTER.json').read_bytes())
        sources.extend(work/sroot/'new'/(str(tag)+'.txt') for tag in reg['books'])
    sources.extend(work/'joint_context_domain/books'/(str(t)+'.txt') for t in streams.editions3.BOOKS)
    sources.extend(work/'joint_context_domain/releases'/(str(t)+'.bytes') for t in range(3))
    lookup=set(values.splitlines())
    answer=[]
    for file in sources:
        text=file.read_bytes()
        hits=set()
        for m in re.finditer(rb'[A-P]{16,}',text):
            for pos in range(m.start(),m.end()-15):
                if text[pos:pos+16] in lookup:hits.add(text[pos:pos+16])
        answer.append(dict(bytes=len(text),digest=sha(text),matching_ids=len(hits)))
    return answer
def pairs(scores,pick,j):
    if not np.any(pick):return {}
    table=scores[pick]
    out={}
    for i,name in enumerate(ARMS):
        d=table[:,i]-table[:,j]
        out[name]=[len(d),int((d[:,2]>0).sum()),int((d[:,2]<0).sum()),float(d[:,0].sum()),float(d[:,1].sum())]
    return out
def metrics(scores):
    return {a:run.metrics(scores[:,j]) for j,a in enumerate(ARMS)}
def decode(raw,data):
    assert np.isfinite(raw).all()
    scores=raw[:,:42].copy().reshape(-1,len(ARMS),3)
    scores[:,:,2]=scores[:,:,2]==np.frombuffer(data,'u1')[:,None]
    assert np.array_equal(scores[:,5,2],scores[:,3,2])
    return scores
def trace(raw):
    # Process the trace as a contiguous view, without expanding it in memory.
    import hashlib
    return hashlib.sha256(memoryview(raw).cast('B')).hexdigest()
def groups(stage,raw,data,plan,scores):
    judge.np=np
    judge.NAMES=ARMS
    h.editions.BOOKS=plan['sources']
    tag,detail=judge.groups(raw[:,np.r_[0:30,42]],data,plan,(stage/'base').read_bytes(),scores)
    detail['paired_fields']=['n','recovered','lost','sum_nll_difference','sum_brier_difference']
    for base in ['share10','bounded_s','group','pool']:
        detail['vs_'+base]={z:pairs(scores,tag==i,ARMS.index(base)) for i,z in enumerate(judge.CATEGORIES)}
    book=np.zeros(len(data),int)
    for p in plan['pieces']:
        book[p['t']:p['t']+p['hi']-p['lo']]=p['title']
    detail['novel_book']={str(b):judge.packed(scores,(tag==4)&(book==b)) for b in plan['sources']}
    detail['novel_vs_group']={str(b):pairs(scores,(tag==4)&(book==b),6) for b in plan['sources']}
    return tag,detail

def cold(stage,work,plan,seq):
    raw,cost=evaluate(stage,seq,'live',np)
    ctrl,cost_ctrl=evaluate(stage,seq,'control',np)
    assert np.array_equal(raw,ctrl)
    del ctrl
    prefix=16384
    tail,_=evaluate(stage,seq[:prefix]+b'X'*139,'control',np)
    assert np.array_equal(tail[:prefix],raw[:prefix])
    del tail
    old,prior=bench.evaluate(stage,seq,'control')
    assert np.array_equal(old[:,np.r_[0:18,21:24]],raw[:,:21])
    assert np.array_equal(old[:,42],raw[:,42])
    del old
    scores=decode(raw,seq)
    strict=run.invoke(stage,seq,'control')
    ref=run.decode(strict)
    assert np.array_equal(ref[:,[7,8,9,17]],scores[:,:4])
    del strict
    snapshots=h.inputs.snapshots(work,stage,seq,ref,points=(32768,131072,len(seq)))
    del ref
    accounts=inspect(raw,scores,seq,np)
    tag,detail=groups(stage,raw,seq,plan,scores)
    novel=tag==4
    assert novel.any()
    whole=metrics(scores)
    layer=metrics(scores[novel])
    current=layer['union']
    gain=current['hits']-layer['group']['hits']
    gap=max(0,layer['pool']['hits']-layer['group']['hits'])
    passed=dict(gain=gain,pool_gap_before=gap,pool_gap_after=max(0,layer['pool']['hits']-current['hits']),
                novelty=bool(gain>0 and current['sum_nll']<layer['group']['sum_nll'] and 2*gain>=gap),
                beats_pool_hits=current['hits']>=layer['pool']['hits'],
                beats_pool_nll=current['sum_nll']<=layer['pool']['sum_nll'])
    improvements={}
    for k,base in enumerate(ARMS):
        changes=scores[:,7]-scores[:,k]
        l,b,hits=changes.sum(axis=0)
        recovery=int((changes[:,2]>0).sum())
        losing=int((changes[:,2]<0).sum())
        improvements[base]=dict(nll=float(l),brier=float(b),hits=int(hits),won=recovery,lost=losing,
              all_three=bool(l<0 and b<0 and hits>0),noninferior_hits=bool(l<0 and b<0 and hits>=0))
    passed.update(preservation=all(improvements[z]['all_three'] for z in ['share10','bounded_s']),
                  group_secondary=improvements['group']['noninferior_hits'])
    passed['both']=passed['novelty'] and passed['preservation']
    result=dict(trace=trace(raw),identical_control=True,tail_prefix=prefix,snapshots=snapshots,**accounts,
                whole=whole,layer=layer,differences=improvements,checks=passed)
    if plan['kind']=='fresh':
        values={}
        for label,start in [('first',8),('repeat',40)]:
            block=scores.reshape(-1,64,len(ARMS),3)[:,start:start+16]
            full=block[:,:,:,2].all(axis=1).sum(axis=0)
            values[label]=dict(metrics=metrics(block.reshape(-1,len(ARMS),3)),whole_ids={a:int(full[j]) for j,a in enumerate(ARMS)})
        result['values']=values
        result['checks']=dict(illustrative_only=True)
    timing=dict(intervention=cost,control=cost_ctrl,old=prior)
    return result,detail,timing,(scores.copy(),tag.copy())

def transfer(stage,plans,parts,target,cold_score,cold_tag):
    source='books' if target=='code' else 'code'
    offset=len(parts[source])
    seq=parts[source]+parts[target]
    assert offset==196608 and len(seq)==2*offset
    raw,cost=evaluate(stage,seq,'control',np)
    scores=decode(raw,seq)
    accounts=inspect(raw,scores,seq,np)
    plan=dict(sources=plans[source]['sources']+plans[target]['sources'],
              pieces=plans[source]['pieces']+[{**row,'t':row['t']+offset} for row in plans[target]['pieces']])
    observed,_=groups(stage,raw,seq,plan,scores)
    label=observed[offset:]
    final=scores[offset:]
    contrasts={}
    for n in (1024,8192,32768,len(final)):
        outcomes={}
        for j,arm in enumerate(ARMS):
            gap=final[:n,j]-cold_score[:n,j]
            outcomes[arm]=dict(delta=gap.sum(axis=0).tolist(),gain=int((gap[:,2]>0).sum()),loss=int((gap[:,2]<0).sum()))
        contrasts[str(n)]=outcomes
    return dict(source=source,target=target,trace=trace(raw),prefix=trace(raw[:offset]),contrasts=contrasts,**accounts,
             changes=int(np.sum(label!=cold_tag)),counts={z:int((label==k).sum())for k,z in enumerate(judge.CATEGORIES)},
             warm=metrics(final),cold_novel_scored_warm=metrics(final[cold_tag==4]),warm_novel_scored_warm=metrics(final[label==4])),cost

def main(work,out):
    global np
    identity=seal()
    val=(D/'VALUES.txt').read_bytes()
    reg,data=streams.material(work/'joint_context_domain',val)
    assert reg==json.loads((D/'REGISTER.json').read_bytes())
    out.mkdir()
    root=work/'joint_context_domain'
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)
        project=build(work,stage)
        np=bench.np=h.inputs.np
        result={}
        clocks={}
        cache={}
        hot={}
        for key,plan in reg['streams'].items():
            score,table,clock,record=cold(stage,work,plan,data[key])
            score['parts']=run.write(out,'PARTS_'+key+'.json',table)
            if key!='fresh':cache[key]=record
            result[key]=score;clocks[key]=clock
        run.write(out,'COLD.json',dict(source=identity,projection=project,overlap=values_overlap(work,val),streams=result))
        run.write(out,'COST_COLD.json',clocks)
        timing={}
        for key in ('books','code'):
            sample,cost=transfer(stage,reg['streams'],data,key,*cache[key])
            assert sample['prefix']==result[sample['source']]['trace']
            sample['source_ref']=identity
            hot[key]=sample;timing[key]=cost
        run.write(out,'TRANSFER.json',hot)
        run.write(out,'COST_TRANSFER.json',timing)
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('WORK_ROOT NEW_DIR')
    main(*[Path(a).resolve() for a in sys.argv[1:]])
