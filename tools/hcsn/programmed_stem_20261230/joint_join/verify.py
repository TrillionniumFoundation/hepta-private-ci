"""Use the same two child pages for HIA generation, switching, and spoken numeric candidates."""
from pathlib import Path
import sys,json,hashlib,itertools,struct
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from reader import Joined,pages,check,sha,E,np
from inputs import read
from sample import Portable

def reject(fn,*args):
    try:fn(*args)
    except ValueError:return 1
    raise AssertionError('accepted invalid input')
def flip(b,i):return b[:i]+bytes([b[i]^1])+b[i+1:]
def to_symbols(rows):
    return np.array([[1 if j=='+' else -1 for j in r['observations']] for r in rows],dtype='i1')
def history(subject,call,work,enabled,full):
    rows,_,plans=read(work/'lp25')
    panel=json.loads((E/'joint_belief_patch'/'RESULTS.json').read_bytes())
    x=to_symbols(rows)
    z=call(x,shadow=True)
    record=dict(symbols=sha(x.tobytes()),hits=np.flatnonzero(z['vote']).tolist(),train={},windows=[])
    for rep in ['hcsn','ewma']:
        p=plans[rep]
        v=z[rep][p['constraint_row_indices']]*p['constraint_signs']
        expected=354 if enabled else 346
        check((v>=p['required_margins']).sum()==expected,rep)
        record['train'][rep]=dict(certified_observed=expected,score=sha(z[rep].tobytes()))
    check(record['hits']==(p['selected_target_row_indices'] if enabled else []),'hit set')
    for j,meta in enumerate(panel['rows']):
        with np.load(work/'lp25'/'heldpatch3'/(str(j)+'.npz'),allow_pickle=False) as f:x=f['x']
        check(sha(x.tobytes())==meta['symbols'],'panel')
        both=x.shape[1] in (64,96,128)
        z=call(x,shadow=both)
        old='_r12' if enabled else '_pst2'
        score={k:sha(z[k].tobytes()) for k in ('hcsn','ewma')}
        for k,v in score.items():check(v==meta['arms'][k+old]['score'],'replay '+k)
        r=dict(scene=meta['scene'],n=len(x),scores=score,hits=int(np.count_nonzero(z['vote'])))
        if both:
            ref=subject.exact(x,subject.status(x)['features'])
            check(np.array_equal(ref>0,z['q28']>0),'shadow')
            gap=float(np.max(abs(ref-z['q28'])))
            check(gap<2**-21,'precision')
            r.update(q28=sha(z['q28'].tobytes()),fallback=int(z['fallback'].sum()),max_error=gap)
        record['windows'].append(r)
    return record
def spec(solve):
    aliases=(('加','plus','add','增加'),('乘以','mul','乘','times'),('上限','min','atmost','取小'),('下限','max','atleast','取大'),('减去','take','扣除','remove'),('差距','相差','distance','diff'))
    seq=hashlib.sha256()
    for j,words in enumerate(aliases):
        for x in range(256):
            for y in range(256):
                solution=(x+y,x*y,min(x,y),max(x,y),max(0,x-y),abs(x-y))[j]
                got=solve(str(x)+' | '+words[(x+y)%4]+' '+str(y))
                check(solution==got,'pair')
                seq.update(struct.pack('<I',got))
    return seq.hexdigest()

def compose(x,call,solve,speak,voice,labels):
    # Both alternatives are present before the signal. A candidate never commits an external action.
    result=call(x,shadow=True)
    response=hashlib.sha256()
    tally={}
    table={}
    for k in ('hcsn','ewma','q28'):
        vals=[]
        for i,u in enumerate(result[k]):
            a=40+(11*i)%50
            b=1+(7*i)%29
            cmd=str(a)+' | '+('增加' if u>0 else '扣除')+' '+str(b)+' | 乘以 2 | 上限 233'
            out=solve(cmd)
            check(out==min(233,2*(a+(b if u>0 else -b))))
            answer=min(233,2*(a+b*int(labels[i])))
            check((out==answer)==((u>0)==(labels[i]>0)))
            vals.append(int(out==answer))
            if out not in table:
                pcm=speak(out)
                check(np.array_equal(pcm,voice.render([10]+list(map(int,str(out))))),'speech')
                table[out]=(bytes.fromhex(sha(pcm.tobytes())),len(pcm))
            response.update(struct.pack('<I',out)+table[out][0])
        tally[k]=sum(vals)
    return dict(rows=len(x),correct=tally,unique_waveforms=len(table),samples=sum(t[1] for t in table.values()),digest=response.hexdigest())

def run(work,folder,out,active,full):
    a,b=pages(folder,out,active,full)
    subject=Joined(a,b,active)
    blocked={'vocabulary','edit','patch','head','chosen','adjust','embed','build'}
    check(not blocked.intersection(sys.modules),'author import')
    refused=reject(Joined,a,b,1-active)
    for i in (0,8*4864,8*5429,8*5504,8*5523,8*6440,8*6528,8*7565,71679):
        refused+=reject(Joined,a,flip(b,i),active)
    for i in (0,25248,71679):refused+=reject(Joined,flip(a,i),b,active)
    with subject.run(work) as (call,solve,speak,proof):
        check(len(proof)==6,'programs')
        cases=spec(solve)
        print(active,'CPU primitives',cases,flush=True)
        state=history(subject,call,work,active,full)
        print(active,'histories',state['train'],flush=True)
        rows,_,_=read(work/'lp25')
        x=to_symbols(rows)
        result=compose(x,call,solve,speak,Portable(),[r['label'] for r in rows])
        for bad in ['', '3 | open 8', '256 | take 1', '3 | 加 1.5', '1 | mul 1 | 加 2 | 加 1 | 加 3']:
            refused+=reject(solve,bad)
        for v in [-1,10000,True,1.2]:refused+=reject(speak,v)
        for v in [x[:0],x.astype('f8'),x[:,:0],np.zeros_like(x),np.ones((1,129),'i1')]:refused+=reject(call,v)
        refused+=reject(lambda:call(x[:,:13],shadow=True))
        a43=solve('8 | 增加 2 | 乘以 5 | 上限 43')
        pcm=speak(a43)
        check(a43==43 and len(pcm)==26765,'example')
    refused+=reject(speak,0)+reject(solve,'1 | add 1')+reject(call,x)
    check(refused==31,'refusals')
    return dict(active=active,refused=refused,pcm_43=sha(pcm.tobytes()),example=a43,compiler=proof,
                pairs=393216,pair_digest=cases,paired=result,state=state)
if __name__=='__main__':
    work,folder,out=map(Path,sys.argv[1:4])
    active=int(sys.argv[4]);full=int(sys.argv[5])
    rec=run(work,folder,out,active,full)
    raw=(json.dumps(rec,indent=1,sort_keys=True)+'\n').encode()
    dst=out/('use_'+str(active)+'_'+str(full)+'.json')
    if dst.exists():check(dst.read_bytes()==raw,'repeat')
    else:
        with dst.open('xb') as f:f.write(raw)
    print(active,rec['paired'],sha(raw),flush=True)
