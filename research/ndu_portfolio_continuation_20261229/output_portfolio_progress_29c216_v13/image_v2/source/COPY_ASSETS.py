"""Metadata-only exact copy from the already prepared cloud-v2 input originals.
No old object is changed. No model, scheduler, provider, or cloud call is made.
The old cloud approval is evidence only, not approval for the new ROG run.
"""
import argparse,io,os,stat,sys,traceback,zipfile
from pathlib import Path
import nir_contract as C
import nir_io as I
DONOR=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-natural-image-two-action-colab-29c21622-v2/prepared_inputs/files')
PINS={
 'IMAGE_PRIVATE.part00':{'bytes':3145728,'sha256':'8243a92bdcdf525b3073a784a217dac8f1ecb7fc9266bd59082ac5e5a82c21bd'},
 'IMAGE_PRIVATE.part01':{'bytes':1790122,'sha256':'5b52324e5b7cf09e1e57d394cebd5f41e7774840c48fba4478101a525f54b9e8'},
 'IMAGE_PUBLIC.zip':{'bytes':48668,'sha256':'48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a'},
 'CARRIER_SOURCE.zip':{'bytes':407353,'sha256':'f99e9aa7f2b687f8c9c62194087c6b0e79cbbd6b25252f41a579f10f6097b6a3'},
 'ROOT_PLAN.json':{'bytes':2196,'sha256':'55f264415cf2a3166b0dc06e1537ab1e6b08594669c68690ed3a3bb62737e704'}}
DONOR_MF='ae7b03e13d71273ccf0ed20f0fc15a8c039f5f6485c37e3dcead5e0dfd01f66d'
LIMITS=dict(work_seconds=60,close_seconds=15,absolute_seconds=75,cpu_soft=30,cpu_hard=45,
 address_space_bytes=256<<20,file_bytes=8<<20,output_bytes=8<<20,names=24,archive_bytes=12<<20)

def directory():
 I.safe_parents(DONOR/'dummy');s=DONOR.lstat()
 I.require(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,'Owned donor directory')
 I.require(set(os.listdir(DONOR))==set(PINS),'Exact five canonical donor originals')
 return I.token(s)

def main():
 clock=I.Clock(LIMITS);writer=None;failure=None;passed=False
 try:
  clock.setup()
  p=argparse.ArgumentParser();p.add_argument('--manifest-sha256',required=True);p.add_argument('--source-zip-sha256',required=True);a=p.parse_args()
  source=Path(__file__).resolve().parent;I.require(source==C.SOURCE,'New local namespace')
  before=I.source_snapshot(source,a.manifest_sha256)
  sz,zm=I.read(C.TASK_ROOT/'SOURCE_ORIGINALS.zip',C.SOURCE_MAX+65536)
  I.require(zm['sha256']==a.source_zip_sha256,'Whole new source ZIP')
  with zipfile.ZipFile(io.BytesIO(sz)) as z:
   rows={r['relative']:r for r in before['members']}
   I.require(len(z.namelist())==len(rows) and set(z.namelist())==set(rows),'Exact new source archive')
   for n,r in rows.items():I.require(I.exact(I.pin(z.read(n)),{k:r[k] for k in ('bytes','sha256')}),'Complete new source member')
  dt=directory();bodies={};tokens={}
  for n,pin in PINS.items():
   b,m=I.read(DONOR/n,4<<20,pin)
   I.require(m['token'][3]==os.geteuid() and stat.S_IMODE(m['token'][2])==0o600,'Private single-link donor')
   bodies[n]=b;tokens[n]=m
  I.require(directory()==dt,'Stable donor preflight')
  with zipfile.ZipFile(io.BytesIO(bodies['CARRIER_SOURCE.zip'])) as z:
   m=z.read('SOURCE_MANIFEST.json');I.require(I.sha(m)==DONOR_MF,'Exact donor source MF')
   rows=I.parse(m)['files'];expected={r['path']:r for r in rows}
   I.require(len(z.namelist())==len(rows)+1 and set(z.namelist())==set(expected)|{'SOURCE_MANIFEST.json'},'Donor source closure')
   for n,r in expected.items():I.require(I.exact(I.pin(z.read(n)),{k:r[k] for k in ('bytes','sha256')}),'Donor source complete SHA/CRC')
  private=bodies['IMAGE_PRIVATE.part00']+bodies['IMAGE_PRIVATE.part01'];public=bodies['IMAGE_PUBLIC.zip']
  for kind,b in (('private',private),('public',public)):
   I.require(I.exact(I.pin(b),{k:C.ARCHIVES[kind][k] for k in ('bytes','sha256')}),'Whole original asset')
   I.zip_members(b,I.parse((source/'inputs'/(kind.upper()+'_MEMBERS.json')).read_bytes()))
  writer=I.Writer(C.TASK_ROOT/'asset_inputs',LIMITS)
  writer.json('SOURCE_BEFORE.json',before);writer.json('DONOR_BEFORE.json',dict(directory=dt,files=tokens))
  writer.put('ORIGIN_ROOT_PLAN.original.json',bodies['ROOT_PLAN.json'])
  writer.put('ORIGIN_CARRIER_SOURCE.zip',bodies['CARRIER_SOURCE.zip'])
  writer.put('private.zip',private);writer.put('public.zip',public)
  for n,m in tokens.items():I.require(I.exact(I.read(DONOR/n,4<<20)[1],m),'Donor full generation unchanged')
  I.require(directory()==dt,'Donor namespace unchanged')
  after=I.source_snapshot(source,a.manifest_sha256);I.require(I.exact(before,after),'New installed source unchanged')
  writer.json('SOURCE_AFTER.json',after)
  writer.json('RESULT.json',dict(schema=C.SCHEMA+'.asset-materialization',passed=True,
   source_manifest_sha256=a.manifest_sha256,donor_manifest_sha256=DONOR_MF,
   assets={k:writer.files[k+'.zip'] for k in ('private','public')},donor_approval_reused=False,
   model_calls=0,project_functions_executed=0,provider_operations=0,donor_objects_changed=0,reservation_refunds=0))
  passed=True
 except BaseException as exc:
  clock.close();failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
  if writer is not None:
   try:writer.json('FAILURE.json',failure)
   except BaseException as e:sys.stderr.write('RETENTION_FAILURE '+repr(e)+'\n')
  sys.stderr.write(failure['traceback'])
 finally:
  clock.close()
  if writer is not None:
   try:
    report=writer.finish(passed,dict(role='metadata_asset_copy',passed=passed,clock=clock.record(),failure=failure))
    print(I.jb(dict(passed=passed,archive=report['archive'])).decode(),end='',flush=True)
   except BaseException:passed=False;sys.stderr.write(traceback.format_exc())
 return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
