"""Prepare next private packet from already collected, verified scientific outputs."""
import argparse,hashlib,json,os,shutil,zipfile
from pathlib import Path
B=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['select','materialize','evaluate']);parser.add_argument('--core',type=Path,required=True);parser.add_argument('--checkpoints',type=Path,required=True);parser.add_argument('--receipt',type=Path,required=True);args=parser.parse_args()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(path,value):
    with path.open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
receipt=json.loads(args.receipt.read_text());prior={'select':'programs','materialize':'select','evaluate':'materialize'}[args.phase]
assert receipt['completed'] is True and receipt['phase']==prior
assert pin(args.core.read_bytes())==receipt['core_bundle'] and pin(args.checkpoints.read_bytes())==receipt['checkpoint_bundle']
source=B/'cloud_bias3_v5_programs';protocol=(source/'PROTOCOL.json').read_bytes();p=json.loads(protocol)
assert receipt['source_entry']==pin((source/'cloud_entry.py').read_bytes())
with zipfile.ZipFile(args.core) as archive:
    assert archive.read('PROTOCOL.json')==protocol
    linked='PROGRAMS_COMPLETE.json' if args.phase=='select' else 'CANDIDATES_SEALED.json' if args.phase=='materialize' else 'FULL_MATERIALIZATION.json'
    identity=pin(archive.read(linked));field={'select':'program_receipt','materialize':'seal','evaluate':'materialization'}[args.phase]
    assert identity==receipt[field]
    if args.phase=='evaluate':assert pin(archive.read('CANDIDATES_SEALED.json'))['sha256']==receipt['seal_sha256']
O=B/('cloud_bias3_v5_'+args.phase);O.mkdir(mode=0o700,exist_ok=False)
for name in ['sources.zip','cloud_entry.py']:shutil.copyfile(source/name,O/name)
shutil.copyfile(args.core,O/'input_core.zip');shutil.copyfile(args.checkpoints,O/'input_checkpoints.zip')
request={'schema':'hepta-bias3-v5-cloud-request','phase':args.phase,'protocol':pin(protocol),'bundles':[{'name':name,**pin((O/name).read_bytes())} for name in ['input_core.zip','input_checkpoints.zip']]}
request[{'select':'programs_sha256','materialize':'seal_sha256','evaluate':'materialization_sha256'}[args.phase]]=identity['sha256']
if args.phase=='evaluate':request['seal_sha256']=receipt['seal_sha256']
names=['sources.zip','input_core.zip','input_checkpoints.zip','REQUEST.json']
if args.phase=='materialize':
    original=Path('/workspace/scratch/4ee13ef21c5c/ci/research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz');assert pin(original.read_bytes())==p['checkpoint']
    shutil.copyfile(original,O/'ORIGINAL_CHECKPOINT.private.json.gz');names.append('ORIGINAL_CHECKPOINT.private.json.gz')
write(O/'REQUEST.json',request)
remote='/home/qian-qi/hepta-wsp-e044-bias3-v5/'+args.phase;request_id='wsp-e044-bias3-'+args.phase+'-v5-r1'
files=[{'name':name,'path':remote+'/'+name,**pin((O/name).read_bytes())} for name in names]
assert len(files)<=16 and all(0<x['bytes']<=4<<20 for x in files) and sum(x['bytes'] for x in files)<=8<<20
write(O/'private-inputs.json',{'schema':'hepta-private-input-manifest-v1','owning_task':request_id,'is_private':True,'license_name':'LicenseRef-User-Authorized-Private-Research','total_bytes':sum(x['bytes'] for x in files),'files':files})
write(O/'UPLOAD_IDENTITIES.json',{'remote_directory':remote,'request_id':request_id,'files':{f.name:pin(f.read_bytes()) for f in sorted(O.iterdir()) if f.is_file()},'artifacts':[f'results/bias3_{args.phase}_{tail}' for tail in ['core.zip','checkpoints.zip','receipt.json']],'science_runs_created':0})
for f in O.iterdir():os.chmod(f,0o600)
print(json.dumps({'packet':str(O),'request_id':request_id,'input_bytes':sum(x['bytes'] for x in files)}))
