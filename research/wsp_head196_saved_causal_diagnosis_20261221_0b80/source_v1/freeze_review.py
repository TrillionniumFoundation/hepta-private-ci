"""Static source/metadata freeze only. Never import or execute diagnosis modules."""
from pathlib import Path
import ast,hashlib,json,os,time
ROOT=Path(__file__).resolve().parent
NAMES=('bounded_arithmetic.py','pinned_io.py','state_diagnostics.py','causal_diagnostics.py','diagnose.py','prepare_manifest.py','freeze_review.py',
 'PROPOSAL_v2.zh.md','MATHEMATICAL_SCOPE_APPENDIX.zh.md','READOUT_AND_FIRSTHIT_CONTRACT.zh.md')
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(name,x):
 b=jb(x)
 with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 start=time.monotonic();cpu=time.process_time();sources={};static=[]
 for name in NAMES:
  b=(ROOT/name).read_bytes();sources[name]=pin(b)
  if name.endswith('.py'):
   tree=ast.parse(b,filename=name);compile(tree,name,'exec')
   if name not in ('prepare_manifest.py','freeze_review.py'):
    imports=[]
    for n in ast.walk(tree):
     if isinstance(n,ast.Import):imports.extend(a.name for a in n.names)
     if isinstance(n,ast.ImportFrom):imports.append(n.module)
    assert not any(s.split('.')[0] in ('numpy','torch','value_core','exact_graph','head_common','head_programs','subprocess','socket') for s in imports)
   static.append({'source':name,'AST_and_compile_only':True,'executed':False})
 mraw=(ROOT/'INPUT_MANIFEST_DRAFT.json').read_bytes()
 assert pin(mraw)=={'bytes':6079018,'sha256':'d667b0ad47002e53e1978903abae3a693f91af8f225f889f99396da136a8076d'}
 m=json.loads(mraw)
 bounds={'dyadic_SSE_terms':4294752,'dyadic_words_decoded':9126348,'argmax_comparisons':5368440,
  'terminal_Q_error_comparisons':2147376,'target_rounding_comparisons':402633,'teacher_legal_Q':805266,
  'firsthit_terms':3757908,'parent_regret_terms':268422,'fraction_parses':11000000,
  'bounded_fraction_adds':24000000,'bounded_fraction_multiplies':5000000}
 protocol={'schema':'hepta.head196.saved-diagnosis-protocol.v1','status':'FROZEN_SOURCE_PREPARATION_ONLY_AWAITING_ROOT_REVIEW',
  'source_files':sources,'input_manifest':{'path':'INPUT_MANIFEST_DRAFT.json',**pin(mraw)},'archive':m['archive'],
  'original_study_git':'ee71992b317f7af6de27b6fd554d91e5303804c3',
  'scope':{'worlds':305,'states':134211,'all_exposed':True,'arms':['direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000'],
   'new_Actor':0,'head_hidden_reconstruction':0,'fit_optimizer':0,'new_DP_PMF':0,'new_worlds':0,'adoption':0},
  'resources':{'CPU_soft_seconds':300,'CPU_hard_seconds':310,'wall_alarm_seconds':360,'H_supervisor_seconds':400,
   'processes':1,'CPU_quota_percent':100,'nice':15,'MemoryMax_bytes':536870912,'RLIMIT_AS_bytes':536870912,
   'file_bytes':8388608,'decoded_input_bytes':16777216,'output_bytes_write_before_cap':134217728,'failure_reserve_bytes':1048576,
   'maximum_output_files':4096,'integer_result_bits':65536,'rational_compare_crossproduct_bits':131072,
   'decimal_parse_intermediate_bits_upper_bound':66439,'dyadic_accumulator_bits':4352,'int_decimal_digit_limit':50000},
  'operation_bounds':bounds,'completed_exact_counts':{'parent_state_rows':134211,'candidate_state_rows':939477,
   'alias_state_records':134211,'hidden_words_checked':6442128,'firsthit_identities':8540,'parent_regret_identities':610,
   'candidate_regret_identities':2135,'regret_decomposition_identities':4270},
  'exactness':{'F64':'finite original words to signed integer units 2^-1074; no F64 residual squaring',
   'SSE':'maximum 4294752 terms, exact dyadic accumulator; reported means not original stored-Gram F',
   'non_dyadic':'bounded Fraction with preflight conservative unsupported refusal',
   'aggregate':'world-equal display means; exact identities per world',
   'argmax':'first legal under strict greater; signed-zero numeric ties preserved',
   'identity_failure':'save full exact mismatch and pinned operands before fail; no tolerance or retry'},
  'firsthit_reference':{'root_difference':'independently saved legacy/canonical DP arrays from original event',
   'mass':'saved complete PMF unhit recurrence, only changed set relative to E6','no_new_DP':True,'no_R3_firsthit_claim':True},
  'regret_reference':{'scope':'same learned legacy own-C graph only','teacher':'saved full Bellman witness plus complete local Q/V/optimal sets',
   'candidate_regret':'existing sealed C_REGRET','parent_regret':'saved occupancy times saved teacher gap; no graph propagation'},
  'alias_key':{'hidden':'all 384 bytes of H48','mask':'all six legal bits','extra_dynamic_inputs':[],
   'scope_proof':'READOUT_AND_FIRSTHIT_CONTRACT.zh.md','action_consistency':'all eight saved policies',
   'intersection':'full teacher optimal sets','witnesses_per_group_max':6,'saved_conflict_group_cap':512,
   'no_root_or_policy_class_feasibility_claim':True},
  'risk':'cite saved CVaR only; no additive attribution or new prices',
  'mean_price_certificate':'conditional J=E[V]-kappa E[calls]-edit_cost/reuse, nonnegative charges, reuse>0; not all NDU',
  'route':{'not_selected_or_dispatched':True,'priority':'owned Colab/Kaggle CPU with same pinned archive and stdlib source; otherwise explicit ROG fallback reason'},
  'one_run':'requires exact root review of this byte hash then explicit --execute-reviewed-once; unique output and sibling EXECUTE_ONCE lock',
  'failure_policy':'preserve original seven rejections and every new unsupported/resource/identity failure; no rerun',
  'terminal_contract':'completed analysis alone insufficient: durable H exit0, output fsync, terminal inclusive byte total and stdout post-fsync resource_pass required'}
 p=save('PROTOCOL_DRAFT.json',protocol)
 receipt={'status':'STATIC_PREPARATION_COMPLETE_NOT_EXECUTED','protocol':p,'sources':sources,'input_manifest':pin(mraw),
  'AST_compile_checks':static,'diagnosis_module_imports':0,'scientific_dispatch':0,
  'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
 r=save('STATIC_FREEZE_RECEIPT.json',receipt)
 fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 print(json.dumps({'protocol':p,'receipt':r,'source_files':len(sources),'diagnosis_module_imports':0,'scientific_dispatch':0}),flush=True)
if __name__=='__main__':main()
