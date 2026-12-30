"""Train an entirely different cohort after fixing the diagnosis and repair program."""
from pathlib import Path as P
import os,sys,json,hashlib
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
D=P(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'lit_extension'))
import transfer as tr
assert hashlib.sha256((D/'plan/solve.py').read_bytes()).hexdigest()=='21462158c3451c9222974c3d33465bbb1a73ca424aaa397794652ba43c3b6566'
tr.SEEDS=(7007,8008,9009)
tr.TARGETS={'mnist':(1,9),'fashion':(0,1,4)}
if __name__=='__main__':
    root=D.parent/'lit_data'
    tr.verify(root)
    models=D/'new_models';models.mkdir(exist_ok=True)
    result=D/'new';result.mkdir(exist_ok=True)
    tr.select(root,models,result)
