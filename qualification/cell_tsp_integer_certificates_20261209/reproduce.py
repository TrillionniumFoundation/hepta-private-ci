from pathlib import Path
import gzip,json,os,shutil,subprocess,sys,tempfile
src=Path(__file__).resolve().parent
origin=src.parent/'cell_discrete_tsp_editor_20261209'
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp);d=base/'study';d.mkdir();archive=base/'rog-confirmation-v1';archive.mkdir()
    shutil.copyfile(origin/'independent.py',base/'independent.py')
    shutil.copyfile(origin/'tsp-confirmation.json.gz',archive/'tsp-confirmation.json.gz')
    for name in ('one_tree.cpp','certify.py','PLAN.json'):shutil.copyfile(src/name,d/name)
    subprocess.run(['g++','-O2','-fPIC','-shared','-std=c++17','-Wall','-Wextra','-Werror','one_tree.cpp','-o','one_tree.so'],cwd=d,check=True,env=dict(os.environ,TMPDIR=tmp))
    subprocess.run([sys.executable,'certify.py'],cwd=d,check=True)
    old,new=(json.loads(gzip.decompress((p/'CERTIFICATES.json.gz').read_bytes())) for p in (src,d))
    for doc in (old,new):
        del doc['wall_seconds'];del doc['cpu_seconds']
    assert old==new
    print('All individual primal and dual certificates reproduced.')
