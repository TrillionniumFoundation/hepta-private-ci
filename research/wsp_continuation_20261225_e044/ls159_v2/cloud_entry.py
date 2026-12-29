"""Both bounded Colab stages use official HEPTA_PRIVATE_INPUT_ROOT inputs only."""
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
    directory.mkdir(parents=True,exist_ok=False)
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


def bundle(root,target):
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(root.iterdir()):
            assert path.is_file() and path.stat().st_size<=4<<20
            info=zipfile.ZipInfo(path.name,date_time=(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,path.read_bytes())
    raw=memory.getvalue();assert len(raw)<=4<<20
    with target.open('xb') as stream:stream.write(raw)
    return identity(raw)


def main():
    started,cpu=time.monotonic(),time.process_time()
    inputs=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']);request=json.loads((inputs/'REQUEST.json').read_text())
    phase=request['phase'];assert phase in ('fit','evaluate')
    work=Path.cwd()/('work-ls159-v2-'+phase);work.mkdir(exist_ok=False)
    root=work/'experiment'
    if phase=='fit':
        root.mkdir();shutil.copyfile(inputs/'PROTOCOL.json',root/'PROTOCOL.json');shutil.copyfile(inputs/'MODEL.private.json.gz',root/'MODEL.private.json.gz')
    else:
        assert identity((inputs/'fit_bundle.zip').read_bytes())==request['fit_bundle']
        unpack(inputs/'fit_bundle.zip',root)
        shutil.copyfile(inputs/'EVALUATION_LAW.private.json',root/'EVALUATION_LAW.private.json')
    assert identity((root/'PROTOCOL.json').read_bytes())==request['protocol']
    protocol=json.loads((root/'PROTOCOL.json').read_text());sources=work/'source'
    unpack(inputs/'sources.zip',sources,protocol['sources'])
    sys.path.insert(0,str(sources))
    import run
    outputs=Path.cwd()/'results';outputs.mkdir(exist_ok=True)
    if phase=='fit':
        assert not (root/'EVALUATION_LAW.private.json').exists()
        run.fit(root);seal=run.load(root/'CANDIDATES_SEALED.json')
        receipt={'completed':True,'phase':phase,'seal':identity((root/'CANDIDATES_SEALED.json').read_bytes()),'selected':seal['selected'],'runtime':seal['runtime']}
        name='fit'
    else:
        run.evaluate(root,request['seal_sha256']);run.checked(root)
        specification=importlib.util.spec_from_file_location('ls159_bootstrap',sources/'statistics.py')
        statistics=importlib.util.module_from_spec(specification);specification.loader.exec_module(statistics);statistics.main(root)
        receipt={'completed':True,'phase':phase,'seal_sha256':request['seal_sha256'],'runtime':run.load(root/'CANDIDATES_SEALED.json')['runtime']}
        name='test'
    receipt['bundle']=bundle(root,outputs/('ls159_'+name+'_bundle.zip'))
    receipt['source_entry']=identity(Path(__file__).read_bytes())
    receipt['wrapper_CPU_seconds']=time.process_time()-cpu;receipt['wrapper_wall_seconds']=time.monotonic()-started
    run.save(outputs/('ls159_'+name+'_receipt.json'),receipt)
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':main()
