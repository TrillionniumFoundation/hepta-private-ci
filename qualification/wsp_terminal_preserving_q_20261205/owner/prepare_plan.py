"""Freeze one all64 owner request after actual same-source owner qualification."""
from datetime import datetime, timezone
from pathlib import Path
import ast
import gzip
import hashlib
import io
import json
import tarfile

from prior_owner_checks import OWNER_SHA, PROFILE, encoded, overlay

HERE = Path(__file__).resolve().parent
REMOTE = '/home/qian-qi/.local/state/wsp-terminal61-all-cost-owner-20261205-v1'


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    # This file is deliberately absent until the actual full CLI and negative
    # transaction finish. No fallback to a prior finite-only owner is allowed.
    gate_raw = (HERE/'OWNER_QUALIFICATION.json').read_bytes()
    gate = json.loads(gate_raw)
    assert gate['status'] == 'ACTUAL_BUILD_AND_NEGATIVE_OWNER_PASS'
    assert gate['implementation_sha256'] == OWNER_SHA
    assert gate['source_file_count'] == 759 and gate['host'] == 'rog'
    manifest_raw = (HERE/'inputs/INPUT_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    assert len(manifest) == 68
    raw = {}
    for name,p in manifest.items():
        b=(HERE/'inputs'/name).read_bytes();assert pin(b)==p;raw[name]=b
    prior = json.loads(raw['prior_native_RESULT.json'])
    assert pin(raw['prior_native_RESULT.json'])['sha256'] == '710406f1157d6e47eca16046841be15e64a32e1e66bb7cad270e1332a2829d15'
    assert prior['joint_all_cost_TRAIN_reference_qualified'] and prior['inputs_unchanged']
    assert prior['ndu_evaluation_queries']==102301 and prior['ndu_comparison_knots']==70251
    names=['PLAN.md','owner_once.py','prepare_plan.py','prior_owner_checks.py','mcp_transport.py',
        'owned_cleanup.py','OWNER_QUALIFICATION.json']
    sources={name:pin((HERE/name).read_bytes()) for name in names}
    for name in names:
        if name.endswith('.py'):ast.parse((HERE/name).read_bytes())
    assert sources['mcp_transport.py']['sha256']=='d5f65b27fed20ba79b4829f6e2422756bfc2eae542f108006de3759b0ef02d31'
    assert sources['owned_cleanup.py']['sha256']=='e8f7d4e07f0b42c089458207c85eee4873d099cddac391cb5f172044ea1c9c4c'
    base,candidate,packet=[raw[n] for n in ('trained.json','candidate.json','environment.json')]
    original=overlay(base)
    worlds=[]
    for i in range(64):
        p=raw['world_%02d.json'%i];assert pin(p)['sha256']==prior['worlds'][i]['public_sha256']
        worlds.append({'public_json':p.decode(),'expected_public_sha256':pin(p)['sha256']})
    args={'operation':'roundtrip','profile':PROFILE,'expected_implementation_sha256':OWNER_SHA,
        'environment_reference':{'packet_json':packet.decode(),'expected_packet_sha256':pin(packet)['sha256']},
        'path':REMOTE+'/output/fixtures/true-trained.safetensors','expected_sha256':pin(original)['sha256'],
        'checkpoint_json':base.decode(),'expected_checkpoint_sha256':pin(base)['sha256'],
        'candidate_checkpoint_json':candidate.decode(),'expected_candidate_checkpoint_sha256':pin(candidate)['sha256'],
        'worlds':worlds,'maximum_update_l2_norm':128.0,'declared_edit_cost':0.0,'minimum_net_gain':0.0}
    caller=encoded(args);assert len(caller)<=3*1024**2
    fields=['binary_path','binary_sha256','binary_bytes','source_root','source_manifest_path',
        'source_manifest_sha256','build_result_path','build_result_sha256','implementation_sha256',
        'negative_owner_plan_path','negative_owner_plan_sha256','negative_owner_result_path','negative_owner_result_sha256']
    plan={k:gate[k] for k in fields}
    plan.update(schema='hepta.terminal61.all-cost-owner-plan.v1',remote=REMOTE,
        frozen_utc=datetime.now(timezone.utc).isoformat(),host='rog',execution_sources=sources,inputs=manifest,
        input_manifest_sha256=pin(manifest_raw)['sha256'],ordinals=list(range(64)),source_overlay=pin(original),
        caller_request_sha256=pin(caller)['sha256'],caller_request_bytes=len(caller),
        runtime_env={'RUST_MIN_STACK':'16777216','TOKIO_WORKER_THREADS':'2'},
        cpu_quota_percent=100,memory_max_bytes=2*1024**3,nice=19,outer_timeout_seconds=660,
        latest_effect_start_elapsed_seconds=120,per_rpc_maximum_seconds=420,native_math_deadline_seconds=30,
        owner_readback_cooperative_seconds=360,pre_effect_disk_reserve_bytes=64*1024**2,
        new_model_fits=0,new_draws=0,candidate_reselection=False,planned_transaction_calls=1,
        expected_native_states=29215,expected_comparison_knots=70251,expected_evaluation_queries=102301)
    b=encoded(plan)
    with (HERE/'PLAN.json').open('xb') as f:f.write(b)
    members=[HERE/n for n in names]+[HERE/'PLAN.json']+sorted((HERE/'inputs').iterdir())
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode='w') as t:
        for path in members:
            data=path.read_bytes();item=tarfile.TarInfo(str(path.relative_to(HERE)));item.size=len(data);item.mode=0o600;item.mtime=0
            t.addfile(item,io.BytesIO(data))
    stage=gzip.compress(stream.getvalue(),mtime=0)
    with (HERE/'STAGE.tar.gz').open('xb') as f:f.write(stage)
    receipt={'plan':pin(b),'stage':pin(stage),'remote':REMOTE,'files':[str(x.relative_to(HERE)) for x in members],
        'caller_request_bytes':len(caller),'caller_request_sha256':pin(caller)['sha256']}
    (HERE/'STAGE.json').write_bytes(encoded(receipt));print(json.dumps(receipt,sort_keys=True))


if __name__=='__main__':main()
