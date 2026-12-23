"""Prepare source pins and exact metadata copies only; do not import the exporter."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
REMOTE = '/home/qian-qi/wsp0b80-old196-development177-saved-actions-export-v1'
ORIGINAL = '/home/qian-qi/wsp0b80-ownc-head196-continuation-v3'
ARCHIVE_ROOT = '/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221'
RISK = '/home/qian-qi/wsp0b80-development177-global-hinge-action-gate-v1'
COPIES = {
 'original_protocol': ('ORIGINAL_V3_PROTOCOL.json', ROOT/'provenance/ORIGINAL_V3_PROTOCOL.json',
     10257, '3c58812c8282cc15b8cfcf852a8e1f3117e1ea9c273a0002c25ca89deed5105a'),
 'parameter_seal': ('ORIGINAL_PARAMETER_SEAL.json',
     WORK/'belief49_saved_reference_read_v1/metadata_v2/downloaded/SEALED_PARAMETERS.json',
     5495, '6b5bdd12dec92c9bec8534f46bcd162752eacc490dbcaf3852fdf71ede68671f'),
 'reward_selection': ('REWARD177_SELECTED_IDENTITIES.json',
     WORK/'head147_reward_only_export_preparation_v1/SELECTED_INPUT_IDENTITIES.json',
     486663, '2ffb9104427da7ca2bf4da59dece7db96244609458863a836b361c9db5515e30'),
 'reward_manifest': ('REWARD177_OUTPUT_MANIFEST.json',
     WORK/'head147_reward_only_export_preparation_v1/execution_v2/downloaded_output/OUTPUT_MANIFEST.json',
     96498, '7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26'),
 'risk_protocol': ('RISK_PROTOCOL_FROZEN.json', WORK/'global_hinge_action_gate_v1/ACTUAL_PROTOCOL_FROZEN.json',
     7113, 'fee88facef4e2b3827f41404d533d29106bd3c6aced26cd9090deddf54c7b8c7'),
 'risk_manifest': ('RISK_OUTPUT_MANIFEST.json', WORK/'global_hinge_action_gate_v1/downloaded_output/OUTPUT_MANIFEST.json',
     24743, 'ba982a1da385e87a6ec0b67bda44aa0c871300eb74ebd834954ebffd213fa769'),
 'risk_result': ('RISK_COMPLETED_RESULT.json', WORK/'global_hinge_action_gate_v1/downloaded_output/RESULT.json',
     6125, 'c6622615da1340045417b5e39f4fc2b4e740b4712351f4171b96868e8c284163'),
}
FIXED_REMOTE = {
 'archive_index': (ARCHIVE_ROOT+'/ARCHIVE_INDEX.json', 15339331,
     '05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553'),
 'original_input_manifest': (ORIGINAL+'/INPUT_MANIFEST.json', 2220166,
     '9befdfc51df8ad9ddd74362041a842a6cb052589bd3742e742c4511d29da1368'),
 'action_seal': (ORIGINAL+'/applied/SEALED_ACTIONS.json', 399895,
     '71b01ce92212853bec8efe2e10c2a841cb5ac92e4d26c7d912f25477f2a2c92d'),
 'risk_case_index': (RISK+'/actual_once/CASE_INDEX.json', 146901,
     '38263fe21f7f2c4991dbc33f7d63fddabdcc6a3f4c6f85a4d8c974b404e836c0'),
}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(name, raw):
    with (ROOT/name).open('xb') as handle:
        handle.write(raw)


def main():
    inputs = {}
    origins = {}
    for role, (name, path, size, digest) in COPIES.items():
        raw = path.read_bytes()
        assert pin(raw) == dict(bytes=size, sha256=digest), role
        save(name, raw)
        inputs[role] = dict(path=REMOTE+'/'+name, **pin(raw))
        origins[role] = dict(local_original=str(path), **pin(raw))
    for role, (path, size, digest) in FIXED_REMOTE.items():
        inputs[role] = dict(path=path, bytes=size, sha256=digest)
    names = ['METHOD_AND_SCOPE_ZH.md', 'export_actions.py', 'run_once.py',
             'run_export_once.sh', 'prepare_protocol.py']
    sources = {}
    for name in names:
        raw = (ROOT/name).read_bytes()
        if name.endswith('.py'):
            ast.parse(raw, filename=name)
        sources[name] = pin(raw)
    protocol = dict(schema='hepta.original196.development177.saved-actions-export.v1',
        event='wsp0b80-old196-development177-saved-actions-export-once-v1',
        status='DRAFT_NOT_FOR_EXECUTION', remote_root=REMOTE, sources=sources,
        metadata_inputs=inputs, copied_metadata_origins=origins,
        archive=dict(path=ARCHIVE_ROOT+'/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',
            bytes=152472944, sha256='0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641'),
        parent_model=dict(bytes=162017,
            sha256='e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4'),
        selection=dict(group='development177', worlds=177, states=76984,
            arms=['direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000'],
            parent='E6_BASELINE', original_complete_worlds=305, original_complete_states=134211,
            original_action_tables=2440, exported_action_tables=1416,
            exported_action_bytes=615872, splits=dict(old=1,train=16,validation=16,iid=72,ood=72)),
        resources=dict(CPU_soft_hard_seconds=[20,21], AS_bytes=512<<20,
            inner_wall_alarm_seconds=30, outer_timeout_KILL_seconds=35,
            H_timeout_seconds=45, H_memory_max_bytes=640<<20, H_CPU_quota_percent=100,
            nice_min=15,single_CPU=True,NOFILE=64,CORE=0,
            metadata_file_max=16<<20, archive_hash_chunk=1<<20,
            output_total_including_lock=12<<20,output_file_max=4<<20,
            output_file_count_max=1432,terminal_reserve=1<<20,
            fixed_metadata_bytes=sum(x['bytes'] for x in inputs.values())),
        original_action_source_proof=dict(
            apply_heads=dict(bytes=11570,sha256='460384336f81bdce917bd9ffb019b4f7631338981daba85a0b6153b1524d8ae3'),
            reuse_blocks=dict(bytes=2710,sha256='777b8125e4bb52a1ef90dca1446468befa1ffb42b02cfee6c749f3f9811adbe5')),
        scope=dict(model_forwards=0,hidden_or_head_forwards=0,new_argmax_decodes=0,DP=0,LP=0,
            gradient_steps=0,new_worlds=0,parameter_or_model_payloads=0,
            world_law_value_PMF_payloads=0,per_state_risk_payloads=0,risk_comparisons=0),
        route='Bounded read-only export beside original ROG archive; no training allocation or cloud unavailability claim',
        historical_unknown='Old real147 retired-unobserved identity is not opened, reused or replayed',
        command=['/usr/bin/nice','-n','15','/bin/sh',REMOTE+'/run_export_once.sh','<PROTOCOL_SHA256>'],
        failure='Retain partial bytes and original request; no automatic retry, new key or cap increase',
        delivery='Private action tables remain private; publish source/protocol/aggregate/receipts only; Library quota blocked')
    raw = (json.dumps(protocol, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    save('PROTOCOL_DRAFT.json', raw)
    receipt = dict(protocol=pin(raw), sources=sources, copied_metadata=origins,
        original_source_protocol=inputs['original_protocol'], target_imports=0,
        original_archive_opened=False, action_assets_decoded=0, provider_calls=0)
    save('PREPARATION_RECEIPT.json', (json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps(dict(protocol=pin(raw),source_count=len(sources),
        metadata_files=len(inputs),fixed_metadata_bytes=sum(x['bytes'] for x in inputs.values()),
        action_assets_decoded=0,provider_calls=0)))


if __name__ == '__main__':
    main()
