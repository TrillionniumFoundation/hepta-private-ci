"""Run cold isolated policies, independently pay the Git owner, then score frozen per-step forecasts."""
import collections,hashlib,json,math,os,resource,shutil,statistics,subprocess,sys,time
from fractions import Fraction
from pathlib import Path
from enroll import target,write

root=Path(__file__).resolve().parent
salt=b'hepta-timed-credit-v1'
def get(p):return json.loads(p.read_bytes())
def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(q):return (json.dumps(q,sort_keys=True,separators=(',',':'))+'\n').encode()

def bwrap_args(code):
    exe=shutil.which('bwrap')
    if not exe:raise ValueError('cold filesystem isolation unavailable')
    args=[exe,'--die-with-parent','--unshare-all','--ro-bind','/usr','/usr','--proc','/proc','--dev','/dev','--tmpfs','/tmp','--chdir','/tmp','--clearenv','--setenv','LC_ALL','C','--setenv','PYTHONDONTWRITEBYTECODE','1']
    for path in ('/lib','/lib64','/bin'):
        if os.path.islink(path):args.extend(['--symlink',os.readlink(path),path])
        elif os.path.exists(path):args.extend(['--ro-bind',path,path])
    return args+['--','/usr/bin/python3','-IS','-c',code]

def load_checked(path,sha):
    b=path.read_bytes()
    if digest(b)!=sha:raise ValueError('broken cold checkpoint: '+path.name)
    return json.loads(b)

def p_value(diffs):
    w=sum(x>0 for x in diffs);l=sum(x<0 for x in diffs)
    return dict(wins=w,losses=l,ties=len(diffs)-w-l,one_sided=str(Fraction(sum(math.comb(w+l,i) for i in range(w,w+l+1)),2**(w+l))))

def main():
    meta=get(root/'ENROLLMENT.json');orig=get(root/'owner'/'ALL.json');pub=get(root/'public'/'ROWS.json');labels=get(root/'public'/'TRAIN-CAL.json')
    assert digest((root/'owner'/'ALL.json').read_bytes())==meta['owner_sha']
    start=meta['train']+meta['calibration'];count=meta['confirmation'];stop=start+count
    assert len(labels)==start and count%8==0
    totals=collections.defaultdict(lambda:[0,0])
    for r,y in zip(pub[:start],labels):
        slot=totals[r['crate']];slot[0]+=y;slot[1]+=1
    global_p=Fraction(sum(labels)+1,start+2)
    prior={k:(v[0]+8*global_p)/(v[1]+8) for k,v in totals.items()}
    calibration=sorted(prior.get(r['crate'],global_p) for r in pub[meta['train']:start])
    threshold=calibration[math.ceil(.75*len(calibration))-1]
    dp=[Fraction(0)]
    for _ in range(7):dp.append(sum(max(x,dp[-1]) for x in calibration)/len(calibration))
    state_root=root/'attempt-1';state_root.mkdir(mode=0o700);logs=[];predictions={}
    code=(root/'step.py').read_text()
    boxed=bwrap_args(code)
    preflight=subprocess.run(bwrap_args("from pathlib import Path; assert not Path('/home').exists() or not list(Path('/home').iterdir()); assert not Path('/tmp/owner').exists(); print('isolated')"),input=b'',capture_output=True)
    if preflight.returncode or preflight.stdout.strip()!=b'isolated':raise RuntimeError(preflight.stderr[:500])
    for arm in ('F','M','F_T','M_T','DP','DP_T','DP_REVERSE'):
        cache=state_root/arm;cache.mkdir()
        base_data={k:str(v) for k,v in prior.items()}
        state=dict(through=start-1,extra_used=False)
        last=cache/'genesis.json';expected=write(last,state);credit=None;rows=[]
        for i in range(start,stop):
            n=i-start;block,pos=divmod(n,8);scheduled=int.from_bytes(hashlib.sha256(salt+str(block).encode()).digest(),'big')%8
            restored=load_checked(last,expected);crate=pub[i]['crate']
            msg=dict(arm=arm,state=restored,index=i,pos=pos,scheduled=scheduled,crate=crate,threshold=str(threshold),base=base_data,dp=[str(v) for v in dp],previous_uniform_receipt=credit);msg['global']=str(global_p)
            input_bytes=canonical(msg);begin=time.monotonic_ns();bef=resource.getrusage(resource.RUSAGE_CHILDREN)
            proc=subprocess.Popen(boxed,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);ret,err=proc.communicate(input_bytes)
            after=resource.getrusage(resource.RUSAGE_CHILDREN);elapsed=time.monotonic_ns()-begin
            if proc.returncode or err:raise ValueError(('cold step',i,arm,err[:300]))
            reply=json.loads(ret);assert reply['index']==i
            fl=cache/(str(i)+'.json');out_digest=write(fl,reply['state'])
            row=dict(i=i,p=reply['probability'],h=reply['h'],eligible=reply['eligible'],threshold=reply['discretionary_threshold'],future_slots=reply['future_slots'],check=bool(reply['uniform'] or reply['extra']),uniform=reply['uniform'],extra=reply['extra'],model_pid=proc.pid,wall_ns=elapsed,launcher_child_cpu_ns=round(1e9*((after.ru_utime-bef.ru_utime)+(after.ru_stime-bef.ru_stime))),before=expected,after=out_digest,bytes_in=len(input_bytes),bytes_out=len(ret))
            credit=None
            if row['check']:
                y,run=target(orig[i]);assert run['sha256']==orig[i]['source_sha']
                logs.append(dict(arm=arm,index=i,uniform=row['uniform'],y=y,**run))
                if row['uniform']:credit=dict(index=i,crate=crate,y=y)
            rows.append(row);last=fl;expected=out_digest
        assert load_checked(last,expected)['through']==stop-1
        predictions[arm]=rows;write(cache/'DECISIONS.json',rows)
    # The post-policy census opens all outcomes in distinct real Git processes.
    ys=[]
    for i in range(start,stop):
        y,run=target(orig[i]);assert y==orig[i]['y'] and run['sha256']==orig[i]['source_sha'];ys.append(y);logs.append(dict(arm='independent_census',index=i,y=y,**run))
    stats={};blocks={}
    for arm,rows in predictions.items():
        detected=[];loss=[];xs=[];rchecks=0
        for t,(r,y) in enumerate(zip(rows,ys)):
            p=Fraction(r['p']);detected.append(int(r['check'] and y));loss.append((p-y)**2);rchecks+=r['check'];xs.append(p)
            if t%8==7:assert sum(j['check'] for j in rows[t-7:t+1])==2
        blocks[arm]=[sum(detected[t:t+8]) for t in range(0,count,8)]
        arm_git=[x for x in logs if x['arm']==arm];assert len(arm_git)==rchecks
        stats[arm]=dict(detected=sum(detected),checks=rchecks,positives=sum(ys),missed=sum(ys)-sum(detected),brier=float(sum(loss)/count),mean_probability=float(sum(xs)/count),git_cpu_ns=sum(x['cpu_ns'] for x in arm_git),git_wall_ns=sum(x['wall_ns'] for x in arm_git),cold_decisions=len(rows),cold_wall_ns=sum(x['wall_ns'] for x in rows),launcher_child_cpu_ns=sum(x['launcher_child_cpu_ns'] for x in rows),state_input_bytes=sum(x['bytes_in'] for x in rows))
    ref=predictions['DP'];timed=predictions['DP_T'];rev=predictions['DP_REVERSE']
    assert all(a['p']==b['p']==c['p'] for a,b,c in zip(ref,timed,rev))
    diff=[a-b for a,b in zip(blocks['DP_T'],blocks['DP'])];paired=p_value(diff)
    passed=stats['DP_T']['detected']>stats['DP']['detected'] and Fraction(paired['one_sided'])<=Fraction(1,20)
    divergence={}
    for arm,baseline in [('DP_T','DP'),('DP_REVERSE','DP'),('M_T','M'),('F_T','F'),('M','F'),('DP','F')]:
        left,right=predictions[arm],predictions[baseline]
        added=[i for i,(a,b) in enumerate(zip(left,right)) if a['extra'] and not b['extra']]
        dropped=[i for i,(a,b) in enumerate(zip(left,right)) if not a['extra'] and b['extra']]
        shifts=[];common=0
        for j in range(0,count,8):
            lpos=next(i for i in range(8) if left[j+i]['extra']);rpos=next(i for i in range(8) if right[j+i]['extra'])
            shifts.append(lpos-rpos)
            common+=sum(1 for i in range(8) if left[j+i]['eligible'] and right[j+i]['eligible'])
        divergence[arm+'-vs-'+baseline]=dict(added=len(added),added_positive=sum(ys[i] for i in added),removed=len(dropped),removed_positive=sum(ys[i] for i in dropped),mean_position_shift=sum(shifts)/len(shifts),earlier=sum(d<0 for d in shifts),later=sum(d>0 for d in shifts),same=sum(d==0 for d in shifts),common_eligible=common)
    write(state_root/'GIT-LEDGER.json',logs)
    res=dict(enrollment=meta,primary='DP_T vs DP',threshold=str(threshold),dp=[str(v) for v in dp],global_initial=str(global_p),stats=stats,paired=paired,block_detected=blocks,primary_passed=passed,divergence=divergence,
       distinct_cold_model_wrappers=len({x['model_pid'] for ll in predictions.values() for x in ll}),git_calls=len(logs),distinct_git_pids=len({x['pid'] for x in logs}),native_hepta_cell_adoption=False)
    write(state_root/'RESULT.json',res);print(json.dumps(res,sort_keys=True),flush=True)
if __name__=='__main__':main()
