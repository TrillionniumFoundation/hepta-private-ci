"""Freeze reviewed-method materials for exactly one future1024 epoch; no entropy."""
from pathlib import Path
import argparse
import zipfile
import common as c


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--version',default='v1')
    args=parser.parse_args()
    assert args.version in ('v1','v2')
    root=c.HERE
    qualified=c.load(root/'prospective_qualification_v1/EPOCH_RESULT.json')
    assert qualified['completed'] and qualified['mode']=='development_fixture'
    assert qualified['sampling']['entropy_calls']==0
    code=qualified['code_files']
    payload={name:c.check(root/name,identity) for name,identity in code.items()}
    documents=('CONFIRMATION_PLAN.zh.md','BOUNDS_AND_PREFIX.zh.md','CONFIRMATION_MODELS.json',
        'CONFIRMATION_DESIGN.json','HISTORY_RECEIPT.json','ROG_QUALIFICATION_RECEIPT.json')
    if args.version=='v2':
        documents+=('GENERATION_BOUNDARY.zh.md','STATISTICS_CAPACITY_RECEIPT.json')
    for name in documents: payload[name]=(root/name).read_bytes()
    with zipfile.ZipFile(root/'CLOUD_MATERIALS_V1.private.zip') as z:
        manifest=z.read('MATERIALS_MANIFEST.json')
    base='/tmp/wsp-neuron-a467-20261222/confirmation1024_'+args.version
    p=dict(schema='hepta-neuron-confirmation1024-v1',mode='confirmation',
        namespace='hepta_neuron_root_policy_confirm1024_20261222_a467_'+args.version,
        output_root=base+'/epoch',materials='/tmp/wsp-neuron-a467-20261222/rog_qualification/evaluation_16/materials',
        materials_manifest=c.pin(manifest),materials_wire_bytes=1454571,
        materials_archive=c.pin((root/'CLOUD_MATERIALS_V1.private.zip').read_bytes()),
        documents={name:c.pin(payload[name]) for name in documents},
        operational_authority='this protocol and qualified code; materials archive contains an earlier preparation-only plan snapshot',
        runtime=qualified['runtime'],code_files=code,batch_size=16,
        sample=dict(worlds=1024,iid=512,ood=512),
        sampler=dict(history_count=4496,entropy_calls=1,entropy_bytes=131072,slots_per_domain=4096,
            seed_bits=128,byteorder='big',rng='PCG64',peers='retained',historical_matches='rejected',
            sampling_unit='independent seed-conditioned root',all_publics_before_graphs=True,
            all_graphs_before_Actor_predict=True,no_optional_stopping=True),
        caps=dict(CPU_seconds=3600,wall_seconds=7200,storage_bytes=64*1024**2),
        child_caps=dict(CPU_soft=45,CPU_hard=46,wall=60,AS_bytes=1024**3,file_bytes=4*1024**2),
        inference=dict(primary_scalars=8,family_alpha=.05,bootstrap_replicates=20000,
            bootstrap_seed=202612220901,world_paired=True,domain_stratified=True,
            both_laws_share_indices=True,pooled_PMF_tail_recomputed=True,
            MC_endpoint_family=16,MC_family_alpha=.01,MC_expanded_NDU_rectangle=True,
            approximate_bootstrap=True,Hoeffding_mean_and_calls_separate=True,
            reward_range=[-3,1],inclusive_calls_range=[1,7]),
        review_receipt=base+'/INDEPENDENT_REVIEW.json',
        execution_backend='HeptaRuntime h_process, ROG, fixed single core',
        frozen_model_family=c.pin((root/'CONFIRMATION_MODELS.json').read_bytes()),
        fixture_qualification=dict(file='prospective_qualification_v1/EPOCH_RESULT.json',
            **c.pin((root/'prospective_qualification_v1/EPOCH_RESULT.json').read_bytes())),
        candidate_reselection=False,parameter_updates=0,production_adoption=False,
        storage_enforcement='64MiB pre-write total bytes admission; not filesystem quota; per-file RLIMIT_FSIZE4MiB',
        failure_rule='stop incomplete epoch; no retry, replacement request, sample replacement or model change')
    raw=c.encoded(p)
    suffix='' if args.version=='v1' else '_'+args.version.upper()
    c.save(root/('CONFIRMATION_PROTOCOL'+suffix+'.json'),raw)
    payload['CONFIRMATION_PROTOCOL.json']=raw
    bundle=root/('CONFIRMATION1024_'+args.version.upper()+'.private.zip')
    with bundle.open('xb') as stream:
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,data in sorted(payload.items()): z.writestr(name,data)
            z.writestr('BUNDLE_MANIFEST.json',c.encoded({name:c.pin(data) for name,data in payload.items()}))
    receipt=dict(schema='hepta-neuron-confirmation-epoch-freeze-v1',
        protocol=c.pin(raw),bundle=c.pin(bundle.read_bytes()),remote_root=base,
        qualified_code_unchanged=True,entropy_calls=0,new_worlds=0,
        independent_review_pending=True,production_adoption=False)
    c.save(root/('CONFIRMATION_FREEZE_RECEIPT'+suffix+'.json'),receipt)
    print(receipt)


if __name__=='__main__': main()
