"""Bounded private science entry; pinned sources/data, exclusive phase outputs."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable]='1'
import hashlib
import importlib.util
import io
import json
from pathlib import Path,PurePosixPath
import resource
import re
import signal
import sys
import time
import zipfile
sys.dont_write_bytecode=True


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def unpack(path,target,expected=None):
    target.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist();assert len(names)==len(set(names))<=256
        if expected is not None:assert set(names)==set(expected)
        assert sum(row.file_size for row in archive.infolist())<=64<<20
        for name in names:
            relative=PurePosixPath(name)
            assert not relative.is_absolute() and '..' not in relative.parts and '\\' not in name
            assert (archive.getinfo(name).external_attr>>16)&0o170000!=0o120000
            raw=archive.read(name);assert len(raw)<=4<<20
            if expected is not None:assert pin(raw)==expected[name]
            path=target/relative;path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as stream:stream.write(raw)


def snapshot(root):
    return {str(p.relative_to(root)):pin(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def main():
    start=time.monotonic();cpu=time.process_time()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    signal.alarm(60)
    inputs=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    request=json.loads((inputs/'REQUEST.json').read_bytes());phase=request['phase']
    assert re.fullmatch('[a-z0-9-]{1,64}',request['stage_id'])
    authority=request['execution_authority']
    assert re.fullmatch('[0-9a-f]{40}',authority['preregistered_commit'])
    assert authority['protocol']==request['protocol'] and authority['remote_readback_byte_equal'] is True
    assert re.fullmatch('[0-9a-f]{64}',authority['resource_readiness_receipt_sha256'])
    assert authority['route'] in ('official_colab_private_cpu60','authorized_bounded_rog_fallback')
    inventory=list(inputs.iterdir())
    assert 1<=len(inventory)<=16 and all(p.is_file() and not p.is_symlink() for p in inventory)
    assert all(p.stat().st_size<=4<<20 for p in inventory)
    assert sum(p.stat().st_size for p in inventory)<=8<<20
    expected_names={'REQUEST.json','PROTOCOL.json','sources.zip'}
    expected_names.update(b['file'] for b in request['bundles'])
    expected_names.update(b['file'] for b in request.get('direct_files',[]))
    assert {p.name for p in inventory}==expected_names
    allowed={'compile','fit','validate_train_block','merge_train','select','materialize','entropy',
             'test_block','aggregate','support_block','support_merge','statistics','finalize'}
    assert phase in allowed
    protocol_raw=(inputs/'PROTOCOL.json').read_bytes();assert pin(protocol_raw)==request['protocol']
    protocol=json.loads(protocol_raw)
    assert protocol['caps']['CPU_soft']==45 and protocol['caps']['CPU_hard']==46
    assert protocol['caps']['AS_bytes']==1<<30 and protocol['caps']['wall_seconds']==60
    assert protocol['caps']['file_bytes']==4<<20
    assert pin(Path(__file__).read_bytes())==protocol['sources']['stage_entry.py']
    work=Path.cwd()/('work-safe-margin-'+request['stage_id']);work.mkdir(exist_ok=False)
    source=work/'source';unpack(inputs/'sources.zip',source,protocol['sources'])
    root=work/'experiment';root.mkdir();(root/'PROTOCOL.json').write_bytes(protocol_raw)
    for bundle in request['bundles']:
        name=bundle['file'];assert PurePosixPath(name).name==name
        assert pin((inputs/name).read_bytes())==bundle['identity']
        unpack(inputs/name,root,bundle['members'])
    for item in request.get('direct_files',[]):
        name=item['file'];assert PurePosixPath(name).name==name
        relative=PurePosixPath(item['logical_name'])
        assert not relative.is_absolute() and '..' not in relative.parts and '\\' not in item['logical_name']
        raw=(inputs/name).read_bytes();assert len(raw)<=4<<20 and pin(raw)==item['identity']
        target=root/relative;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:stream.write(raw)
    before=snapshot(root);sys.path.insert(0,str(source))
    import research_io as research
    args=request.get('arguments',{})
    if phase=='compile':
        import compile_problem;result=compile_problem.compile_problem(root)
    elif phase=='fit':
        import fit_one;result=fit_one.fit_one(root,args['family'],args['anchor'],args['compiled'])
    elif phase=='validate_train_block':
        import validate_family;result=validate_family.validate_train_block(root,args['compiled'],args['block'])
    elif phase=='merge_train':
        import validate_family;result=validate_family.merge_train(root,args['compiled'],args['blocks'])
    elif phase=='select':
        import validate_family;result=validate_family.select_and_seal(root,args['compiled'],args['training_validation'])
    elif phase=='materialize':
        import materialize;result=materialize.materialize(root,args['seal'],root/'ORIGINAL_CHECKPOINT.private.json.gz')
    elif phase=='entropy':
        import materialize;result=materialize.test_entropy(root,args['seal'],args['materialization'])
    elif phase=='test_block':
        import test_blocks;result=test_blocks.evaluate_block(root,args['block'],args['seal'],args['materialization'],args['entropy'])
    elif phase=='aggregate':
        import aggregate_test;result=aggregate_test.aggregate(root,args['blocks'])
    elif phase=='support_block':
        import aggregate_test;result=aggregate_test.certificate_block(root,args['block'],args['aggregate'])
    elif phase=='support_merge':
        import aggregate_test;result=aggregate_test.finalize_support(root,args['aggregate'],args['blocks'])
    elif phase=='statistics':
        spec=importlib.util.spec_from_file_location('safe_margin_statistics',source/'statistics.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        result=module.main(root,args['aggregate'])
    else:
        import finalize;result=finalize.finalize(root,args['aggregate'],args['support'],args['statistics'])
    after=snapshot(root)
    for name,identity in before.items():
        assert name in after
        if after[name]!=identity:assert phase=='finalize' and name.startswith('staged/')
    assert {name:pin((source/name).read_bytes()) for name in protocol['sources']}==protocol['sources']
    changed={name:identity for name,identity in after.items() if before.get(name)!=identity}
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name in sorted(changed):
            info=zipfile.ZipInfo(name,date_time=(2026,12,26,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,(root/name).read_bytes())
    payload=memory.getvalue();assert len(payload)<=4<<20
    outputs=Path.cwd()/'results';outputs.mkdir(exist_ok=True)
    with (outputs/'STAGE_OUTPUTS.zip').open('xb') as stream:stream.write(payload)
    receipt={'schema':'hepta-safe-margin-stage-complete-v6','phase':phase,'stage_id':request['stage_id'],
        'completed':True,'protocol':request['protocol'],'request':pin((inputs/'REQUEST.json').read_bytes()),
        'outputs':pin(payload),'output_members':changed,'input_snapshot':before,
        'source_identity':pin(Path(__file__).read_bytes()),'runtime':research.runtime(),
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
        'limits_enforced':{'CPU':[45,46],'AS_bytes':1<<30,'file_bytes':4<<20,'wall_alarm_seconds':60}}
    research.save(outputs/'STAGE_COMPLETE.json',receipt)
    signal.alarm(0)
    print(json.dumps({'completed':True,'phase':phase,'stage_id':request['stage_id'],'outputs':receipt['outputs'],
                      'CPU_seconds':receipt['CPU_seconds'],'wall_seconds':receipt['wall_seconds']}),flush=True)


if __name__=='__main__':main()
