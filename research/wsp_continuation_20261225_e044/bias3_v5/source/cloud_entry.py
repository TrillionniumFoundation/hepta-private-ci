"""Dependent original-bias3 semantic stages via official private CPU60 inputs."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path,PurePosixPath
import shutil
import sys
import time
import zipfile

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def unpack(path,directory,expected=None):
    directory.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist()
        assert len(names)==len(set(names))<=64
        if expected is not None: assert set(names)==set(expected)
        assert sum(x.file_size for x in archive.infolist())<=32<<20
        for name in names:
            rel=PurePosixPath(name)
            assert not rel.is_absolute() and '..' not in rel.parts and '\\' not in name
            raw=archive.read(name);assert len(raw)<=4<<20
            if expected is not None: assert identity(raw)==expected[name]
            target=directory/rel;target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream:stream.write(raw)


def bundle(root,target,checkpoints):
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(x for x in root.rglob('*') if x.is_file()):
            rel=path.relative_to(root)
            belongs=rel.parts[0] in ('full','staged') or rel.as_posix()=='FULL_BASE.private.json.gz'
            if belongs!=checkpoints: continue
            assert path.is_file() and path.stat().st_size<=4<<20
            info=zipfile.ZipInfo(rel.as_posix(),date_time=(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,path.read_bytes())
    raw=memory.getvalue();assert len(raw)<=4<<20
    with target.open('xb') as stream:stream.write(raw)
    return identity(raw)


def main():
    started,cpu=time.monotonic(),time.process_time()
    inputs=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']);request=json.loads((inputs/'REQUEST.json').read_text())
    phase=request['phase'];assert phase in ('programs','select','materialize','evaluate')
    work=Path.cwd()/('work-bias3-v5-'+phase);work.mkdir(exist_ok=False);root=work/'experiment'
    if phase=='programs':
        root.mkdir();shutil.copyfile(inputs/'PROTOCOL.json',root/'PROTOCOL.json');shutil.copyfile(inputs/'MODEL.private.json.gz',root/'MODEL.private.json.gz')
    else:
        for entry in request['bundles']:
            name=entry['name'];assert PurePosixPath(name).name==name
            path=inputs/name;assert identity(path.read_bytes())=={k:entry[k] for k in ('bytes','sha256')};unpack(path,root)
    assert identity((root/'PROTOCOL.json').read_bytes())==request['protocol']
    protocol=json.loads((root/'PROTOCOL.json').read_text());sources=work/'source';unpack(inputs/'sources.zip',sources,protocol['sources'])
    sys.path.insert(0,str(sources));import run
    if phase in ('programs','select'):
        assert not (inputs/'ORIGINAL_CHECKPOINT.private.json.gz').exists()
        assert not (root/'EVALUATION_LAW.private.json').exists() and not (root/'FULL_BASE.private.json.gz').exists()
    if phase=='programs':
        run.programs(root);receipt={'program_receipt':identity((root/'PROGRAMS_COMPLETE.json').read_bytes()),'runtime':run.load(root/'PROGRAMS_COMPLETE.json')['runtime']}
    elif phase=='select':
        run.select(root,request['programs_sha256']);seal=run.load(root/'CANDIDATES_SEALED.json')
        receipt={'seal':identity((root/'CANDIDATES_SEALED.json').read_bytes()),'selected_labels':seal['selected_labels'],'runtime':seal['runtime']}
    elif phase=='materialize':
        run.materialize(root,request['seal_sha256'],inputs/'ORIGINAL_CHECKPOINT.private.json.gz')
        receipt={'materialization':identity((root/'FULL_MATERIALIZATION.json').read_bytes()),'seal_sha256':request['seal_sha256'],'runtime':run.load(root/'FULL_MATERIALIZATION.json')['runtime']}
    else:
        run.evaluate(root,request['seal_sha256'],request['materialization_sha256']);run.checked(root)
        spec=importlib.util.spec_from_file_location('bias3_bootstrap',sources/'statistics.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.main(root)
        receipt={'result':identity((root/'RESULT.json').read_bytes()),'statistics':identity((root/'STATISTICS.json').read_bytes()),'runtime':run.load(root/'CANDIDATES_SEALED.json')['runtime']}
    outputs=Path.cwd()/'results';outputs.mkdir(exist_ok=True)
    receipt['core_bundle']=bundle(root,outputs/('bias3_'+phase+'_core.zip'),False)
    receipt['checkpoint_bundle']=bundle(root,outputs/('bias3_'+phase+'_checkpoints.zip'),True)
    receipt.update(completed=True,phase=phase,source_entry=identity(Path(__file__).read_bytes()),wrapper_CPU_seconds=time.process_time()-cpu,wrapper_wall_seconds=time.monotonic()-started)
    run.save(outputs/('bias3_'+phase+'_receipt.json'),receipt);print(json.dumps(receipt),flush=True)


if __name__=='__main__':main()
