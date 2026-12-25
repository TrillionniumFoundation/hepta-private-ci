"""Check exposed saved envelope obstructions, without any policy/value recursion."""
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import gzip,hashlib,json,tarfile,time,traceback
import numpy as np

SCIENCE=Path('/tmp/hepta-fresh-next-design-2a7-v1')
DIAG=Path('/tmp/hepta-prospective128-mechanism-2a7-v1')
OUT=Path('/tmp/hepta-literature-postcutoff-20261217/envelope_certificate_review')
READ={}
LAWS=('independent','learned')
TERMINAL={0,4,5}
def read(path):
    raw=path.read_bytes();READ[str(path)]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()};return raw
def frac(x):
    assert len(x)==2 and int(x[1],16)>0
    return F(int(x[0],16),int(x[1],16))
def word(x):return F.from_float(float(x))
def encode(x):
    if type(x) is F:return [hex(x.numerator),hex(x.denominator)]
    raise TypeError(type(x))
def npz(raw):
    with np.load(BytesIO(raw),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def main():
    begin=time.perf_counter();OUT.mkdir(exist_ok=False)
    result_bytes=read(SCIENCE/'run/RESULT.json');assert hashlib.sha256(result_bytes).hexdigest()=='409882e76318e02aaab035f1e2d327da94d0761c119468728c9af952bafc2006'
    result=json.loads(result_bytes);summary=json.loads(read(DIAG/'output/SUMMARY.json'))
    for path,pin in summary['source_sha256'].items():assert hashlib.sha256(read(DIAG/path)).hexdigest()==pin
    cases=json.loads(gzip.decompress(read(DIAG/'output/ENVELOPE_EMPTY_CASES.private.json.gz')))
    action_sets=npz(read(DIAG/'output/ENVELOPE_ACTION_SETS.private.npz'))
    assert len(action_sets)==128 and sum(len(x) for x in action_sets.values())==57981
    zero_indices={(world,int(i)) for world,mask in action_sets.items() for i in np.flatnonzero(mask==0)}
    assert len(cases)==12 and zero_indices=={(case['world'],case['state_index']) for case in cases}
    assert len({case['world'] for case in cases})==8
    pins={Path(item['path']).name.split('.')[0]:item for item in result['world_archives']}
    cache={};verified=[];checks=0;terminal_count=0;nonterminal=[]
    for case in cases:
        tag=case['world'];i=case['state_index']
        if tag not in cache:
            pin=pins[tag];archive=read(SCIENCE/'run'/pin['path'])
            assert len(archive)==pin['bytes'] and hashlib.sha256(archive).hexdigest()==pin['sha256']
            with tarfile.open(fileobj=BytesIO(archive),mode='r:gz') as tar:
                assert len(tar.getmembers())==6 and all(member.isfile() for member in tar.getmembers())
                data={member.name:tar.extractfile(member).read() for member in tar.getmembers()}
            manifest=json.loads(data['WORLD_CONTENT_MANIFEST.json'])
            for member in manifest['files']:
                raw=data[member['path']];assert len(raw)==member['bytes'] and hashlib.sha256(raw).hexdigest()==member['sha256']
            world=json.loads(gzip.decompress(data['INPUTS.private.json.gz']))
            table=[frac(v) for v in json.loads(gzip.decompress(data['EXACT_VALUE_TABLE.private.json.gz']))['table']]
            indices=npz(data['EXACT_VALUE_INDICES.private.npz'])
            values={key:[table[int(index)] for index in row] for key,row in indices.items() if key.startswith(('parent__','robust_f32__'))}
            envelope={law:[max(p,r) for p,r in zip(values['parent__'+law],values['robust_f32__'+law])] for law in LAWS}
            cache[tag]=(world,values,envelope)
        world,values,envelope=cache[tag];legal=[a for a,ok in enumerate(world['masks'][i]) if ok]
        assert case['state']==world['states'][i] and case['legal']==legal
        is_terminal=all(a in TERMINAL for a in legal);assert is_terminal==case['all_legal_actions_terminal']
        safe={};margins={}
        for law in LAWS:
            W=envelope[law];raw=world['raw_laws'][law]
            assert frac(case['envelope'][law])==W[i]
            assert frac(case['robust_minus_parent'][law])==values['robust_f32__'+law][i]-values['parent__'+law][i]
            margins[law]={}
            for a in legal:
                if a in TERMINAL:value=word(raw['terminal_rewards'][i][a])
                else:
                    edges=raw['edges'][i][a-1];mass=sum((word(p) for p,ch,fee in edges),F(0));assert mass>0
                    value=F(0)
                    for p,ch,fee in edges:
                        assert p>=0 and fee>=0 and i<ch<len(W) and world['states'][ch]['tick']==world['states'][i]['tick']+1
                        value+=word(p)/mass*(W[ch]-word(fee))
                margins[law][a]=value-W[i];checks+=1
                assert margins[law][a]==frac(case['action_margins_exact'][law][str(a)])
            safe[law]={a for a,margin in margins[law].items() if margin>=0}
            assert safe[law] and sorted(safe[law])==case['single_law_safe_actions'][law]
        assert not set.intersection(*safe.values())
        assert frac(case['robust_minus_parent']['independent'])*frac(case['robust_minus_parent']['learned'])<0
        proof={'world':tag,'state_index':i,'legal':legal,'all_legal_actions_terminal':is_terminal,'independently_computed_margins':margins}
        if is_terminal:
            cert=case['nonnegative_separating_certificate'];weights={law:frac(cert['weights'][law]) for law in LAWS}
            assert all(x>=0 for x in weights.values()) and any(x>0 for x in weights.values())
            weighted={a:sum((weights[law]*margins[law][a] for law in LAWS),F(0)) for a in legal}
            assert all(value<0 for value in weighted.values())
            for a,value in weighted.items():assert value==frac(cert['weighted_action_margins'][str(a)])
            assert cert['all_strictly_negative'] is True and cert['if_valid_excludes_all_randomized_terminal_policies'] is True
            proof.update(weights=weights,weighted_margins=weighted,strict_separation_gap=-max(weighted.values()),
                conclusion='No common randomized action distribution dominates both saved baselines at this state under both laws; therefore no all-state dominating common policy. No root-only impossibility is claimed.')
            terminal_count+=1
        else:
            assert 'nonnegative_separating_certificate' not in case
            proof['conclusion']='Failure of the fixed-envelope sufficient condition only. Better successor values may restore feasibility; no local/global/root-only infeasibility conclusion.'
            nonterminal.append({'world':tag,'state_index':i,'legal':legal,'single_law_safe_actions':case['single_law_safe_actions']})
        verified.append(proof)
    assert terminal_count==summary['envelope']['terminal_randomized_impossibility_certificates']==11
    assert len(nonterminal)==1 and nonterminal[0]['world']=='iid_17' and nonterminal[0]['state_index']==31
    review={'status':'PASS','scope':'Independent direct arithmetic for the 12 declared empty states and 11 terminal separation certificates. Global bitmap zero membership/count checked; the other 57,969 nonzero action sets are not numerically recomputed here.',
        'original_science_sha256':hashlib.sha256(result_bytes).hexdigest(),'diagnostic_summary_sha256':READ[str(DIAG/'output/SUMMARY.json')]['sha256'],
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'exposed_worlds':128,'global_saved_state_slots':57981,'archives_read':len(cache),'empty_states':len(cases),
        'direct_action_law_checks':checks,'terminal_strict_nonnegative_separator_certificates':terminal_count,
        'nonterminal_only_sufficient_condition_failure':nonterminal,'all_empty_states_have_strict_cross_law_baseline_preference':True,
        'root_only_impossibility_claim':False,'native_ndu_claim':False,'fresh_inference_or_alpha_claim':False,
        'new_actor_calls':0,'new_worlds':0,'new_entropy_calls':0,'new_training_steps':0,'new_solver_calls':0,
        'new_policy_selection':False,'new_policy_value_DP':0,'new_value_recursions':0,'wall_seconds':time.perf_counter()-begin}
    (OUT/'REVIEW.json').write_text(json.dumps(review,sort_keys=True,indent=2)+'\n')
    (OUT/'CERTIFICATES.private.json').write_text(json.dumps(verified,sort_keys=True,indent=2,default=encode)+'\n')
    (OUT/'READ_LEDGER.json').write_text(json.dumps(READ,sort_keys=True,indent=2)+'\n')
    print(json.dumps(review))
if __name__=='__main__':
    try:main()
    except BaseException:
        if OUT.exists():(OUT/'FAILURE.txt').write_text(traceback.format_exc())
        raise
