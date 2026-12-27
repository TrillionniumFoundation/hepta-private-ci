"""Build a distinct frozen source-only isolated-readout qualification profile."""
from pathlib import Path
import ast, hashlib, json, shutil

P=Path(__file__).resolve().parent
OLD=P.parent/'runtime_hia_learned_ndu_profile_v1'
REMOTE='/home/qian-qi/work/ndu-isolated-readout-native-29c21622-20261226-v1'
PREFIX='experiments/multimodal_output_portfolio/learned8_isolated_readout_fd_20261226/qualification_v1'
def jb(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def save(p,x):p.write_bytes(jb(x))
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,s):p.write_text(s)

old=json.loads((OLD/'source/PROTOCOL.json').read_text())
resources=old['resources']
counts={
 'restore_compact_input':1,'fixed_readout_words':1,'extend_original_owner':1,
 'readout_owner':9,'learned_core_owner':9,
 'tree_forward':9,'input_forward':9,'walsh_initial_forward':9,'walsh_project':9,'walsh_work':9,
 'composed_forward':189,'learned_readout_forward':189,'readout_forward':189,'learned_readout_work':189,
 'actor':189,'kernel_forward':90,'q_rollout':180,'q_step':2880,
 'fixed_continuous_extension':1,'native_objective_independent':9,
 'c0_forward':90,'native_objective_cotangents':1,'c0_reverse':10,
 'attach_continuous_leaf_bars':1,'tree_pullback':1,
 'head_pullback':21,'learned_readout_pullback':21,'readout_pullback':21,
 'kernel_pullback':10,'q_pullback':20,'walsh_initial_pullback':1,'walsh_project_pullback':1,'input_pullback':1,
 'flatten_twenty_two_block_gradient':1,'isolated_readout_directions':1,
 'new_saved_word_native_reference':1,'single_root_chain':1,'declared_root_cost_check':1,
 'shifted_readout_owner':8,'frozen_graph_words':8,'continuous_leaf_extension':8,
 'isolated_full_NDU_central_difference':4}
measured={'c0_scalar_forwards_returned':180,'c0_scalar_reverses_returned':20,
 'qvi_step_examples_returned':5760,'complete_head_examples_returned':378,'complete_tree_examples_returned':18}
commands={'HELLO':1,'LINEARIZE':180,'VJP':20,'QUIT':1}
work={'learned_dot_multiplications':3136*378,'learned_dot_additions':3128*378,
 'learned_scale_divisions':8*378,'mixture_multiplications':2*8*378,
 'mixture_additions':8*378,'mixture_scalar_complements':8*189,
 'mixture_unit_endpoint_copies':0,'exact_F64_mass_decodes':392*378,
 'exact_absolute_mass_accumulations':392*378}
native_callbacks=2+2*(202+180+20)+1
c0_callbacks=2*(90+10)
snapshots=6+native_callbacks+2+c0_callbacks+17+8+1
calls=sum(counts.values());captures=2*calls-counts['q_step']+snapshots
events=counts['q_step']+2;frames=captures+events
recording={'actual_named_calls':calls,'captures':captures,'events':events,'frames':frames,'study_snapshots':snapshots}
primitives={'tree_forward':9,'dynamic_trees':9,'static_trees':0,'complete_nodes':189,
 'complete_node_row_examples':378,'q_rollout':180,'q_step_batched':2880,'q_step_row_examples':5760,
 'native_objective_independent':9,'c0_forward_batches':90,'c0_forward_scalar_LINEARIZE':180,
 'native_objective_cotangents':1,'c0_reverse_batches':10,'c0_reverse_scalar_VJP':20,
 'tree_pullback':1,'q_pullback_complete_edges':20,'q_reverse_batched_ticks':320,
 'isolated_blocks':2,'central_differences':4,'new_saved_word_native_reference_comparisons':280,
 'old_baseline_tree_recomputations':0,'new_native_compiles':0,'hard_codec_or_score_calls':0,
 'bank_or_private_target_reads':0,'foundation_encoder_calls':0,'optimizer_or_training_updates':0}
plan='"""Frozen numerical qualification; counts are plans until actual returns."""\n'
for k,v in [('SCHEMA','ndu.isolated-readout-native.minimum-plan.v1'),('H',2**-4),('ATOL',2e-13),('RTOL',1e-4),('EXTRA_INITIAL_FEE',(1/2000,2/2000)),('PRIMITIVES',primitives),('READOUT_WORK',work),('NATIVE_COMMANDS',commands)]:plan+=k+' = '+repr(v)+'\n'
write(P/'source/research/learned_tree_plan.py',plan)
contract='"""Distinct two-block full-NDU qualification, not the old joint matrix."""\nfrom learned_tree_plan import PRIMITIVES, READOUT_WORK, NATIVE_COMMANDS\n'
for k,v in [('PROFILE','ndu.isolated-readout-native.qualification.v1'),('SCHEMA','ndu.isolated-readout-native.result.v1'),('COUNTS',counts),('MEASURED',measured),('NATIVE_CALLBACKS',native_callbacks),('C0_CALLBACKS',c0_callbacks),('INPUT_CALLBACKS',6),('CHECK_SNAPSHOTS',17),('STUDY_SNAPSHOTS',snapshots),('CALLS',calls),('CAPTURES',captures),('EVENTS',events),('FRAMES',frames),('RESOURCES',resources),('PURE_PROFILE','pure_research_group_commit_v4')]:contract+=k+' = '+repr(v)+'\n'
contract+='\ndef recording_counts():\n    return '+repr(recording)+'\n'
write(P/'source/research/learned_contract.py',contract)
header='''"""Fresh full native NDU for two separately resolved readout directions."""
import numpy as np
import qvi_batch as q
import ndu_weighted_driver as driver
import hcsn_weighted_adapter as old_adapter
import natural400_walsh_readout_core as core
import natural400_walsh_readout_adjoint as adjoint
import natural400_objective_walsh_readout_native as objective
import walsh_readout_parameters as parameters
import isolated_readout_math as isolated
from natural400_common import owned
from native_walsh_readout_entry import NativeWalshReadoutScope
from learned_meter import Patch, bind
from learned_contract import COUNTS, CALLS, MEASURED, READOUT_WORK, NATIVE_COMMANDS, NATIVE_CALLBACKS, C0_CALLBACKS, SCHEMA
from learned_tree_plan import EXTRA_INITIAL_FEE
from learned_tree_checks import fixed_readout_words
from walsh_tree_inputs import load
from walsh_readout_math import make_extension, extension, attach_leaf_bars, references, once_chain_check, fee_check

'''
old_study=(OLD/'source/research/learned_study.py').read_text()
summary=old_study[old_study.index('def check('):old_study.index('def run(')]
summary=summary.replace('[False] * 6 + [True]','[False] * 9').replace('[21] * 6 + [1]','[21] * 9')
write(P/'source/research/learned_study.py',header+summary+(P/'metadata/study_body.py').read_text())
fragment=P/'source/research/isolated_count_summary.fragment'
if fragment.exists():fragment.unlink()
for name in ['source/research/run_learned_tree.py','executor/execute_learned_tree.py']:
    original=(OLD/name).read_text();write(P/name,original.replace('ndu.learned8-native-real-tree','ndu.isolated-readout-native'))

# Preserve the complete original reader, actual-count, source/environment,
# group ACK, full original-return and archive checks. Change only this
# separate profile's fixed scientific matrix and finite-difference gates.
s=(OLD/'executor/learned_success.py').read_text().replace('ndu.learned8-native-real-tree.complete.v1','ndu.isolated-readout-native.complete.v1')
s=s.replace('m["native_callback_count"]!=487 or m["c0_callback_count"]!=120','m["native_callback_count"]!=807 or m["c0_callback_count"]!=200')
s=s.replace('(\"zero_endpoint\",\"exact_reference\",\"single_chain\",\"root_cost\",\"static_root\",\"static_cost\")','(\"exact_reference\",\"single_chain\",\"root_cost\")')
a=s.index('    fds=k["full_NDU_fd"]');b=s.index('    wanted=protocol["recording_counts"]',a)
new='''    fds=k["full_NDU_fd"]
    fixed=[(block,h) for block in ("readout_mix","readout_potentials") for h in (2.**-4,2.**-5)]
    if len(fds)!=4:raise ValueError("Exactly four single-block differences")
    if len(k["frozen_graph_checks"])!=8 or any(x["passed"] is not True for x in k["frozen_graph_checks"]):
        raise ValueError("Every perturbation must preserve all non-readout physical words")
    if (s["fresh_physical_trees"]!=9 or s["fresh_native_objectives"]!=9
        or s["cached_native_handles_used"] is not False or s["fixed_other_blocks"]!=20):
        raise ValueError("Fresh physical/native base and eight perturbations")
    for row,(block,h) in zip(fds,fixed):
        derivative=(row["plus"]-row["minus"])/(2*h)
        bound=2e-13+1e-4*max(abs(derivative),abs(row["analytic"]))
        error=abs(derivative-row["analytic"])
        resolved=abs(row["analytic"])>=100*bound and abs(derivative)>=100*bound
        if (row["block"]!=block or row["h"]!=h or row["passed"] is not True
            or row["central"]!=derivative or row["bound"]!=bound or row["absolute_error"]!=error
            or error>bound or row["signal_resolved"] is not True or not resolved
            or row["minimum_signal_ratio"]!=100
            or not all(math.isfinite(v) for v in (derivative,bound,error,row["analytic"]))):
            raise ValueError("Resolved isolated finite-difference scalar gate")
'''
s=s[:a]+new+s[b:]
s=s.replace('"FDs":2','"FDs":4').replace('RetainedN2 continuous leaf extension, full native recursive NDU; no hard gain or tariff calibration.','Two isolated readout directions on retainedN2 continuous leaf extension, fresh full native recursive NDU; no hard gain or tariff calibration.')
write(P/'executor/learned_success.py',s)
protocol={k:v for k,v in old.items() if k not in ['historical_plan_flags','joint_FD_steps']}
protocol.update(schema='ndu.isolated-readout-native.protocol.v1',FD_atol=2e-13,FD_rtol=1e-4,
 minimum_signal_ratio=100,isolated_blocks=['readout_mix','readout_potentials'],
 isolated_FD_steps=[2**-4,2**-5],expected_calls=counts,measured_after_complete_append=measured,
 native_commands=commands,native_callbacks=native_callbacks,c0_callbacks=c0_callbacks,
 dynamic_trees=9,static_trees=0,readout_work=work,recording_counts=recording,primitives=primitives,
 fixed_other_parameter_blocks=20,fresh_native_handles_for_every_objective=True,
 frozen_anchor_and_head_critic=True,optimizer_or_training_updates=0,
 direction_selection='One current-base normalized gradient per readout block; numerical-resolution qualification only, not a hard quality comparison.',
 prior_failures_or_actuals_relabelled=False)
save(P/'source/PROTOCOL.json',protocol);save(P/'source/COUNT_CONTRACT.json',{'expected_calls':counts,'recording_counts':recording,'primitives':primitives,'planned_is_not_actual':True})

def freeze(directory,manifest,schema):
    files={str(p.relative_to(directory)):pin(p.read_bytes()) for p in sorted(directory.rglob('*')) if p.is_file() and str(p.relative_to(directory))!=manifest}
    save(directory/manifest,{'schema':schema,'files':files})
    return pin((directory/manifest).read_bytes())['sha256']
source_sha=freeze(P/'source','SOURCE_MANIFEST.json','ndu.isolated-readout-native.source-manifest.v1')
execution=json.loads((OLD/'executor/EXECUTION_PLAN.json').read_text())
execution.update(schema='ndu.isolated-readout-native.execution.v1',source_manifest_sha256=source_sha)
save(P/'executor/EXECUTION_PLAN.json',execution)
executor_sha=freeze(P/'executor','EXECUTOR_MANIFEST.json','ndu.isolated-readout-native.executor-manifest.v1')
binding=json.loads((OLD/'metadata/INPUT_BINDING_template.json').read_text())
binding.update(schema='ndu.isolated-readout-native.input.v1',source_manifest_sha256=source_sha)
save(P/'metadata/INPUT_BINDING_template.json',binding)
write(P/'metadata/PREPARE_SOURCE.py',(OLD/'metadata/PREPARE_SOURCE.py').read_text().replace('ndu.learned8-native-real-tree.source-packet.v1','ndu.isolated-readout-native.source-packet.v1'))
compiled=[]
for d in ['source','executor']:
    for p in sorted((P/d).rglob('*.py')):
        tree=ast.parse(p.read_text(),filename=str(p));compile(tree,str(p),'exec',dont_inherit=True)
        compiled.append({'path':str(p.relative_to(P)),**pin(p.read_bytes())})
packet={'schema':'ndu.isolated-readout-native.source-packet.v1','owned_root':REMOTE,
 'source_manifest_sha256':source_sha,'executor_manifest_sha256':executor_sha,
 'science_files':{str(p.relative_to(P/'source')):p.read_text() for p in sorted((P/'source').rglob('*')) if p.is_file()},
 'executor_files':{str(p.relative_to(P/'executor')):p.read_text() for p in sorted((P/'executor').rglob('*')) if p.is_file()},
 'metadata_files':{'INPUT_BINDING_template.json':(P/'metadata/INPUT_BINDING_template.json').read_text()}}
save(P/'SOURCE_PACKET.json',packet)
save(P/'LOCAL_STATIC_REVIEW.json',{'passed':True,'AST_compile_only':True,'candidate_imports':0,'scientific_calls':0,'source_manifest_sha256':source_sha,'executor_manifest_sha256':executor_sha,'AST_members':compiled,'AST_count':len(compiled),'expected_counts':recording,'changed_profile_not_old_actual':True})
save(P/'HANDOFF_SOURCE_ONLY.json',{'schema':'ndu.isolated-readout-native.source-handoff.v1','source_only':True,'execution_authorized':False,'remote_root':REMOTE,'Git_prefix':PREFIX,'source_manifest_sha256':source_sha,'executor_manifest_sha256':executor_sha,'source_packet':pin((P/'SOURCE_PACKET.json').read_bytes()),'local_static_review':pin((P/'LOCAL_STATIC_REVIEW.json').read_bytes()),'expected_recording_counts':recording})
print(json.dumps({'source_manifest':source_sha,'executor_manifest':executor_sha,'AST_count':len(compiled),'recording_counts':recording,'packet':pin((P/'SOURCE_PACKET.json').read_bytes())},sort_keys=True))
