"""Freeze a compact self-contained source for the existing Colab router."""
import argparse,base64,hashlib,io,json,pathlib,zipfile

parser=argparse.ArgumentParser()
parser.add_argument('--source',type=pathlib.Path,required=True)
parser.add_argument('--commit',required=True)
parser.add_argument('--output',type=pathlib.Path,required=True)
args=parser.parse_args()
names=['dual_risk.py','study_metrics.py','run_archived_study.py','INPUT_MANIFEST.json',
       'PROTOCOL.json','inputs/INPUTS.npz']
files={name:(args.source/name).read_bytes() for name in names}
metadata={name:{'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)} for name,raw in files.items()}
blob=io.BytesIO()
with zipfile.ZipFile(blob,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for name,raw in sorted(files.items()):
  info=zipfile.ZipInfo(name,date_time=(2026,12,21,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
  z.writestr(info,raw)
payload=base64.b64encode(blob.getvalue()).decode('ascii')
template='''import base64,hashlib,io,json,os,pathlib,platform,shutil,subprocess,sys,time,zipfile
SOURCE_COMMIT=__COMMIT__
FILES=__FILES__
PAYLOAD=__PAYLOAD__
started=time.perf_counter()
root=pathlib.Path.cwd()
frozen=root/'frozen'
frozen.mkdir(exist_ok=False)
raw=base64.b64decode(PAYLOAD,validate=True)
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    if sorted(archive.namelist())!=sorted(FILES):
        raise ValueError('frozen source inventory mismatch')
    for name,expected in FILES.items():
        data=archive.read(name)
        if len(data)!=expected['bytes'] or hashlib.sha256(data).hexdigest()!=expected['sha256']:
            raise ValueError('frozen source identity mismatch: '+name)
        dest=frozen/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
env=os.environ.copy()
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    env[name]='1'
env['PYTHONDONTWRITEBYTECODE']='1'
command=[sys.executable,'-B','run_archived_study.py','--input-dir','inputs','--manifest','INPUT_MANIFEST.json','--output','colab_run_v1']
with (root/'SCIENCE_STDOUT.txt').open('wb') as out,(root/'SCIENCE_STDERR.txt').open('wb') as err:
    result=subprocess.run(command,cwd=frozen,env=env,stdout=out,stderr=err,timeout=540,check=False)
outputs={}
if result.returncode==0:
    for name in ('RESULTS.json','CANDIDATES.npz'):
        source=frozen/'colab_run_v1'/name
        data=source.read_bytes()
        (root/name).write_bytes(data)
        outputs[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
import numpy,scipy
receipt={'schema':'hepta.pft.colab-dual-risk-task.v1','source_commit':SOURCE_COMMIT,
    'frozen_source':FILES,'returncode':result.returncode,'python':sys.version,
    'numpy':numpy.__version__,'scipy':scipy.__version__,'platform':platform.platform(),
    'machine':platform.machine(),'workload_seconds':time.perf_counter()-started,
    'outputs':outputs,'model_calls':0,'backprop_calls':0,'new_gpu_training':False}
for name in ('SCIENCE_STDOUT.txt','SCIENCE_STDERR.txt'):
    data=(root/name).read_bytes()
    receipt['outputs'][name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
(root/'TASK_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\\n')
print(json.dumps(receipt,sort_keys=True))
raise SystemExit(result.returncode)
'''
source=template.replace('__COMMIT__',repr(args.commit)).replace('__FILES__',repr(metadata)).replace('__PAYLOAD__',repr(payload))
raw_source=source.encode('utf-8')
if len(raw_source)>262144: raise ValueError('source exceeds installed Colab router byte limit')
compile(source,str(args.output),'exec')
args.output.write_bytes(raw_source)
receipt={'source_commit':args.commit,'runner_bytes':len(raw_source),'runner_sha256':hashlib.sha256(raw_source).hexdigest(),
         'files':metadata,'packed_bytes':len(blob.getvalue()),'artifacts':['RESULTS.json','CANDIDATES.npz','TASK_RECEIPT.json','SCIENCE_STDOUT.txt','SCIENCE_STDERR.txt']}
args.output.with_suffix('.manifest.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps({'runner_bytes':receipt['runner_bytes'],'runner_sha256':receipt['runner_sha256'],'packed_bytes':receipt['packed_bytes']}))
