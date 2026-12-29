"""Actual normal+two complete archives gate for new7 G/R, without replay."""
from pathlib import Path
from new7_common import *
from pp_io import normal
from mm4_archive import verify_archive
from n7_artifacts import argument,require_success_archive
def admit(binding,stage,sha,reg):
 if type(binding) is not dict or set(binding)!={'root','job_id','normal_originals','result','receipt','science_archive','control_archive'}:
  raise ValueError('Complete new7 normal and archive binding')
 root=ROOT/STAGES[stage]['output']
 if binding['root']!=str(root):raise ValueError('Exact original stage output')
 n=normal(binding['normal_originals'],expected_job=binding['job_id'],expected_key=STAGES[stage]['key'])
 request=n['request'];args=request['args']
 if (request['host']!='rog' or request['executable']!='/usr/bin/python3.14'
     or args[:3]!=['-I','-B',str(SOURCE/'run_new7.py')]
     or argument(args,'--stage')!=stage or argument(args,'--source-sha')!=sha
     or argument(args,'--output')!=str(root)):
  raise ValueError('Exact frozen normal source, host and once key')
 paths={'result':root/'science/RESULT.json','receipt':root/'ARTIFACT_RECEIPT.json',
  'science_archive':root/'science.original.zip','control_archive':root/'control.original.zip'}
 for k,p in paths.items():
  cap=STAGES[stage]['archive_bytes'] if k=='science_archive' else 64<<20 if k=='control_archive' else 16<<20
  if binding[k]['path']!=str(p) or record(p,cap)!={x:binding[k][x] for x in ('bytes','sha256')}:
   raise ValueError('Original complete artifact identity '+k)
 receipt=parse(external(binding['receipt'],16<<20))
 if (receipt['schema']!='ndu.new7.actual-artifact-receipt.v1' or receipt['passed'] is not True
     or receipt['stage']!=stage or receipt['source_manifest_sha256']!=sha or receipt['error'] is not None
     or receipt['finalization_errors']):
  raise ValueError('Actual successful whole-stage receipt')
 for k,folder,cap in [('science_archive','science',STAGES[stage]['archive_bytes']),('control_archive','control',64<<20)]:
  ar=require_success_archive(receipt[k])
  if ar['archive_record']!={x:binding[k][x] for x in ('bytes','sha256')}:
   raise ValueError('Receipt archive mismatch')
  verify_archive(root/folder,root/(folder+'.original.zip'),ar['archive_record'],cap)
 current=source_state(sha)
 if parse(read(root/'control/SOURCE_STATE_AFTER.json',1<<20))!={'source_manifest_sha256':sha,'state':current,'unchanged':True}:
  raise ValueError('Both whole source closures unchanged')
 if manifest(root/'control/source','SOURCE_MANIFEST.json',sha)!=current['own']:
  raise ValueError('Complete copied consumer source')
 process=parse(read(root/'science/PROCESS.json',1<<20))
 if process['passed'] is not True or process['error'] is not None or process['finalization_errors']:
  raise ValueError('Actual normal scientific process')
 pubraw=read(root/'control/PUBLICATION.original.json',1<<20);inpraw=read(root/'control/INPUT_BINDING.original.json',1<<20)
 if argument(args,'--publication-sha')!=identity(pubraw)['sha256'] or argument(args,'--input-sha')!=identity(inpraw)['sha256']:
  raise ValueError('Original normal exact immutable inputs')
 inp=parse(inpraw);pub=parse(pubraw)
 if (pub['stage']!=stage or pub['source_manifest_sha256']!=sha or pub['authorize_once']!=STAGES[stage]['key']
     or inp['stage']!=stage or inp['source_manifest_sha256']!=sha or inp['registration_identity']!=digest(reg)):
  raise ValueError('Original immutable candidate and stage')
 value=parse(external(binding['result'],16<<20))
 if (value['schema']!='ndu.new7.actual-stage-result.v1' or value['passed'] is not True
     or value['source_manifest_sha256']!=sha or value['stage']!=stage
     or value['registration_identity']!=digest(reg)):
  raise ValueError('Complete actual stage result')
 return value['study'],{'normal':n,'source_manifest_sha256':sha,'stage':stage,
  'binding':binding,'both_archives_complete':True,'T_access_permitted':False}
