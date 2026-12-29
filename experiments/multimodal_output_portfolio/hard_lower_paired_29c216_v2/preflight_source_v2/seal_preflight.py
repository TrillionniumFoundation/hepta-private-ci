"""Freeze source/metadata only. This program never imports or executes the probe."""
from pathlib import Path
import ast
import hashlib
import json
import os
import zipfile

ROOT=Path(__file__).resolve().parent
CANONICAL=Path('/workspace/scratch/29c21622cfa1/ndu_hard_lower_preflight_v2')
PAIRED=Path('/workspace/scratch/29c21622cfa1/ndu_hard_lower_paired_runner_v2')
PAIRED_SHA='aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def sync(path):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def keep(path,raw):
 with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 sync(path.parent)
 if path.read_bytes()!=raw:raise OSError('Full source artifact readback')
 return pin(raw)
def save(name,value):return keep(ROOT/name,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())


def main():
 if (ROOT/'SOURCE_MANIFEST.json').exists():raise ValueError('No repeat freezing')
 pm=(PAIRED/'SOURCE_MANIFEST.json').read_bytes()
 if pin(pm)['sha256']!=PAIRED_SHA:raise ValueError('Paired V2 identity')
 plan=json.loads((ROOT/'metadata/ROG_DEPENDENCY_PLAN.json').read_bytes())
 rows=plan['required_original_files']
 if len(rows)!=27 or len({x['path'] for x in rows})!=27 or sum(x['bytes'] for x in rows)!=38656506:
  raise ValueError('Exact27 metadata-only old originals')
 exports=[x for x in rows if x['role']=='old_exposed_export_operator_preparation_IO']
 if len(exports)!=3 or sum(x['bytes'] for x in exports)!=777899:raise ValueError('Explicit old-export hash IO')
 if plan['paired_source_manifest_sha256']!=PAIRED_SHA or plan['paired_source_members_including_manifest']!=187 or plan['paired_AST_compile_only_files']!=93:
  raise ValueError('Correct V2 source/membership/AST identity')
 if (ROOT/'evidence/paired/SOURCE_MANIFEST.json').read_bytes()!=pm:raise ValueError('Exact paired source manifest copy')
 source=json.loads(pm)['files']
 for row in json.loads((ROOT/'metadata/SOURCE_EVIDENCE_IDENTITIES.json').read_bytes())['files']:
  raw=(ROOT/row['copy']).read_bytes()
  if pin(raw)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Copied source original')
  if Path(row['source']).read_bytes()!=raw:raise ValueError('Original cached source changed during preparation')
 for row in plan['incoming']:
  actual=(PAIRED/('SOURCE_ONLY.zip' if row['role']=='source_archive' else 'executor/prepare_install.py')).read_bytes()
  if pin(actual)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Exact incoming source/installer')
 parsed=[]
 for p in sorted(ROOT.rglob('*.py')):
  name=p.relative_to(ROOT).as_posix();raw=p.read_bytes();tree=ast.parse(raw,filename=name)
  compile(tree,name,'exec',dont_inherit=True);parsed.append({'name':name,**pin(raw),'AST_compile_only':True})
 probe=ast.parse((ROOT/'source/probe_readonly.py').read_bytes())
 imported=[]
 for node in ast.walk(probe):
  if isinstance(node,ast.Import):imported.extend(a.name for a in node.names)
  if isinstance(node,ast.ImportFrom):imported.append(node.module)
 allowed={'pathlib','argparse','hashlib','io','json','os','platform','resource','shutil','signal','stat','sys','time','traceback','zipfile'}
 if not set(imported)<=allowed:raise ValueError('Probe must remain stdlib only without subprocess')
 save('STATIC_CHECK.json',{'schema':'ndu.mm4.hard-lower.preflight-static.v2',
  'AST_compile_only':parsed,'probe_imports':imported,'required_old_files':27,'required_old_bytes':38656506,
  'old_exposed_export_IO_explicit':True,'paired_source_manifest_sha256':PAIRED_SHA,
  'paired_members':187,'paired_AST':93,'all_copied_evidence_originals_equal':True,
  'original_ROG_paths_opened':0,'probe_function_calls':0,'candidate_or_scientific_calls':0,
  'new_resource_discovery_or_H_Git_calls':0,'actual_preflight_result':None})
 payloads={p.relative_to(ROOT).as_posix():pin(p.read_bytes()) for p in sorted(ROOT.rglob('*')) if p.is_file()}
 if len(payloads)>256 or sum(x['bytes'] for x in payloads.values())>8<<20:raise ValueError('Source cap')
 mp=save('SOURCE_MANIFEST.json',{'schema':'ndu.mm4.hard-lower.readonly-preflight.source.v2',
  'state':'SOURCE_ONLY_NOT_EXECUTED','paired_source_manifest_sha256':PAIRED_SHA,'files':payloads})
 members=dict(payloads);members['SOURCE_MANIFEST.json']=mp
 zp=ROOT/'SOURCE_ONLY.zip'
 with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name in sorted(members):
   info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.external_attr=0o100444<<16;info.compress_type=zipfile.ZIP_DEFLATED
   z.writestr(info,(ROOT/name).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
 with zp.open('rb') as f:os.fsync(f.fileno())
 sync(ROOT)
 with zipfile.ZipFile(zp) as z:
  if z.namelist()!=sorted(members):raise ValueError('Full source ZIP inventory')
  for name,wanted in members.items():
   if pin(z.read(name))!=wanted:raise ValueError('Full source ZIP CRC/EOF/SHA')
 archive=pin(zp.read_bytes())
 persistent=CANONICAL.parent/'ndu_hard_lower_preflight_v2_SOURCE_ONLY.original.zip';keep(persistent,zp.read_bytes())
 handoff={'schema':'ndu.mm4.hard-lower.preflight-handoff.v2','state':'FROZEN_SOURCE_ONLY_NOT_EXECUTED',
  'canonical_root':str(CANONICAL),'physical_root':str(ROOT),'paired_source_manifest_sha256':PAIRED_SHA,
  'source_manifest':mp,'source_payloads':len(payloads),'archive_members':len(members),
  'archive':{'path':str(CANONICAL/'SOURCE_ONLY.zip'),**archive},'persistent_archive':{'path':str(persistent),**archive},
  'probe':'source/probe_readonly.py','probe_pin':payloads['source/probe_readonly.py'],
  'dependency_plan':payloads['metadata/ROG_DEPENDENCY_PLAN.json'],'CLI_history':payloads['metadata/CLI_DISCOVERY_AND_HISTORY.json'],
  'paired_source_install_proposal':payloads['templates/PAIRED_SOURCE_INSTALL.proposed.json'],
  'source_AST_compile_only':len(parsed),'author_probe_candidate_H_Git_calls':0,
  'required_ROG_original_files':27,'required_ROG_original_bytes':38656506,'old_exposed_export_files':3,'old_exposed_export_bytes':777899,
  'science_authorization':False,'actual_remote_availability':'UNKNOWN_NOT_PROBED',
  'paired_V1_status':'HOLD original retained; V2 independent revision must be reviewed',
  'new_cloud_discovery':'NOT_EXECUTED; exact supported evaluate commands and original failures retained',
  'resource_caps':plan['probe_resources'],'fixed_paired_cloud_profiles_admitted':False,
  'remaining':['root source review','root create-only preflight upload','root explicit chosen read-only normal','complete actual control/INDEX readback','separate paired V2 science admission']}
 hp=save('HANDOFF.json',handoff)
 keep(CANONICAL.parent/'ndu_hard_lower_preflight_v2_HANDOFF.original.json',(ROOT/'HANDOFF.json').read_bytes())
 for name in members:(ROOT/name).chmod(0o444)
 print(json.dumps({'manifest':mp,'handoff':hp,'archive':archive,'payloads':len(payloads),'AST':len(parsed),'probe_runs':0},sort_keys=True))


if __name__=='__main__':main()
