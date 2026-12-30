"""Post-hoc audit only. Reconstruct truth, a direct rule, every patch and every published prefix separately."""
import json,sys,hashlib,base64,zlib,tempfile,subprocess,random
from functools import lru_cache
from collections import Counter,defaultdict
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'policy_head_v9'))
from proof import reference
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return json.loads((D/name).read_bytes())
def rebuild(root):
    # Original labels are used only here, in a separate process after prediction and training.
    assert all((D/name).is_file() for name in ['RESULTS.json','HEADS.json','AUDIT.z.base64'])
    with tempfile.TemporaryDirectory(dir=D) as t:
        subprocess.run([sys.executable,'-I','-B',str(D.parent/'fact_feedback/observe.py'),
            root/'mq_cf_fixed',root/'mq_extension',root/'mq_features',root/'mq_world_blind',t],
            check=True,stdout=subprocess.PIPE)
        for s in ('dev','new'):
            name=s+'_ledger.json'
            assert (Path(t)/name).read_bytes()==(root/'feedback_logs'/name).read_bytes()
def dataset(root,s):
    receipt=json.loads((root/'feedback_logs'/(s+'_ledger.json')).read_bytes())
    original=json.loads((root/'mq_features'/(s+'_input.json')).read_bytes())
    cand=json.loads((root/'mq_world_blind'/(s+'_answers.json')).read_bytes())
    groups=[]
    for j in range(0,len(original),3):
        x=[(original[t],len(cand[t]['bound'][1]['winner'])) for t in range(j,j+3) if original[t] is not None]
        if not x:continue
        y=receipt[len(groups)]
        assert [v for v,h in x]==[u[:2] for u in y]
        groups.append(tuple((a+16*b,h,q) for (v,h),(a,b,q) in zip(x,y,strict=True)))
    assert len(groups)==len(receipt)
    return groups
def orders(a,b):
    def chunk(x):return [x[k:k+128] for k in range(0,len(x),128)]
    c=a+b
    return {'dev_new':(chunk(a)+chunk(b),len(chunk(a))),'new_dev':(chunk(b)+chunk(a),len(chunk(b))),
            'pooled':(chunk(c),0),'reverse':(chunk(c[::-1]),0),'shuffle':(chunk(random.Random(40909).sample(c,len(c))),0)}
def old(a):return int(a%2 and (a//16)&20!=0)
valid=sorted(16*(x+4*y+16*z)+i for i in [0,1,3,7,8,9,11,15] for x in [0,2,3] for y in [0,2,3] for z in range(8))
vacant=sorted(set(range(2048))-set(valid))
codes={(a,d):a if d==2 else vacant[(d-3)*576+j] for j,a in enumerate(valid) for d in (2,3,4)}
assert len(set(codes.values()))==1728 and len(vacant)==1472
BASE=frozenset(s for s in range(2048) if old(s))
@lru_cache(maxsize=None)
def as_f32(bits):
    x=[0]*128
    for s in bits:x[s//16]+=1<<(s%16)
    return reference(tuple(x))
def delta(bits,entry):
    want=bits^frozenset(entry['xor'])
    assert entry['digest']==sha(as_f32(want)) and entry['columns']==len({s//16 for s in entry['xor']})
    assert entry['changed_bytes']==sum(q!=r for q,r in zip(as_f32(bits),as_f32(want)))
    return want
def summary(votes):
    c=Counter(correct=0,wrong=0,intercept=0,missed=0,gained=0,lost=0,added_bad=0,removed_bad=0)
    for a,y,h in votes:
        c['correct' if y and h else 'intercept' if not(y or h) else 'missed' if y else 'wrong']+=1
        if old(a)!=h:c['gained' if y and h else 'lost' if y else 'added_bad' if h else 'removed_bad']+=1
    c['utility']=c['correct']-4*c['wrong']
    return dict(c)
def direct(a,items,method,previous):
    if method=='frozen':return old(a)
    g=sum(q for k,q in items)
    n=len({k for k,q in items})
    b=len(items)-g
    if method=='value':return old(a) if g==4*b else int(g>4*b)
    limit=1 if method.endswith('1') or method=='single' else 3
    if n>=limit and g*b==0:return int(g>0)
    if method in ('single','confirmed'):return old(a)
    return previous
def verify(name,m,pages,cut,row,model,proof,committed,output):
    k=3 if m.startswith('depth') else 2 if m.startswith('long') else 1
    target={(a,min(d,k+1)):old(a) for a in valid for d in (2,3,4)}
    matrix=BASE
    stack=[]
    if proof['initial']:
        stack.append(sha(as_f32(matrix)))
        matrix=delta(matrix,proof['initial'])
    votes,history,fixed,retained=[],[],[],set()
    past=defaultdict(list)
    lost=set()
    audit=Counter(old_good=0,old_bad=0,with_new_good=0,with_new_bad=0,exposed=0)
    events=0
    for i,(page,receipt) in enumerate(zip(pages,proof['batches'],strict=True),1):
        def remap(a,d):return (a,min(d,k+1))
        assert all((codes[x] in matrix)==bool(h) for x,h in target.items())
        pred=[(a,label,target[remap(a,d)]) for r in page for a,d,label in r]
        committed[i-1][m]=[p for a,y,p in pred]
        assert summary(pred)==receipt['pre']
        votes.extend(pred)
        if cut and i>cut:
            z=[(a,y,frozen[remap(a,d)]) for r in page for a,d,y in r]
            committed[i-1]['transfer_'+m]=[p for a,y,p in z]
            fixed.extend(z)
        n=len(history)
        for group in page:
            events+=1
            for a,d,y in group:
                key=remap(a,d)
                past[key].append((events,y))
                history.append((a,key,y))
        nxt=target.copy()
        for key,items in past.items():nxt[key]=direct(key[0],items,m,target[key])
        older=[0,0]
        current=[0,0]
        different=[0,0]
        before=after=0
        for t,(a,key,y) in enumerate(history):
            v,w=target[key],nxt[key]
            before+=(5*y-4)*v
            after+=(5*y-4)*w
            if v==y and w!=y:
                current[y]+=1
                if t<n:older[y]+=1
            if v==y or w==y:retained.add(t)
            if t in retained and w!=y and t not in lost:
                lost.add(t)
                different[y]+=1
        if m.startswith(('long','depth','keep')):assert len(lost)==0
        assert receipt['loss']==[current[1],current[0],different[1],different[0]]
        assert receipt['prefix']==[before,after]
        audit.update(old_good=older[1],old_bad=older[0],with_new_good=current[1],with_new_bad=current[0])
        for e in receipt['edits']:
            assert e['version']==2*audit['rejections']+len(stack)+1
            other=delta(matrix,e)
            if e['kind']=='issued':
                stack.append(sha(as_f32(matrix)))
                matrix=other
                audit['exposed']+=len(e['xor'])
            else:
                assert e['kind']=='rejected' and e['restored']==dict(serial=e['version']+1,sha256=sha(as_f32(matrix)))
                assert all((a in other)!=(a in matrix) for a in e['conflict'])
                audit['rejections']+=1
        assert receipt['sha256']==sha(as_f32(matrix))
        assert receipt['serial']==2*audit['rejections']+len(stack)
        assert all((codes[x] in matrix)==bool(y) for x,y in nxt.items())
        target=nxt
        if i==cut:frozen=nxt.copy()
    assert summary(votes)==row['pre']
    assert summary([(a,y,target[key]) for a,key,y in history])==row['final']
    if cut:assert summary(fixed)==row['transfer']
    assert [t['sha256'] for t in proof['undo']]==stack[::-1]
    assert as_f32(matrix)==zlib.decompress(base64.b64decode(model['F32']['zlib_f32']))
    assert model['F32']['sha256']==row['end_sha']==sha(as_f32(matrix))
    audit['distinct_losses']=len(lost)
    if m in ('confirmed','value') and not cut:
        ref={'pooled':'forward','reverse':'backward','shuffle':'shuffle'}[name]
        counts=read('../fact_feedback/CHECK.json')['both_'+m+'_'+ref]
        assert counts['prior_correct_removed']==audit['old_good'] and counts['prior_wrong_restored']==audit['old_bad']
    output[m]=audit
def main(root):
    rebuild(root)
    a,b=dataset(root,'dev'),dataset(root,'new')
    data=read('RESULTS.json')
    heads=read('HEADS.json')
    audit=json.loads(zlib.decompress(base64.b64decode((D/'AUDIT.z.base64').read_bytes())))
    report={}
    for name,(order,cut) in orders(a,b).items():
        group={}
        chosen=[{} for _ in order]
        for m,row in data['streams'][name].items():
            verify(name,m,order,cut,row,heads[name][m],audit[name][m],chosen,group)
        tokens=[sha(pack(([[[a,d] for a,d,y in x] for x in part],f))) for part,f in zip(order,chosen)]
        assert tokens==audit[name]['commitments']
        report[name]=group
    print(pack(dict(streams=report,held_blocks=len(audit)*len(order),raw_labels_verified=sum(map(len,a+b)),
        distinct_heads=as_f32.cache_info().misses,version_checks=sum(len(v)*len(order) for v in report.values()))).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    main(Path(sys.argv[1]).resolve())
