"""Preparation only: hash frozen exposed inputs, observe runtime, freeze budget."""
from pathlib import Path
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
import datetime,gzip,io,json,tarfile
from evidence_io import PRIORITY,canonical,read,save,sha
from tensor_io import active_profile
ROOT=Path(__file__).resolve().parents[1]

def main():
    input_raw=(ROOT/'INPUT_MANIFEST.json').read_bytes();manifest=json.loads(input_raw)
    for row in manifest['files']:
        b=(ROOT/row['path']).read_bytes()
        if (len(b),sha(b))!=(row['bytes'],row['sha256']):raise ValueError('input pin before freeze')
    archive=read(ROOT/'inputs/NEW128_RESULT.json')['world_archives'];keyed={Path(x['path']).name.removesuffix('.tar.gz'):x for x in archive}
    order=list(PRIORITY)+sorted(set(keyed)-set(PRIORITY));worlds=[];offset=0
    for key in order:
        row=keyed[key];raw=(ROOT/'inputs/new128'/Path(row['path']).name).read_bytes()
        if (len(raw),sha(raw))!=(row['bytes'],row['sha256']):raise ValueError('new128 archive pin')
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:w=json.loads(gzip.decompress(t.extractfile('INPUTS.private.json.gz').read()))
        n=len(w['states']);worlds.append({'key':key,'stratum':'new128','states':n,'offset':offset,'root':w['root'],
            'state_mask_law_identity':sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')}))});offset+=n
    if offset!=57981:raise ValueError('all exposed128 states')
    for row in read(ROOT/'inputs/OLD33_ORDER.json')['inputs']:
        key=row['phase']+'_'+str(row['index']).zfill(2);b=(ROOT/'inputs/old33/worlds'/(key+'.json.gz')).read_bytes()
        if sha(b)!=row['sha256']:raise ValueError('old33 world pin')
        w=json.loads(gzip.decompress(b));n=len(w['states'])
        worlds.append({'key':key,'stratum':'old33','states':n,'offset':offset,'root':w['root'],
            'state_mask_law_identity':sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')}))});offset+=n
    if len(worlds)!=161 or offset!=71433:raise ValueError('all world and state identities')
    scope={'worlds':worlds,'states':offset,'world_count':len(worlds),'new_world_generation':0,'Actor':0,'solver':0}
    save(ROOT/'WORLD_SCOPE.json',scope);save(ROOT/'NUMERIC_PROFILE_FROZEN.json',active_profile())
    limits={'candidates_per_arm':4,'solver_calls':8,'solver_iterations':200,'solver_ftol':1e-12,'solver_wall_seconds':60,
        'accumulated_states_per_arm':4096,'groups_per_problem':4096,'comparison_constraints':20480,'total_constraints':28673,
        'baseline_actor_calls':71433,'candidate_actor_calls':571464,'total_actor_calls':642897,
        'direct_representation_calls':71433,'value_passes':2576,'value_updates':1142928,
        'wall_seconds':1200,'process_group_cpu_seconds':900,'process_group_rss_bytes':1610612736,
        'own_directory_bytes':536870912,'minimum_free_bytes':536870912}
    p={'schema':'fit53-exposed161-candidate-own-reachability-v1','request_id':'wsp2a7-fit53-root-repair-20261217-v1',
        'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'fixed_root':str(ROOT),
        'arms':['root_selected','saved_gate'],'new_worlds':0,'new_entropy':0,'new_alpha':0,'known_exposed_signature_count':3696,
        'limits':limits,'thread_keys':['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'],
        'source_pins':{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sorted((ROOT/'source').glob('*.py'))},
        'input_manifest_sha256':sha(input_raw),'world_scope_sha256':sha((ROOT/'WORLD_SCOPE.json').read_bytes()),
        'numeric_profile_sha256':sha((ROOT/'NUMERIC_PROFILE_FROZEN.json').read_bytes()),
        'control_qualification_sha256':sha((ROOT/'CONTROL_QUALIFICATION.json').read_bytes()),
        'proof_sha256':sha((ROOT/'ROOT_REPAIR_PROOF_ZH.md').read_bytes()),'design_sha256':sha((ROOT/'DESIGN_REVIEW_ZH.md').read_bytes()),
        'resource_decision_sha256':sha((ROOT/'RESOURCE_DECISION.json').read_bytes()),
        'model_sha256':{name:sha((ROOT/'inputs/models'/(name+'.safetensors')).read_bytes()) for name in ('parent','robust_f32')},
        'root_gate':'All161 worlds and both known laws: candidate root >= max(parent_F32 root,initial_robust_F32 root), exact rational, no tolerance',
        'root_selected_teacher':'Per world/law choose rootmax once, tie robust, then hold that complete policy value fixed at all states',
        'saved_gate_teacher':'New128 existing frozen robust_duallaw_gate policy values; old33 robust_F32 values; require every teacher root>=root floor',
        'state_selection':'Each preceding candidate own positive-edge root reach, union of both laws; permanently accumulate every negative teacher-advantage state',
        'alias':'exact original hidden49 bytes and legal mask; no additional analytic score bias in this frozen Actor',
        'witness':'initial robust maximum allowed score, lowest-index tie; exclude STOP only when both opposite terminal actions unsafe and legal; if no witness strict-margin obstruction',
        'optimizer':'One SLSQP per round, x0=0 at initial robust, analytic Jacobian, fixed maxiter200 ftol1e-12; closest-initial-robust head objective; trust1 radius4',
        'continuous_margin':'1/16384','rounded_and_original_actor_margin':'1/32768','coefficient_cast_error_bound':'1/4194304',
        'certificate_failure':'Retain finite raw endpoint; no Actor quality evaluation unless solver success and continuous+rounded primal/storage checks pass; unmeasured root quality unknown',
        'edit_gate':'Exact continuous+rounded primal and storage domain plus original Actor selected-state margin; dual gap and objective<=center are not quality gates',
        'stop':'First passing exact root and edit gate per arm, or finite limit/structural conflict/solver or certificate failure; no restart or budget enlargement',
        'fallback':'Complete parent4324-word original file selection only; restores parent values but does not satisfy new max(parent,robust) root floor; no native or production mutation',
        'old33_parent_value_provenance':'Values originated under FP64 parent; exact FP64/F32 action equivalence and full Bellman substitution for saved F32 actions establish valid F32 policy values',
        'execution':'Authorized local single-thread CPU fallback; bind previous source transport conclusion and actual separate Colab80run receipts; this phase makes no new cloud allocation or transport claim',
        'scope':'All161 exposed design data, no generalization confidence or statistical/native/live NDU admission'}
    save(ROOT/'PROTOCOL_FROZEN.json',p)
    print(json.dumps({'protocol_sha256':sha((ROOT/'PROTOCOL_FROZEN.json').read_bytes()),'source_files':len(p['source_pins']),
        'input_files':len(manifest['files']),'worlds':161,'states':offset,'new_Actor':0,'new_solver':0}))
if __name__=='__main__':main()
