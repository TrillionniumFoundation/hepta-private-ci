"""Freeze a complete original-source private-input confirmation closure."""
import argparse,gzip,io,json,os,stat,zipfile
from pathlib import Path
import io_tools as c
import private_confirmation_entry as entry
HERE=Path(__file__).resolve().parent
MATERIALS=HERE.parent/'root/transfer/qp_originals/materials'

def closure():
    family=c.load(HERE/'CANDIDATE_FAMILY_FREEZE.json')
    assert family['completed'] and family['no_more_candidate_selection_for_this_confirmation']
    files={}
    program=['confirm256_cloud.py','cloud_evidence.py','confirmation_environment.py','confirm256.py',
             'confirmation_worker.py','confirmation_statistics.py','io_tools.py','model_identities.py',
             'private_confirmation_entry.py','build_confirm_private.py']
    for name in program:files['program/'+name]=c.read(HERE/name)
    for path in sorted((HERE/'reference/evaluation').glob('*.py')):
        files['program/reference/evaluation/'+path.name]=c.read(path)
    for path in sorted((MATERIALS/'evaluator').glob('*.py')):
        files['materials/evaluator/'+path.name]=c.read(path)
    files['materials/fresh_interfaces_4304.py']=c.read(MATERIALS/'fresh_interfaces_4304.py')
    files['materials/source_closure/SOURCE_IDENTITY.json']=c.read(MATERIALS/'source_closure/SOURCE_IDENTITY.json')
    identity=c.load(MATERIALS/'source_closure/SOURCE_IDENTITY.json')
    for name,pin in identity['files'].items():files['materials/source_closure/'+name]=c.read(MATERIALS/'source_closure'/name,pin)
    code={name:c.pin(raw) for name,raw in files.items()};models={}
    for name,pin in family['models'].items():
        dest='models/'+name+'.json.gz';files[dest]=c.read(pin['file'],pin)
        models[name]=dict(file=dest,**c.pin(files[dest]))
    files['family.json']=c.read(HERE/'CANDIDATE_FAMILY_FREEZE.json')
    files['history.sha256.bin']=c.read(HERE/'history/KNOWN_UNION.sha256.bin',family['history'])
    dev=c.load(HERE/'cloud_development44_v4/DEVELOPMENT44_PROTOCOL.json')
    dataset=c.load(HERE/'development_inputs_v1/DATASET.json')
    qualification=dict(cases=[{k:x[k] for k in ('name','public','states')} for x in dataset['cases']],array_pins=dev['array_pins'])
    files['qualification.json.gz']=gzip.compress(c.encoded(qualification),mtime=0)
    p=protocol(code,models,files)
    files['CONFIRMATION256_PROTOCOL.json']=c.encoded(p)
    return p,files

def protocol(code,models,files):
    return dict(schema='hepta-target012-confirm256-private-v1',namespace='hepta-target012-confirm256-20261225-7b12-v1',
        materials='materials',code_and_original_sources=code,models=models,
        family=dict(file='family.json',**c.pin(files['family.json'])),
        qualification=dict(file='qualification.json.gz',**c.pin(files['qualification.json.gz'])),
        history=dict(file='history.sha256.bin',**c.pin(files['history.sha256.bin'])),history_count=6224,
        worlds=256,per_domain=128,slots_per_domain=4096,entropy_bytes=131072,entropy_calls=1,seed_bits=128,
        seed_byteorder='big',peers_retained=True,all_publics_before_graphs=True,all_graphs_before_Actor=True,
        original_sampling_target='independent128-bit seeds; each proposal independently conditioned on the same fixed6224 historical exclusion set; phase peers retained; equal IID/OOD mixture',
        runtime=dict(python_accepted=[[3,12,16],[3,13,18]],numpy='2.3.5',threadpoolctl='3.6.0',
            dependency_handling='reuse exact installed versions only; no pip or other installation; fail before model/entropy if unavailable',
            qualification='full original177 H/out/actions/masks/scores exact bytes before fresh entropy'),
        budget=dict(total_CPU_seconds=540,wall_seconds=570,AS_bytes=2*1024**3,single_core=True,
                    evidence_parts=20,part_logical_bytes=3*1024**2,science_storage_bytes=64*1024**2),
        resource_profile='private-ml-cpu600-as16g-art96m-v1',private_input_protocol='hepta-colab-private-inputs-cpu600-v1',
        research_NDU=dict(gamma='1/4',c='1/100',amortized_edit_cost='0',physical_compute_price='UNKNOWN'),
        hard_budgets_vs_E6=dict(mean_delta_min='0',pooled_CVaR_delta_max='0',calls_delta_max='0'),
        inference=dict(scalar_family=12,family_alpha='1/20',bootstrap_replicates=20000,bootstrap_seed=202612250901,
            paired=True,stratified=True,both_laws_share_indices=True,MC_family_alpha='1/100',
            MC_endpoint_ranks=dict(lower=[21,67],upper=[19934,19980]),MC_rank_arithmetic='exact integer binomial CDF',
            bootstrap_coverage='approximate',exact_sample_metrics=True,Hoeffding_mean_calls=True,CVaR_population_bound='deterministic range only'),
        duplicate_matched_E6_comparison_retained=True,
        failure_rule='preserve incomplete evidence and any fresh tape; no redraw, sample replacement, optional stopping, model change, outcome-dependent thresholds or automatic retry',
        production_adoption=False)

def pack(files):
    stream=io.BytesIO();manifest={n:c.pin(raw) for n,raw in files.items()}
    all_files=dict(files,**{'MANIFEST.json':c.encoded(manifest)})
    assert len(all_files)<=128 and sum(map(len,all_files.values()))<=8*1024**2
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=False) as z:
        for name,raw in sorted(all_files.items()):
            assert len(raw)<=4*1024**2
            item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.create_system=3;item.external_attr=(stat.S_IFREG|0o600)<<16
            item.compress_type=zipfile.ZIP_DEFLATED;z.writestr(item,raw)
    raw=stream.getvalue();assert len(raw)<=4*1024**2
    return raw,manifest

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--freeze',action='store_true');args=ap.parse_args()
    p,files=closure();raw,manifest=pack(files)
    identity=dict(name='CONFIRM_INPUTS.private.zip',**c.pin(raw));protocol_pin=c.pin(files['CONFIRMATION256_PROTOCOL.json'])
    source=entry.source(identity,protocol_pin);compile(source,'CONFIRM_SOURCE.py','exec');assert len(source)<=262144
    receipt=dict(completed=True,input=identity,protocol=protocol_pin,source=dict(file='CONFIRM_SOURCE.py',**c.pin(source)),
        raw_files=len(files),raw_bytes=sum(map(len,files.values())),new_worlds=0,entropy_calls=0,model_forward_calls=0,
        artifact_names=['EVIDENCE_%02d.zip'%i for i in range(20)]+['SUMMARY.json','hepta-input-attestation.json','hepta-process-resources.json'],
        plan_artifact_names_excluding_router_managed=['EVIDENCE_%02d.zip'%i for i in range(20)]+['SUMMARY.json'],
        router_managed_attestations_do_not_pass_explicitly=['hepta-input-attestation.json','hepta-process-resources.json'],
        required_input_mode='0600 regular single-link, task-owned manifest, original private-input CPU600 route',
        private_archive_and_source_not_for_Git=True)
    if args.freeze:
        root=HERE/'confirmation_private_v1';root.mkdir(exist_ok=False)
        c.save(root,identity['name'],raw,binary=True);os.chmod(root/identity['name'],0o600)
        c.save(root,'CONFIRM_SOURCE.py',source,binary=True)
        c.save(root,'CONFIRMATION256_PROTOCOL.json',p);c.save(root,'INPUT_MANIFEST.json',manifest)
        c.save(root,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode(),end='')

if __name__=='__main__':main()
