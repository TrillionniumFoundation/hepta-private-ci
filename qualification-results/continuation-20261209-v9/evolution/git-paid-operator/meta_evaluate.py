"""Stream only public current cues and already-paid receipts into a cold isolated block worker."""
from pathlib import Path
import hashlib,json,math,os,resource,shutil,statistics,subprocess,time
from fractions import Fraction
from git_meta_owner import ROOT,BASE,SALT,canonical,digest,inspect,write

def get(p):return json.loads(p.read_bytes())
def cold_args(code):
    cmd=[shutil.which('bwrap'),'--unshare-all','--die-with-parent','--ro-bind','/usr','/usr','--dev','/dev','--proc','/proc','--tmpfs','/tmp','--chdir','/tmp','--clearenv','--setenv','LC_ALL','C']
    for s in ('/bin','/lib','/lib64'):
        if os.path.islink(s):cmd+=['--symlink',os.readlink(s),s]
        elif os.path.exists(s):cmd+=['--ro-bind',s,s]
    return cmd+['--','/usr/bin/python3','-ISu','-c',code]
def probe(i):return i%8==int.from_bytes(hashlib.sha256(SALT+str(i//8).encode()).digest(),'big')%8
def sign(ds):
    w=sum(x>0 for x in ds);l=sum(x<0 for x in ds)
    return dict(w=w,l=l,ties=len(ds)-w-l,one_sided=str(Fraction(sum(math.comb(w+l,i) for i in range(w,w+l+1)),2**(w+l))))
def main():
    fit=ROOT/'fit';seals=get(fit/'FROZEN.json');manifest=get(ROOT/'ENROLLMENT.json')
    public=get(ROOT/'public'/'transfer.json');owned=get(ROOT/'owner'/'transfer.json')
    assert len(owned)==public['n'] and digest((ROOT/'owner'/'transfer.json').read_bytes())==manifest['transfer']['source_private']
    start=public['train']+public['fit'];end=public['n'];assert len(public['labels'])==start
    out=ROOT/'terminal-a';out.mkdir(mode=0o700);code=(BASE/'meta_infer.py').read_text();box=cold_args(code)
    pidset=set();observations=[];forecasts={};block_costs=[];t0=time.monotonic_ns()
    for arm in ('G0','G1','G2','ordinary'):
        rules=fit/(arm+'.json');assert digest(rules.read_bytes())==seals['seals'][arm]
        heads=get(rules)['heads'];ns=out/arm;ns.mkdir()
        last=ns/'initial.json';fingerprint=write(last,dict(through=start-1,credit={}))
        forecasts[arm]=[]
        for block,base in enumerate(range(start,end,8)):
            count=min(8,end-base);assert digest(last.read_bytes())==fingerprint
            clk=time.monotonic_ns();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
            proc=subprocess.Popen(box,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);pidset.add(proc.pid)
            def put(x):proc.stdin.write(canonical(x));proc.stdin.flush()
            def reply():
                line=proc.stdout.readline()
                if not line:raise ValueError(('worker closed early',arm,base,proc.stderr.read()[:400]))
                return json.loads(line)
            put(dict(count=count,state=get(last),heads=heads))
            paid_cpu=0
            for i in range(base,base+count):
                put(dict(index=i,crate=public['crates'][i]));p=reply();assert p['index']==i and len(p['p'])==8 and all(0<=v<=1 for v in p['p'])
                forecasts[arm].append(p['p'])
                if probe(i-start):
                    src,run=inspect(owned[i]['parent'],owned[i]['commit']);assert src['source']==owned[i]['source']
                    y=src['labels'][4:];put(dict(i=i,y=y));observations.append(dict(arm=arm,i=i,y=y,**run));paid_cpu+=run['cpu_ns']
                else:put(None)
            state=reply();proc.stdin.close();err=proc.stderr.read();assert proc.wait()==0 and not err and state['through']==base+count-1
            last=ns/('after-%04d.json'%block);fingerprint=write(last,state);after=resource.getrusage(resource.RUSAGE_CHILDREN)
            block_costs.append(dict(arm=arm,block=block,model_wrapper_pid=proc.pid,final_state=fingerprint,wall_ns=time.monotonic_ns()-clk,launcher_children_plus_paid_git_cpu_ns=round(1e9*((after.ru_utime-cpu.ru_utime)+(after.ru_stime-cpu.ru_stime))),inside_paid_git_cpu_ns=paid_cpu))
        write(ns/'FROZEN-PREDICTIONS.json',forecasts[arm])
    # The independent full Git census starts after all 32 prediction streams are durably sealed.
    truths=[];positives=[0]*8;census=[]
    for i in range(start,end):
        src,run=inspect(owned[i]['parent'],owned[i]['commit'])
        assert src['source']==owned[i]['source'] and src['labels']==owned[i]['labels']
        ys=src['labels'][4:];truths.append(ys);positives=[a+b for a,b in zip(positives,ys)];census.append(dict(i=i,y=ys,**run))
    stats={};rowloss={}
    for arm,fore in forecasts.items():
        losses=[[(p-y)**2 for p,y in zip(fs,ys)] for fs,ys in zip(fore,truths)]
        per=[statistics.mean(z[j] for z in losses) for j in range(8)]
        rowloss[arm]=[statistics.mean(z) for z in losses]
        events=[r for r in observations if r['arm']==arm]
        assert all(r['y']==truths[r['i']-start] for r in events)
        stats[arm]=dict(mean_brier=statistics.mean(per),task_brier=per,paid=len(events),git_cpu_ns=sum(r['cpu_ns'] for r in events),git_wall_ns=sum(r['wall_ns'] for r in events),cold_blocks=sum(r['arm']==arm for r in block_costs))
    gain=[a-b for a,b in zip(rowloss['G0'],rowloss['G2'])]
    blocks=[statistics.mean(gain[i:i+8]) for i in range(0,len(gain),8)];st=sign(blocks)
    passed=all(stats['G2']['mean_brier']<stats[k]['mean_brier'] for k in ['G0','G1','ordinary']) and Fraction(st['one_sided'])<=Fraction(1,20)
    common=len(set(tuple(r['y']) for r in census))
    write(out/'PAID-RECEIPTS.json',observations);write(out/'CENSUS.json',census);write(out/'COLD-OPERATIONS.json',block_costs)
    result=dict(pre_registration='d0f4db0fa772b5d5310306cba7214ec361565853',train=seals,held_commits=end-start,task_count=8,held_positive=positives,distinct_outcome_vectors=common,arms=stats,
        block_gains=blocks,paired=st,primary_passed=passed,total_external_git=len(observations)+len(census),census=len(census),model_wrappers=len(pidset),
        git_cpu_ns=sum(r['cpu_ns'] for r in observations+census),git_wall_ns=sum(r['wall_ns'] for r in observations+census),wall_ns=time.monotonic_ns()-t0)
    write(out/'RESULT.json',result);print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
