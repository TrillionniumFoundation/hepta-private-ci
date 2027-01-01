"""Independent tail-mass audit of retained terminal48 PMFs; no Actor."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,os,resource,signal,time,traceback,zipfile

RUN=Path('/tmp/e044-terminal48-storage-r2')
OUT=Path('/workspace/scratch/e04463665915/continuation_20261226/root_theory/terminal48_pmf_audit_q1.json')
PROTOCOL='ceb0de697d56807a53f9aa1ad1dcb733eca4e9055a5f1c5f22683c84a17b0112'
LABELS=('e6','offset_eta_0','offset_eta_1','offset_eta_original_train')
ETAS=('0','1','86108824875323885/72057594037927936')

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def decode(row):
    pairs=[(F(r),F(m)) for r,m in row['payoff']]
    assert len(set(r for r,m in pairs))==len(pairs)
    assert all(m>0 for r,m in pairs) and sum((m for r,m in pairs),F(0))==1
    calls=F(row['calls']);assert calls>=1
    return dict(pairs),calls
def metrics(pmf,calls):
    mean=sum((r*m for r,m in pmf.items()),F(0));left=F(1,20);tail=F(0)
    for reward,mass in sorted(pmf.items()):
        take=min(mass,left);tail-=reward*take;left-=take
        if left==0:break
    assert left==0
    cvar=20*tail
    return {'mean':mean,'calls':calls,'cvar':cvar,'J':mean-cvar/4-calls/100}
def support(pmf,calls,eta):
    return sum((m*(r-5*max(-r-eta,0)) for r,m in pmf.items()),F(0))-calls/100-eta/4
def pool(rows):
    out={};calls=F(0);n=len(rows)
    for pmf,c in rows:
        calls+=c/n
        for r,m in pmf.items():out[r]=out.get(r,F(0))+m/n
    return out,calls

def main():
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<19:os.setpriority(os.PRIO_PROCESS,0,19)
    signal.alarm(25);cpu=time.process_time();wall=time.monotonic()
    result={'schema':'terminal48-independent-saved-pmf-audit-v1','passed':False,
            'new_Actor_calls':0,'new_graphs':0,'new_fits':0,'new_worlds':0,'input_identities':{}}
    try:
        raw=(RUN/'summary/RESULT.json').read_bytes();summary=json.loads(raw)
        result['input_identities']['summary/RESULT.json']=pin(raw)
        assert summary['completed'] and summary['protocol']['sha256']==PROTOCOL
        groups={'train':[],'selection':[]};checks=0
        for name in ('train_0','train_1','train_2','train_3','selection_0','selection_1'):
            path=RUN/name/'OUTPUTS.private.zip';raw=path.read_bytes();identity=pin(raw)
            result['input_identities'][name+'/OUTPUTS.private.zip']=identity
            control=json.loads((RUN/name/'COORDINATOR_RECEIPT.json').read_text())
            assert control['returncode']==0 and control['outputs']['OUTPUTS.private.zip']==identity
            with zipfile.ZipFile(path) as z:
                receipt=json.loads(z.read('RESULT.json'))
                assert receipt['completed'] and receipt['protocol']['sha256']==PROTOCOL
                for member,expected in receipt['members'].items():assert pin(z.read(member))==expected
                worlds=json.loads(gzip.decompress(z.read('WORLDS.private.json.gz')))
            assert len(worlds)==8
            groups[name.split('_')[0]].extend(worlds)
            for row in worlds:
                laws={label:decode(row['PMFs'][label]) for label in LABELS}
                for label in LABELS:
                    assert laws[label][1]>=laws['e6'][1]
                    for text in ETAS:
                        eta=F(text);a=support(*laws['e6'],eta);b=support(*laws[label],eta)
                        c=row['certificates'][label][text]
                        assert a==F(c['before_support']) and b==F(c['after_support']) and b-a==F(c['support_gain'])
                        checks+=1
        cohorts={}
        for group,rows in groups.items():
            assert len(rows)==(32 if group=='train' else 16)
            laws={label:pool([decode(row['PMFs'][label]) for row in rows]) for label in LABELS}
            values={label:metrics(*laws[label]) for label in LABELS};cohorts[group]={}
            for label in LABELS:
                expected=summary['cohorts'][group]['pooled_metrics'][label]
                assert all(v==F(expected[k]) for k,v in values[label].items())
                assert support(*laws[label],F(expected['optimal_eta']))==values[label]['J']
                for text in ETAS:
                    eta=F(text);a=support(*laws['e6'],eta);b=support(*laws[label],eta)
                    gap0=values['e6']['J']-a;gap1=values[label]['J']-b;gain=values[label]['J']-values['e6']['J']
                    expected=summary['cohorts'][group]['eta_gate_matrix'][label][text]
                    actual={'support_gain':b-a,'baseline_eta_gap':gap0,'candidate_eta_gap':gap1,
                            'J_gain_lower_bound':b-a-gap0,'actual_J_gain':gain}
                    assert gap0>=0 and gap1>=0 and gain==b-a-gap0+gap1
                    assert all(v==F(expected[k]) for k,v in actual.items());checks+=1
                cohorts[group][label]={k:str(v) for k,v in values[label].items()}
            cohorts[group]['all_three_calls_nondecreasing_per_world']=True
        for name,identity in result['input_identities'].items():assert pin((RUN/name).read_bytes())==identity
        result.update(passed=True,support_and_gap_checks=checks,world_PMFs_checked=192,pooled_PMFs_checked=8,
                      independent_tail_mass_CVaR=True,cohorts=cohorts,input_bytes_unchanged=True,
                      scope='retained PMFs and reported supports; no augmented-edge or occupancy reconstruction')
    except BaseException as exc:
        result['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
                  max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,source=pin(Path(__file__).read_bytes()))
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    with OUT.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({'passed':result['passed'],'result':pin(raw),'output':str(OUT)}))
    return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
