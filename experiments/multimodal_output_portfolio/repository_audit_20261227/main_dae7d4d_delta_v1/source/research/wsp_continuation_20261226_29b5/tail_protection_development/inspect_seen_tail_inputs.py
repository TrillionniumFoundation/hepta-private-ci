"""Read original nine-arm evidence to plan a terminal-only development study.

No Actor, oracle, PMF evaluator, RNG, candidate edit or new statistical claim.
This phase does not impute a missing proposal or construct guarded PMFs.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse, gzip, hashlib, json, math, os, stat, struct, time
import tail_preserving_math as core

PROPOSALS=('b17','ball_direct','ball_adam','full_mlp_adam')
LAWS=('learned','independent')
COHORTS=('iid','ood')
SCALE=1 << 60


def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def checked(path,identity,counts):
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    try:
        s=os.fstat(fd)
        assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=16<<20
        with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read((16<<20)+1)
        e=os.fstat(fd)
        assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==(e.st_dev,e.st_ino,e.st_size,e.st_mtime_ns)
    finally:os.close(fd)
    assert pin(raw)==identity
    counts['file_reads']+=1;counts['bytes_hashed']+=len(raw)
    return raw


def main():
    p=argparse.ArgumentParser();p.add_argument('--protocol',required=True);args=p.parse_args()
    wall=time.monotonic();cpu=time.process_time();counts=Counter()
    pp=Path(args.protocol);pr=pp.read_bytes();protocol=json.loads(pr);here=pp.parent
    assert protocol['schema']=='hepta.tail-guard.seen-nine-input-inventory.v1'
    assert protocol['data_role']=='already_exposed_development_only'
    assert protocol['no_new_worlds_or_models'] is True
    for name,identity in protocol['sources'].items():checked(here/name,identity,counts)
    output=Path(protocol['output']);output.mkdir(exist_ok=False,parents=True)
    started=time.time_ns();assert started>protocol['frozen_unix_ns']
    (output/'STARTED.private.json').write_bytes(wire({'started_unix_ns':started,'protocol':pin(pr)}))
    source=Path(protocol['old_root'])
    manifest=checked(source/'OUTPUT_MANIFEST.private.json',protocol['old_manifest'],counts)
    entries=json.loads(manifest)['files']
    assert len(entries)==4114
    cap=tuple(map(F,protocol['fee_cap_menu']))
    assert len(cap)==14 and list(cap)==sorted(set(cap)) and cap[0]==0 and cap[-1]==F(1,2)
    moments=defaultdict(lambda:[0,0,0,0])
    availability=Counter();private=[];baseline_calls=Counter()
    def rows(relative):
        raw=checked(source/relative,entries[relative],counts)
        decoded=gzip.decompress(raw);assert len(decoded)<=16<<20
        return [json.loads(line) for line in decoded.splitlines()]
    for index in range(512):
        for cohort in COHORTS:
            suffix=cohort+'/'+f'{index:04d}'+'.jsonl.gz'
            worldrows=rows('worlds/'+suffix);assert len(worldrows)==1
            world=worldrows[0];assert world['split']==cohort and world['index']==index
            public=pin(wire(world['public']))
            state_rows=rows('states/'+suffix)
            states={}
            for r in state_rows:
                assert pin(wire(r['state']))==r['identity']
                assert r['identity']['sha256'] not in states
                states[r['identity']['sha256']]=r['state']
            actions={}
            for r in rows('actions/'+suffix):
                assert r['public']==public and r['state']['sha256'] in states
                key=r['label'],r['state']['sha256'];assert key not in actions
                state=states[key[1]];assert r['state']==pin(wire(state))
                assert r['tick']==state['tick'] and r['action'] in r['legal']
                actions[key]=r
            parent_rows=[(k[1],r) for k,r in actions.items() if k[0]=='e6']
            assert parent_rows
            terminal=[]
            for key,row in parent_rows:
                assert row['action']==row['original_Actor_action']
                counts['saved_parent_state_actions']+=1
                if row['action'] not in (4,5):continue
                counts['saved_parent_submit_states']+=1
                state=states[key]
                upper=core.conservative_history_fee_upper(state['charges'],state['tick'])
                terminal.append((key,row['action'],upper))
            for key,parent_action,upper in terminal:
                for label in PROPOSALS:
                    saved=actions.get((label,key))
                    availability[(cohort,label,'all_parent_submit')]+=1
                    if saved is None:
                        availability[(cohort,label,'proposal_missing')]+=1
                        side=None
                    else:
                        q=struct.unpack('<6d',bytes.fromhex(saved['prediction_f64le_hex']['q6']))
                        assert all(math.isfinite(v) for v in q)
                        side=5 if q[5]>q[4] else 4 if q[4]>q[5] else parent_action
                        availability[(cohort,label,'proposal_saved')]+=1
                    for c in cap:
                        if upper<=c:
                            availability[(cohort,label,str(c),'eligible_state_queries')]+=1
                            if side is None:availability[(cohort,label,str(c),'missing_eligible_proposal')]+=1
                            else:
                                availability[(cohort,label,str(c),'saved_eligible_proposal')]+=1
                                availability[(cohort,label,str(c),'saved_side_changes')]+=int(side!=parent_action)
            observation={'cohort':cohort,'index':index,'tail_coordinates':[]}
            for law in LAWS:
                base=world['laws'][law]['e6'];atoms={}
                for payoff,mass in base['payoff']:
                    loss,mass=-F(payoff),F(mass);assert -1<=loss<=3 and mass>=0
                    atoms[loss]=atoms.get(loss,F())+mass
                assert sum(atoms.values(),F())==1
                assert -sum((x*m for x,m in atoms.items()),F())==F(base['mean'])
                baseline_calls[(cohort,law)]+=1
                for c in cap:
                    value=core.tail_mass(atoms,1+c)
                    exact=value*SCALE;lo=exact.numerator//exact.denominator
                    hi=lo+int(exact.denominator!=1)
                    assert F(lo,SCALE)<=value<=F(hi,SCALE)
                    item=moments[(cohort,law,str(c))]
                    item[0]+=1;item[1]+=lo;item[2]+=hi;item[3]+=lo*lo
                    observation['tail_coordinates'].append({'law':law,'cap':str(c),'lower_scaled':lo,'upper_scaled':hi})
            private.append(observation);counts['old_worlds_read']+=1
            if time.process_time()-cpu>120:raise RuntimeError('fixed development CPU cap exceeded')
    curves=[]
    for c in cap:
        for law in LAWS:
            for cohort in COHORTS+('pooled',):
                parts=[moments[(cc,law,str(c))] for cc in (COHORTS if cohort=='pooled' else (cohort,))]
                n,lo,hi,sq=map(sum,zip(*parts));assert n==(1024 if cohort=='pooled' else 512)
                lower,upper=F(lo,n*SCALE),F(hi,n*SCALE)
                sample_variance=F(sq,n*SCALE*SCALE)-F(lo,n*SCALE)**2
                assert sample_variance>=0
                curves.append({'cohort':cohort,'law':law,'fee_cap':str(c),'eta':str(1+c),
                    'worlds':n,'empirical_tail_mass_lower':str(lower),'empirical_tail_mass_upper':str(upper),
                    'empirical_tail_mass_display':float((lower+upper)/2),
                    'empirical_margin_over_tau_display':float((lower+upper)/2-F(1,20)),
                    'quantized_empirical_sd_display':math.sqrt(float(sample_variance)),
                    'population_tail_condition_verified':False})
    (output/'TAIL_OBSERVATIONS.private.json.gz').write_bytes(gzip.compress(wire({'scale':SCALE,'worlds':private}),mtime=0))
    avail=[{'key':list(key),'count':count} for key,count in sorted(availability.items())]
    result={'schema':'hepta.tail-guard.seen-nine-input-inventory-result.v1','completed':True,
      'data_role':'already_exposed_development_only','old_worlds':1024,'new_worlds':0,
      'new_Actor_predict_calls':0,'new_analytic_posterior_calls':0,'new_PMFs':0,
      'new_optimization_or_weight_changes':0,'entropy_acquisitions':0,
      'full_guarded_model_comparison_completed':False,
      'missing_proposals_not_imputed':True,'population_qualification':False,
      'fee_cap_menu':protocol['fee_cap_menu'],'fee_gate':'Fraction(current_F64_charges)+tick*2^-52 <= c',
      'fee_history_and_FENV_assumptions_not_reproved_by_this_inventory':True,
      'terminal_side_rule':'larger child q[4]/q[5]; exact tie retains parent',
      'tails':curves,'proposal_availability':avail,'counts':dict(counts),
      'all_consumed_input_bytes_match_original_output_manifest':True,
      'protocol':pin(pr),'old_manifest':protocol['old_manifest'],'sources':protocol['sources'],
      'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,
      'process_CPU_seconds_observed':time.process_time(),
      'CPU_seconds_scope':'main body; observed process counter separately includes imports, not exit'}
    assert pin((source/'OUTPUT_MANIFEST.private.json').read_bytes())==protocol['old_manifest']
    (output/'RESULT.public.json').write_bytes(wire(result))
    print(json.dumps({'completed':True,'old_worlds':1024,'new_worlds':0,'counts':dict(counts),
        'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],
        'result':pin((output/'RESULT.public.json').read_bytes())},sort_keys=True),flush=True)

if __name__=='__main__':main()
