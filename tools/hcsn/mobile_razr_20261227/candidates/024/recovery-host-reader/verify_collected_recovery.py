#!/usr/bin/env python3
"""HOST-only replay of original 024 recovery verifiers against root's collected bytes."""
from pathlib import Path
import argparse,hashlib,json,re,stat,subprocess,sys
R=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
D=R/'mobi048-recovery024-host-replay-r2'
APK='56b40c184cb397961fa8bc7400fd8ab257d6a973786dec3ab44b1a657d8cf14b'
JAR_SHA='745102c656071689ee2004f419e7e50b3183cfcffdbfe7a0ec20051110bdbc8a'
COLLECTOR_SHA='2d162b536aa39c3a2249dc1036fa7ad3c64bd44cf35d272df72eeb32550385a1'
def need(ok,why):
 if not ok:raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(p,maximum=16777216):
 p=Path(p);a=p.lstat()
 need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=maximum,'canonical bounded file required')
 b=p.read_bytes();z=p.lstat()
 need(len(b)==a.st_size and all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'input changed while read')
 return b
def ref(p):
 b=read(p);return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def checked(v):
 b=read(v['path']);need(len(b)==v['bytes'] and sha(b)==v['sha256'],'pin changed: '+v['path']);return b
def decode(raw):
 def pairs(rows):
  out={}
  for k,v in rows:need(k not in out,'duplicate JSON key');out[k]=v
  return out
 return json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,parse_constant=lambda _:need(False,'nonfinite JSON'))
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--collection-result',type=Path,required=True);ap.add_argument('--collection-result-sha256',required=True)
 ap.add_argument('--tool-binding-sha256',required=True);ap.add_argument('--out',type=Path,required=True)
 a=ap.parse_args()
 need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
 need(a.out.parent==D and not a.out.exists() and re.fullmatch('replay-r[1-9][0-9]*',a.out.name),'fresh isolated replay output')
 toolraw=read(D/'TOOL-BINDING.json');need(sha(toolraw)==a.tool_binding_sha256,'tool binding changed');tool=decode(toolraw)
 need(tool['compiled'] is True and tool['phone_operations']==0,'qualified host reader required')
 need(tool['runner']==ref(Path(__file__).resolve()),'exact runner source required')
 for key in ('source','production_jar','collector','java'):checked(tool[key])
 need(tool['production_jar']['sha256']==JAR_SHA and tool['collector']['sha256']==COLLECTOR_SHA,'exact production and collector required')
 for v in tool['compiled_classes']:checked(v)
 raw=read(a.collection_result,2097152)
 need(a.collection_result.parent.parent==R and sha(raw)==a.collection_result_sha256,'exact root collection result required')
 col=decode(raw);base=a.collection_result.parent
 need(col.get('schema')=='hepta.mobi048.original-recovery-collection.v1' and col.get('passed') is True
      and col.get('installed_apk_sha256')==APK and col.get('current_sidecars_and_pending_barriers_absent') is True,
      'actual completed original collection required')
 for k in ('phone_writes','phone_inputs','activity_launches'):need(type(col.get(k)) is int and col[k]==0,'read-only root collection required')
 tx=col.get('recovery_transaction_id');idle=col.get('idle')
 need(type(tx) is str and re.fullmatch('[0-9a-f]{32}',tx) and type(idle) is dict
      and idle.get('recovery_transaction_id')==tx and type(idle.get('app_uid')) is int and idle['app_uid']==10481,'exact idle transaction')
 active='files/mobi048-app-session.json';prefix='files/mobi048-acknowledgements/'+tx+'/'
 side={ 'files/mobi048-app-interrupted.json':'control-session.interrupted.json',
        active+'.bak':'control-session.json.bak',active+'.new':'control-session.json.new'}
 rows=col.get('records');need(type(rows) is list and 5<=len(rows)<=36,'complete bounded collection records')
 seen=set();records=[];missing=[];archive=[];pins=[]
 for row in rows:
  name=row.get('relative_path');need(type(name) is str and name not in seen,'duplicate record path');seen.add(name)
  if name in side:
   need(row.get('missing') is True and 'original' not in row,'explicit observed sidecar absence')
   missing.append(side[name]);continue
  need(row.get('missing') is False and type(row.get('original')) is dict,'observed present record required')
  p=Path(row['original']['path']);need(p.parent==base,'record outside original collection')
  b=checked(row['original']);pins.append(row['original'])
  need(len(b)==row.get('bytes') and sha(b)==row.get('sha256'),'original remote bytes binding')
  if name==active:
   need(p.name=='mobi048-app-session.json' and decode(b)==idle,'exact collected active bytes')
   logical='control-session.json'
  else:
   need(name.startswith(prefix),'unrelated record in collection')
   file=name[len(prefix):];need(re.fullmatch(r'(?:[A-Z-]+\.(?:record|json)|original-[0-9]{3}\.bin)',file) and p.name==file,'archive file identity')
   logical='session-acknowledgements/'+tx+'/'+file;archive.append(file)
  records.append(dict(row['original'],logical_name=logical))
 need(set(side)<=seen and active in seen and len(missing)==3 and len(archive)==len(set(archive)) and 1<=len(archive)<=32,'complete observed inventory')
 need(all(n in archive for n in ('PREPARE.record','ACK.record','QUIESCENCE.record','FINAL-QUIESCENCE.record','BARRIER.record','NEW-IDLE.json','COMMIT.record','READY.record','HISTORICAL.json')),'required original archive files')
 inp={'schema':'hepta024.readonly-original-recovery-replay-input.v1','transaction_id':tx,'uid':idle['app_uid'],
      'production_jar':tool['production_jar']['path'],'records':records,'observed_absent':missing,
      'archive_file_count':len(archive),'complete_archive_inventory_observed':True,'pending_barrier_absence_observed':True,
      'observed_inventory_source':ref(a.collection_result),'collector_source':tool['collector']}
 a.out.mkdir(mode=0o700);save(a.out/'INPUT.json',inp)
 argv=[tool['java']['path'],'-cp',str(D/'classes')+':'+tool['production_jar']['path'],
       'org.trillionnium.hepta.local.Mobi048ActualArchiveReplay',str(a.out/'INPUT.json')]
 save(a.out/'ARGV.json',argv)
 p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=45)
 with (a.out/'native-replay.stdout').open('xb') as f:f.write(p.stdout)
 with (a.out/'native-replay.stderr').open('xb') as f:f.write(p.stderr)
 need(p.returncode==0,'original production verifier refused: '+p.stderr.decode('utf-8','replace')[-2048:])
 v=decode(p.stdout);need(v.get('pass') is True and v.get('old_native_cleanup')=='unknown','native verification did not pass')
 need(ref(a.collection_result)['sha256']==a.collection_result_sha256,'collection result changed')
 for item in pins:checked(item)
 for item in tool['compiled_classes']:checked(item)
 result={'schema':'hepta024.original-recovery-host-replay.v1','passed':True,'production_jar':tool['production_jar'],
   'tool_binding':ref(D/'TOOL-BINDING.json'),'collection_result':ref(a.collection_result),'native_verification':v,
   'phone_operations':0,'inputs_rewritten':False,'historical_native_cleanup':'unknown',
   'live_current_process_absence_claimed':False,'scope':'Original production archive/READY/quiescence and idle predicates over exact previously observed bytes.',
   'input':ref(a.out/'INPUT.json'),'stdout':ref(a.out/'native-replay.stdout'),'stderr':ref(a.out/'native-replay.stderr')}
 save(a.out/'RESULT.json',result)
 print(json.dumps({'passed':True,'result':ref(a.out/'RESULT.json'),'native_verification':v},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
