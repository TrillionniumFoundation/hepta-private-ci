"""Build and hash a self-contained source. AST only; never execute solver/envelope."""
from pathlib import Path
import ast,base64,gzip,hashlib,json,zipfile

ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return (json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def put(name,b):
 p=ROOT/name
 with p.open('xb') as f:f.write(b)
 return {'path':name,'bytes':len(b),'sha256':sha(b)}
def main():
 witness=(ROOT/'WITNESS.private.json.gz').read_bytes();extraction=json.loads((ROOT/'EXTRACTION_RECEIPT.json').read_bytes())
 w=json.loads(gzip.decompress(witness));worker=(ROOT/'solve_once.py').read_bytes();template=(ROOT/'colab_supervisor_template.py').read_bytes()
 assert sha(witness)==extraction['witness']['sha256'] and len(witness)==extraction['witness']['bytes']
 ast.parse(worker);ast.parse(template)
 protocol={'schema':'hepta.closed2241-exact-nullspace-solve-once.v1',
  'witness':extraction['witness']|{'uncompressed_bytes':extraction['uncompressed_bytes'],'uncompressed_sha256':extraction['uncompressed_sha256']},
  'source_pins':w['source_pins'],'worker_sha256':sha(worker),'worker_bytes':len(worker),
  'extractor_sha256':extraction['extractor_sha256'],'template_sha256':sha(template),
  'matrix_shape':[49,50],'integerization_power':69,'original_comparison_indices':[r['original_comparison_row'] for r in w['rows']],
  'pivot_rule':'Scan columns 0..49. In each column choose the smallest currently unused nonzero equation row. Necessary row swaps only.',
  'free_rule':'All nonpivot variables fixed to the original exact positive lambda at the same support position. No clipping or second choice.',
  'negative_candidate_rule':'Fail and preserve candidate/partial trace. No support reselection, free-value change, or retry.',
  'positive_ideal_rhs_only':True,'zero_rhs_strict_branch_allowed':False,'original_R4_outer_check':True,
  'stored_fraction_bits':16384,'temporary_bound_bits':32769,
  'limits':{'worker_CPU_hard_seconds':45,'supervisor_wall_seconds':60,'worker_AS_bytes':268435456,'worker_cores':1,
   'worker_FSIZE_bytes':1048576,'aggregate_scientific_stdout_bytes':700000,'complete_envelope_stdout_bytes':1048576},
  'counts':{'maximum_exact_linear_systems':1,'maximum_forward_eliminations':1,'maximum_back_substitutions':1,
   'new_models':0,'new_Actor':0,'new_DP':0,'new_LP':0,'new_backward':0,'new_model_weights':0},
  'runtime_profile_contract':{'capture_before_first_elimination':True,'implementation':'CPython','minimum_version':[3,11],
   'isolated':True,'no_site':True,'exact_integer_Fraction_arithmetic_only':True,
   'actual_executable_and_fraction_source_SHA_recorded':True,'original_Actor_platform_equivalence_claim':False},
  'intended_route':'One standard HeptaRuntime Colab CPU task if current readiness and exact hard envelope qualify; otherwise no cloud execution and ask root to review local envelope.',
  'current_route_readiness_not_yet_observed':True,'preparation_only_no_solver_execution':True,
  'ideal_scope':'Fixed original labels/H49 and saved binary64 terminal scores treated as exact constants; only ideal real linear WAIT head infeasibility.',
  'F32_scope':'Original necessary outer at full196 L2-to-R <= 4 with fixed B49/body/labels and qualified original Actor arithmetic. No unbounded-F32 claim.',
  'scientific_retry_allowed':False}
 praw=canonical(protocol);ppin=put('PROTOCOL_FROZEN.json',praw)
 constants=[]
 for name,b in [('WITNESS',witness),('WORKER',worker),('PROTOCOL',praw)]:
  constants.append(f'{name}_SHA={sha(b)!r}\n{name}_B64={base64.b64encode(b).decode()!r}\n')
 source=''.join(constants).encode()+template
 ast.parse(source);assert len(source)<=262144,'standard Colab source cap'
 spin=put('COLAB_SOURCE.private.py',source);gpin=put('COLAB_SOURCE.private.py.gz',gzip.compress(source,compresslevel=9,mtime=0))
 names=['prepare_witness.py','solve_once.py','colab_supervisor_template.py','build_frozen_source.py','WITNESS.private.json.gz','EXTRACTION_RECEIPT.json','PROTOCOL_FROZEN.json']
 pack=ROOT/'SOURCE_AND_WITNESS_FOR_REVIEW.private.zip'
 with zipfile.ZipFile(pack,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name in names:
   info=zipfile.ZipInfo(name,(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
   z.writestr(info,(ROOT/name).read_bytes())
 b=pack.read_bytes()
 receipt={'schema':'hepta.closed2241-exact-nullspace-source-preparation.v1','protocol':ppin,'source':spin,'compressed_source':gpin,
  'review_zip':{'path':pack.name,'bytes':len(b),'sha256':sha(b)},'source_cap':262144,'source_within_standard_cap':len(source)<=262144,
  'source_and_witness_compressed_within_cap':len(b)<=262144,'AST_only_solver_not_imported':True,
  'new_exact_linear_solves':0,'new_Actor':0,'new_DP':0,'new_weights':0,
  'actual_Colab_runtime_profile_not_yet_known':True,'entry_body_captures_runtime_profile_before_scientific_count_increment':True}
 put('PREPARATION_RECEIPT.json',canonical(receipt));print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
