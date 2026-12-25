"""Create-only byte/format derivation for the two already fixed worlds.

No hidden/head/exp/DP/QR call. No teacher, previous candidate, old halfspace
packet, or target is passed to the new native strict operation.
"""
from pathlib import Path
import hashlib
import json
import os
import resource
import shutil
import sys
import time

sys.dont_write_bytecode = True
OLD = Path('/tmp/wsp-20a6-runtime/qualification/wsp_transaction_integration_20261203/actual_two_graphs_v1')
OLD_PROTOCOL_SHA = '9691a620bbfaaea1754890422aae10bb66cb39139227790d60b38b94f918728a'
HELPER_SHA = '2a0914cfd714ce175e4de93834ac36015d3830d05aed4d4bbc09fc98ae91e6f3'
WORLDS = [('IID_000',803),('IID_001',510)]
OPERATION = 'plan_strict_transact_neuron_charge244_q147'
GOAL = 'original-trunk.fixed-B49.native-safe-bfs-strict-source49.v1'
OBJECTIVE = 'hepta.renewal.six-tick.stored-f64-dyadic-additive-no-renormalization.v1'
PROFILE = 'original-trunk.fixed-B49.q147.v1'


def pin(path):
    raw = path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:
        assert f.write(raw)==len(raw)
        f.flush()
        os.fsync(f.fileno())
    assert path.read_bytes()==raw


def main():
    started=time.monotonic()
    base=Path(__file__).resolve().parent
    info=os.statvfs(base)
    assert info.f_bavail*info.f_frsize>=512*1024**2
    protocol_path=OLD/'PROTOCOL_FROZEN.json'
    assert pin(protocol_path)['sha256']==OLD_PROTOCOL_SHA
    old=json.loads(protocol_path.read_bytes())
    output=base/'inputs'
    output.mkdir(exist_ok=False)
    source_records={}
    def original(name):
        path=OLD/'inputs'/name
        assert pin(path)==old['inputs'][name],name
        raw=path.read_bytes()
        source_records[name]={'source_path':str(path),**pin(path)}
        return raw
    for name in ['ORIGINAL.MODEL.json','q147_catalogue_reader.py','RECOVERY_PEER.json','DERIVATION_RESULT.json']:
        save(output/name,original(name))
    model=(output/'ORIGINAL.MODEL.json').read_bytes()
    model_sha=hashlib.sha256(model).hexdigest()
    assert model_sha=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
    derived=[]
    for world,n in WORLDS:
        old_request=json.loads(original(world+'/REQUEST.private.json'))
        assert set(old_request)=={'operation','objective_profile','planning_profile','anchor','gate','summary'}
        assert old_request['objective_profile']==OBJECTIVE and old_request['planning_profile']==PROFILE
        assert old_request['anchor']=={'sha256':model_sha,'bytes_hex':model.hex()}
        gate=old_request['gate']
        assert len(gate['state_ids'])==n and gate['require_all_states_nondecreasing'] is True
        assert gate['minimum_gain_word']=='0000000000000000'
        names=['GRAPH.json','GRAPH.hndag','X.f64le','ORIGINAL_H.f64le',
               'ORIGINAL_KEEP_logits.f64le','ORIGINAL_KEEP_scores.f64le',
               'ORIGINAL_KEEP_actions.i64le','MEMBER_SHA256.json','BINDINGS.json']
        for name in names:
            save(output/world/name,original(world+'/'+name))
        assert (output/world/'GRAPH.hndag').read_bytes().hex()==gate['graph_wire_hex']
        assert pin(output/world/'GRAPH.hndag')['sha256']==gate['graph_sha256']
        assert (output/world/'X.f64le').read_bytes().hex()==gate['feature_f64_le_hex']
        assert pin(output/world/'X.f64le')['sha256']==gate['feature_sha256']
        assert (output/world/'X.f64le').stat().st_size==n*85*8
        assert (output/world/'ORIGINAL_H.f64le').stat().st_size==n*49*8
        request={'operation':OPERATION,'objective_profile':OBJECTIVE,'planning_profile':PROFILE,
                 'goal_profile':GOAL,'anchor':old_request['anchor'],'gate':gate}
        raw=encode(request)
        save(output/world/'REQUEST.private.json',raw)
        derived.append({'world':world,'states':n,'source_composed_request':source_records[world+'/REQUEST.private.json'],
                        'new_strict_request':pin(output/world/'REQUEST.private.json'),
                        'anchor_and_complete_gate_equal_original':True,'dropped_external_summary':True,
                        'no_candidate_teacher_H_target_or_program_in_native_request':True})
    helper=OLD/'reference_v1.py'
    assert pin(helper)['sha256']==HELPER_SHA
    save(base/'legacy_helpers_v1.py',helper.read_bytes())
    inputs={str(p.relative_to(output)):pin(p) for p in sorted(output.rglob('*')) if p.is_file()}
    result={'schema':'hepta.strict.actual-two-world-input-format-derivation.v1',
            'original_protocol_sha256':OLD_PROTOCOL_SHA,'source_records':source_records,'worlds':derived,
            'inputs':inputs,'legacy_helper':pin(base/'legacy_helpers_v1.py'),
            'old_helper_verify_world_is_not_called':True,'selection_provenance':old['selection_provenance'],
            'old_full_halfspaces_or_candidate_not_copied_to_native_inputs':True,
            'source_semantics_proved_by_hash':False,'new_worlds':0,'NN_calls':0,'exp_calls':0,
            'DP_calls':0,'QR_calls':0,'training_steps':0,
            'volume':{'path':str(base),'device':base.stat().st_dev,'free_bytes_before':info.f_bavail*info.f_frsize},
            'source_sha256':pin(Path(__file__))['sha256'],
            'full_format_process_cpu_seconds':sum(resource.getrusage(resource.RUSAGE_SELF)[:2]),
            'main_format_wall_seconds':time.monotonic()-started,
            'measurement_scope':'Whole process CPU; main-entry wall. Complete original/new bulk input and helper hashes, readbacks and fsync included; final small derivation receipt serialization excluded.'}
    save(base/'INPUT_DERIVATION_RESULT.json',encode(result))
    print(json.dumps({'schema':result['schema'],'worlds':derived,'inputs':len(inputs),
                      'full_format_process_cpu_seconds':result['full_format_process_cpu_seconds'],
                      'main_format_wall_seconds':result['main_format_wall_seconds'],
                      'result':pin(base/'INPUT_DERIVATION_RESULT.json'),'scientific_calls':0}),flush=True)


if __name__=='__main__':
    main()
