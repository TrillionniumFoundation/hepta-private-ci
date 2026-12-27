"""Independent saved-word audit: no Actor, graph, model, fit or PMF evaluation."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,math,os,resource,signal,struct,time,zipfile

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def checked(row):
    b=Path(row['path']).read_bytes();assert pin(b)==row['identity'];return b
def choose(q,mask,indices=range(6)):
    best=None
    for a in indices:
        if mask[a] and (best is None or q[a]>q[best]):best=a
    assert best is not None
    return best
def words(q):return struct.pack('<6d',*q)

def run():
    start=time.monotonic();cpu=time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(12,13));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<19:os.setpriority(os.PRIO_PROCESS,0,19)
    signal.alarm(20)
    root=Path(__file__).resolve().parent;ap_raw=(root/'AUDIT_PROTOCOL.json').read_bytes();ap=json.loads(ap_raw)
    assert pin(Path(__file__).read_bytes())==ap['audit_source']
    p=json.loads(checked(ap['experiment_protocol']));pipeline=json.loads(checked(ap['pipeline']));summary=json.loads(checked(ap['summary']))
    protocol_id=ap['experiment_protocol']['identity']
    assert pipeline['status']=='completed' and pipeline['stage_attempts']==7
    assert pipeline['protocol']==protocol_id==summary['protocol']
    assert all(s['returncode']==0 and not s['outer_timeout'] for s in pipeline['stage_records'])
    labels=('offset_eta_0','offset_eta_1','offset_eta_original_train');etas=tuple(map(F,p['program_eta_menu']))
    assert len(etas)==3 and etas[:2]==(0,1)
    cohorts={k:{'structural':Counter(),'effects':{a:Counter() for a in labels},'worlds':0,'physical':0,'roots':Counter()} for k in ('train','selection')}
    scale_cache={};totals=Counter();archives=[]
    for block in p['worker_blocks']:
        entry=ap['archives'][block['id']];raw=checked(entry)
        with zipfile.ZipFile(entry['path']) as z:
            names=z.namelist();assert len(names)==len(set(names))==3
            assert set(names)=={'RESULT.json','PHYSICAL_WORDS.private.json.gz','WORLDS.private.json.gz'}
            assert all(info.file_size<=2<<20 for info in z.infolist())
            receipt=json.loads(z.read('RESULT.json'))
            assert receipt['completed'] is True and receipt['protocol']==protocol_id and receipt['block']==block
            for name,identity in receipt['members'].items():assert pin(z.read(name))==identity
            physical=json.loads(gzip.decompress(z.read('PHYSICAL_WORDS.private.json.gz')))
            reports=json.loads(gzip.decompress(z.read('WORLDS.private.json.gz')))
        assert [x['world'] for x in physical]==list(range(block['start'],block['stop']))
        assert [x['world'] for x in reports]==[x['world'] for x in physical]
        cohort=cohorts[block['cohort']];stage_count=0
        for ph,report in zip(physical,reports):
            rows=ph['records'];assert len(rows)==report['physical_states']
            assert [r['i'] for r in rows]==list(range(len(rows)))
            structural=Counter();effects={a:Counter() for a in labels};digests={a:hashlib.sha256() for a in labels}
            new_actions={a:[] for a in labels};old_actions=[]
            for row in rows:
                qb=bytes.fromhex(row['six_score_words']);pb=bytes.fromhex(row['belief_word']);cb=bytes.fromhex(row['charges_word']);mask=bytes.fromhex(row['mask'])
                assert len(qb)==48 and len(pb)==len(cb)==8 and len(mask)==6 and set(mask)<={0,1} and any(mask)
                assert type(row['tick']) is int and 0<=row['tick']<=6
                assert len(row['state_sha256'])==64 and len(bytes.fromhex(row['state_sha256']))==32
                q=list(struct.unpack('<6d',qb));probability=struct.unpack('<d',pb)[0];charge=struct.unpack('<d',cb)[0]
                assert all(math.isfinite(x) for x in q+[probability,charge]) and 0<=probability<=1 and 0<=charge<=2
                d=2*F(probability)-1
                assert struct.pack('<d',q[0])==struct.pack('<d',0.)
                assert struct.pack('<d',q[4])==struct.pack('<d',float(-d)) and struct.pack('<d',q[5])==struct.pack('<d',float(d))
                old=choose(q,mask);assert old==row['original_action'];old_actions.append(old)
                domain=bool(mask[0] and mask[4] and mask[5]);structural['physical_states']+=1
                structural['STOP_and_both_SUBMIT_legal']+=domain;structural['p_exactly_half']+=probability==.5
                structural['STOP_excluded_by_nonhalf_p']+=domain and probability!=.5
                structural['epsilon_1_over_64_cannot_reach_half']+=domain and abs(F(probability)-F(1,2))>F(1,64)
                assert not (domain and probability!=.5 and old==0)
                for label,eta in zip(labels,etas):
                    key=(cb,eta)
                    if key not in scale_cache:
                        c=F(charge);hm,hz,hp=(max(c+k-eta,F(0)) for k in (-1,0,1))
                        scale=1+F(5,2)*(hp-hm);rho=F(5,2)*(hm+hp-2*hz);shift=rho/scale
                        assert 1<=scale<=6 and 0<=shift<=F(5,7);scale_cache[key]=shift
                    shift=scale_cache[key];new=q[:];new[4],new[5]=float(-d-shift),float(d-shift)
                    assert all(math.isfinite(v) for v in new) and words(new)[:32]==qb[:32]
                    assert choose(new,[0,0,0,0,1,1])==choose(q,[0,0,0,0,1,1])
                    if not shift:
                        assert words(new)==qb;totals['zero_shift_six_word_identities']+=1
                    action=choose(new,mask);new_actions[label].append(action)
                    effects[label]['physical_full_action_changes']+=action!=old
                    effects[label]['physical_terminal_triple_changes']+=choose(new,mask,(0,4,5))!=choose(q,mask,(0,4,5))
                    effects[label]['physical_continuation_blocks_STOP']+=bool(mask[0] and new[4]<=0 and new[5]<=0 and any(mask[a] and new[a]>0 for a in (1,2,3)))
                    digests[label].update(words(new));totals['offset_and_pair_order_checks']+=1
                totals['original_decoder_and_masked_argmax_checks']+=1
            assert dict(structural)==report['original_structural_counts']
            root_domain=all(bytes.fromhex(rows[0]['mask'])[a] for a in (0,4,5))
            root_excluded=root_domain and struct.unpack('<d',bytes.fromhex(rows[0]['belief_word']))[0]!=.5
            assert root_excluded==report['original_root_STOP_excluded'];structural['roots_with_STOP_excluded']+=root_excluded
            for label in labels:
                assert digests[label].hexdigest()==report['offset_score_sha256'][label]
                observed=report['effects'][label]
                for k,value in effects[label].items():assert observed['counts'][k]==value
                assert observed['root_old']==old_actions[0] and observed['root_new']==new_actions[label][0]
                for witness in observed['witnesses_first20']:
                    i=witness['physical'];assert old_actions[i]==witness['old'] and new_actions[label][i]==witness['new']
                    totals['saved_witness_physical_action_matches']+=1
                cohort['effects'][label].update(effects[label]);cohort['roots'][label]+=old_actions[0]!=new_actions[label][0]
                totals['world_score_hash_matches']+=1
            cohort['structural'].update(structural);cohort['worlds']+=1;cohort['physical']+=len(rows);stage_count+=len(rows)
        assert stage_count==receipt['counts']['original_Actor_calls']<=block['Actor_call_cap']
        archives.append({'block':block['id'],'identity':pin(raw),'physical_rows_checked':stage_count})
    for name,cohort in cohorts.items():
        expected=summary['cohorts'][name];assert cohort['worlds']==(32 if name=='train' else 16)
        assert dict(cohort['structural'])==expected['original_structural_counts']
        for label in labels:
            for k,value in cohort['effects'][label].items():assert expected['effects'][label]['counts'][k]==value
            assert cohort['roots'][label]==expected['effects'][label]['root_changes']
    assert totals['original_decoder_and_masked_argmax_checks']==p['calls']['expected_original_Actor_calls']==24760
    assert totals['world_score_hash_matches']==144
    result={'schema':'hepta-terminal48-saved-words-independent-audit','status':'PASS','audit_protocol':pin(ap_raw),'experiment_protocol':protocol_id,
        'source':pin(Path(__file__).read_bytes()),'counts':dict(totals),'archives':archives,'cohorts':cohorts,'cached_charge_eta_terms':len(scale_cache),
        'Actor_calls':0,'graph_reconstructions':0,'fits':0,'PMF_or_CVaR_recomputations':0,
        'scope':'saved physical words and masks; no old-ROG word equivalence or graph-preimage proof',
        'not_verified_here':['mask legality against reconstructed states','all augmented node to physical mappings','PMF/occupancy/J calculations','neural forward provenance beyond retained receipts'],
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,'peak_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'limits':{'CPU':resource.getrlimit(resource.RLIMIT_CPU),'AS':resource.getrlimit(resource.RLIMIT_AS),'wall_seconds':20,'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0)}}
    out=root/'RESULT.json'
    with out.open('x') as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'status':'PASS','result':pin(out.read_bytes()),'counts':dict(totals),'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds']}),flush=True)
    signal.alarm(0)

if __name__=='__main__':run()
