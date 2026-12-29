"""Freeze data and metadata; never execute a model, derivative or update."""
import argparse,copy,datetime,hashlib,json
from fractions import Fraction
from pathlib import Path
from full_update_contract import *

def sha(x):return hashlib.sha256(x).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')

def witness(name,x,w,rate,status,target=0,feature=Q,gate=False):
    blocks=parameter_blocks();values={}
    if x:values[blocks['input']['start']]=quantize(x)
    if w:
        for family in FAMILIES:
            s=blocks['head.'+family]
            for row in range(s['rows']):values[s['start']+row*s['cols']]=quantize(w)
    if gate:
        for layer in range(L):
            s=blocks[f'layer{layer}.gate'];b=blocks[f'layer{layer}.gate.bias']
            for row in range(D):
                values[s['start']+row*D]=-quantize(1.1)
                values[b['start']+row]=-quantize(2.501)
    return {'name':name,'expected_status':status,'rate_q40_decimal':str(rate),
      'parameters':'zero except exact sparse assignments','parameter_count':PARAMETERS,
      'sparse_parameters':[{'index':i,'value_q40_decimal':str(v)} for i,v in sorted(values.items())],
      'rows':[[0,[feature]+[0]*(INPUT-1)]],'targets':[[target]*HEADS],'state':[Q//2]*STATE_WORDS}

def main():
    p=argparse.ArgumentParser()
    for n in ('qualified-source','protocol','output','root-proof'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    raw=(a.qualified_source/'preregistration_0001/FULL_DESIGN.json').read_bytes()
    if sha(raw)!='f6aaf2f356e3810bbc9153661ff4245459414bc73a5427cd966ba9dbee2f4d8d':raise ValueError('full design identity')
    full=json.loads(raw);cases={c['name']:copy.deepcopy(c) for c in full['primary_cases']}
    alt=copy.deepcopy(cases['first_reset_4']);alt['name']='first_reset_alternate_initial';alt['state']=full['first_reset_replay_state'];cases[alt['name']]=alt
    for i in range(4):
        c=cases['every_reset_4'];name='all_reset_component_'+str(i)
        cases[name]={'name':name,'rows':[c['rows'][i]],'targets':[c['targets'][i]],'state':c['state']}
    retained=list(cases)
    alt=copy.deepcopy(cases['mixed_4']);alt['name']='boundary_nonhalf_4';alt['state']=full['first_reset_replay_state'];cases[alt['name']]=alt
    ordinary=['mixed_16_no_reset','mixed_16_reset'];active=active_blocks();frozen=frozen_blocks()
    indices=set(active_indices());fi={i for s in frozen.values() for i in range(s['start'],s['start']+s['words'])}
    assert len(indices)==36992 and len(fi)==220 and not indices&fi and indices|fi==set(range(PARAMETERS))
    write(a.output/'ACTIVE_LAYOUT.json',{'ambient_coordinates':PARAMETERS,'writable_coordinates':WRITABLE_PARAMETERS,
      'frozen_coordinates':FROZEN_PARAMETERS,'active_blocks':len(active),'frozen_blocks':len(frozen),
      'blocks':{n:{**s,'writable':n in active} for n,s in parameter_blocks().items()}})
    witnesses=[witness('before_hidden_adjoint_guard',6,7,0,3,target=-Q),
      witness('candidate_admission_guard',1,1,Q,4),witness('positive_zero_gradient_decline',0,0,Q,5,feature=0),
      witness('post_hidden_adjoint_guard',Fraction(7,50),5,Q//16,6,gate=True)]
    malformed=['version','zero_events','too_many_events','target','state','short_input','long_input','short_output',
      'negative_rate','too_large_rate','frozen_input_bias','too_large_parameter','minimum_i64_parameter','minimum_i64_rate']
    design={'schema':'hepta.full-admissible-update-design.v1','profile':FULL_UPDATE_PROFILE,
      'source_full_design_sha256':sha(raw),'source_commit':SOURCE_COMMIT,'compiler_commit':COMPILER_COMMIT,
      'source_full_artifact_sha256':'cdcff163cb014e460c956218e4928ad38b15ff0ed041ced7e4270c86c0e378de',
      'q40_parameters_sha256':'79a3569008bad0b14ad504cee8e19198f0e94ab67db7706b5cad57f6a6a6d934',
      'f32_parameters_sha256':'0e378afaf5305c8b14049c6c729489365cf10715730f042ec4120a07fe6564e0',
      'initial_state_semantics':'original [0,Q] state copied unchanged into candidate objective',
      'fresh_restart_state_semantics':'separate half state for future parameter version, never substituted into objective',
      'candidate_rates_q40_decimal':[str(r) for r in CANDIDATE_RATES],
      'selection_rate_order_q40_decimal':[str(r) for r in SELECT_RATE_ORDER],
      'minimum_native_decrease_units':MINIMUM_DECREASE_UNITS,'ordinary_episodes':ordinary,
      'valid_inputs':list(cases.values()),'zero_only_case_names':[n for n in cases if n not in ordinary],
      'retained_full_credit_parity_cases':retained,'new_boundary_case':'boundary_nonhalf_4',
      'followup_rule':'one per ordinary episode at largest native-accepted positive rate; same state/events/targets/rate',
      'interval_rule':'all accepted positive endpoints and follow-ups; original 80-digit directed-Decimal, eight binary64 constants, degree-64 phi/tail; before_lower-after_upper>0',
      'refusal_witnesses':witnesses,'malformed_controls':malformed,'malformed_base_case':'mixed_4',
      'abi_overlap_output_offsets_bytes':[0,8],'abi_expected_status_decimal':str(4<<32),
      'fixed_native_calls_without_followups':48,'native_calls_with_both_followups':50,
      'maximum_input_bytes':full_update_input_words(MAX_EVENTS)*8,'output_bytes':FULL_UPDATE_OUTPUT_WORDS*8,
      'peak_owned_bytes':FULL_UPDATE_PEAK_OWNED_BYTES,'scientific_model_evaluations_during_freeze':0}
    assert len(cases)==14 and len(retained)==13 and len(malformed)==14
    assert 2*len(CANDIDATE_RATES)+len(design['zero_only_case_names'])+len(witnesses)+len(malformed)+2==48
    write(a.output/'UPDATE_DESIGN.json',design)
    paths=[Path(__file__),Path(__file__).with_name('full_update_contract.py'),
      a.protocol/'FULL_UPDATE_PROTOCOL_V1.md',a.protocol/'WORD_WIDTH_AND_WITNESSES_V1.md',a.root_proof,
      a.output/'UPDATE_DESIGN.json',a.output/'ACTIVE_LAYOUT.json']
    files={str(f.resolve()):{'bytes':len(f.read_bytes()),'sha256':sha(f.read_bytes())} for f in paths}
    write(a.output/'FREEZE_RECEIPT.json',{'schema':'hepta.full-update-premeasurement-freeze.v1',
      'frozen_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':files,
      'prior_full_credit_result_reused':True,'full_update_model_evaluations':0,'full_update_native_calls':0,
      'execution_authority':'wait for root review and actual preregistration publication'})
    print(json.dumps({'frozen_files':len(files),'design_bytes':(a.output/'UPDATE_DESIGN.json').stat().st_size,
      'design_sha256':sha((a.output/'UPDATE_DESIGN.json').read_bytes()),'full_update_model_evaluations':0}))

if __name__=='__main__':main()
