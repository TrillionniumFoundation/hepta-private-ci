"""Post-hoc independent raw-quality checker for one frozen saved pairing run.
Written after seeing results. No frozen scorer/codec/model imports, no resampling.
Checks admitted fixed formats, not complete independent codec conformance.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import traceback
import wave
import zipfile
import zlib

BASE=Path('/home/qian-qi/.local/state/hepta-output-portfolio-54bd')
PATHS={
 'pairing':BASE/'content_pairing_actual_first_v4/PAIRING_ORIGINALS.private.zip',
 'science':BASE/'natural_proposal_capability_train_v1/originals/precollect/proposal_capability_results.original.zip'}
PINS={
 'pairing':{'bytes':1904264,'sha256':'f89af8fc123ebc9154077e53c55b7492c13a743d72357f29206b3cee324e7104'},
 'science':{'bytes':47396463,'sha256':'e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f'}}
LABELS=('initial','head8','head32','joint1','joint2')
STEMS=('initial','supervised_08','supervised_32','joint_01','joint_02')
MODES=('text','image','audio','video')
FIELDS=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
FORBIDDEN={'numpy','scipy','torch','mpmath','pairing_inputs','pairing_scores','run_content_pairing',
 'audit_codec','audit_bank','audit_bundle','neural_media_model','neural_media_codecs','proposal_worker'}
CAP=32*1024**2

def require(value,message):
 if not value:raise ValueError(message)
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canon(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode('ascii')
def parse(raw):
 def pairs(items):
  out={}
  for key,value in items:
   require(key not in out,'Duplicate JSON key');out[key]=value
  return out
 def bad(value):raise ValueError('Nonfinite JSON constant')
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def rat(value):
 require(type(value) is list and len(value)==2 and all(type(v) is str for v in value),'Canonical rational shape')
 n,d=map(int,value);require(d>0 and [str(n),str(d)]==value,'Canonical rational integers')
 q=Fraction(n,d);require([str(q.numerator),str(q.denominator)]==value,'Reduced rational')
 return q
def pair(q):return [str(q.numerator),str(q.denominator)]
def stamp(path):
 info=path.lstat();return [getattr(info,field) for field in FIELDS]
def raw_file(path,cap):
 before=stamp(path);require(path.resolve()==path and stat.S_ISREG(before[2]) and before[3]==1 and before[4]<=cap,'Canonical bounded single-link file')
 with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
  raw=stream.read(cap+1);require(len(raw)==before[4] and [getattr(os.fstat(stream.fileno()),k) for k in FIELDS]==before,'Complete stable file read')
 require(stamp(path)==before,'Stable original path');return raw,before

class Archive:
 def __init__(self,role):
  self.path=PATHS[role];self.before=stamp(self.path);self.role=role
  require(self.path.resolve()==self.path and stat.S_ISREG(self.before[2]) and self.before[3]==1,'Original archive shape')
  self.stream=os.fdopen(os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW),'rb')
  self.start_identity=self.full_hash();require(self.start_identity==PINS[role],'Externally pinned complete ZIP')
  self.z=zipfile.ZipFile(self.stream);items=self.z.infolist();names=[v.filename for v in items]
  require(len(names)==len(set(names))==(173 if role=='pairing' else 940),'Complete unique archive namespace')
  require(sum(v.file_size for v in items)==(9538601 if role=='pairing' else 47179461),'Complete original raw length')
  self.files={}
  for item in items:
   require(not item.is_dir() and item.file_size<=4*1024**2 and not item.filename.startswith('/')
    and all(p not in ('','.','..') for p in item.filename.split('/')),'Bounded canonical member')
   raw=self.z.read(item);self.files[item.filename]=ident(raw)
  require(stamp(self.path)==self.before,'Archive unchanged after all member CRC/SHA')
 def full_hash(self):
  self.stream.seek(0);h=hashlib.sha256();count=0
  while True:
   word=self.stream.read(1024**2)
   if not word:break
   count+=len(word);require(count<=64*1024**2,'Bounded whole original ZIP');h.update(word)
  require(count==self.before[4] and [getattr(os.fstat(self.stream.fileno()),k) for k in FIELDS]==self.before,'Stable complete archive descriptor')
  self.stream.seek(0);return {'bytes':count,'sha256':h.hexdigest()}
 def get(self,name):
  raw=self.z.read(name);require(ident(raw)==self.files[name],'Every semantic member matches complete original hash');return raw
 def obj(self,name):return parse(self.get(name))
 def close_checked(self):
  self.z.close();after=self.full_hash();require(after==self.start_identity and stamp(self.path)==self.before,'All original ZIP bytes/stats unchanged')
  self.stream.close();return {'before':self.start_identity,'after':after,'before_stat':self.before,'after_stat':stamp(self.path),'members':len(self.files)}

def riff_chunks(raw,start,end):
 out=[];cursor=start
 while cursor<end:
  require(cursor+8<=end and len(out)<8,'Bounded RIFF directory')
  tag=raw[cursor:cursor+4];n=struct.unpack_from('<I',raw,cursor+4)[0];finish=cursor+8+n
  require(finish+(n&1)<=end and (not n&1 or raw[finish]==0),'Complete RIFF chunk')
  out.append((tag,raw[cursor+8:finish]));cursor=finish+(n&1)
 require(cursor==end,'Exact RIFF consumption');return out

def decode(mode,raw):
 if mode==0:
  if len(raw)>63:return False,b'','missing EOS within 64 positions'
  try:raw.decode('utf-8','strict')
  except UnicodeDecodeError:return False,b'','invalid UTF8'
  return True,raw,'ok'
 if mode==1:
  require(raw.startswith(b'\x89PNG\r\n\x1a\n'),'PNG signature');cursor=8;chunks=[]
  while cursor<len(raw):
   require(cursor+12<=len(raw) and len(chunks)<3,'PNG chunk directory')
   n=struct.unpack_from('>I',raw,cursor)[0];tag=raw[cursor+4:cursor+8];end=cursor+8+n
   require(end+4<=len(raw),'Complete PNG chunk');body=raw[cursor+8:end]
   require(zlib.crc32(tag+body)==struct.unpack_from('>I',raw,end)[0],'Each PNG chunk CRC')
   chunks.append((tag,body));cursor=end+4
  require([v[0] for v in chunks]==[b'IHDR',b'IDAT',b'IEND'] and chunks[2][1]==b'','Fixed PNG framing')
  require(struct.unpack('>IIBBBBB',chunks[0][1])==(32,32,8,2,0,0,0),'Fixed RGB8 shape')
  d=zlib.decompressobj();scan=d.decompress(chunks[1][1],3105)
  require(len(scan)==3104 and d.eof and not d.unused_data and not d.unconsumed_tail,'Bounded complete PNG stream')
  rows=[scan[k:k+97] for k in range(0,len(scan),97)]
  require(all(row[0]==0 for row in rows),'PNG scan filter0')
  return True,b''.join(row[1:] for row in rows),'ok'
 require(raw[:4]==b'RIFF' and struct.unpack_from('<I',raw,4)[0]+8==len(raw),'Exact admitted RIFF length')
 if mode==2:
  require(raw[8:12]==b'WAVE','WAVE type')
  with wave.open(io.BytesIO(raw),'rb') as w:
   require((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,16000,16000,'NONE'),'WAV admitted mono PCM16 format')
   samples=w.readframes(16001);require(len(samples)==32000,'All16000 PCM samples')
  return True,struct.unpack('<16000h',samples),'ok'
 require(mode==3 and raw[8:12]==b'AVI ','AVI type');top=riff_chunks(raw,12,len(raw))
 require([x[0] for x in top]==[b'LIST',b'LIST',b'idx1'],'Admitted AVI directory')
 header,movie,index=(x[1] for x in top);require(header[:4]==b'hdrl' and movie[:4]==b'movi','AVI list types')
 h=riff_chunks(header,4,len(header));require([x[0] for x in h]==[b'avih',b'LIST'],'AVI header entries')
 av=struct.unpack('<14I',h[0][1]);require(av==(250000,12288,0,16,4,0,1,3072,32,32,0,0,0,0),'Fixed AVI frame geometry/rate')
 require(h[1][1][:4]==b'strl','AVI stream list');stream=riff_chunks(h[1][1],4,len(h[1][1]))
 require([x[0] for x in stream]==[b'strh',b'strf'] and stream[0][1][:8]==b'vidsDIB ','Uncompressed DIB stream')
 require(struct.unpack('<IiiHHIIiiII',stream[1][1])==(40,32,32,1,24,0,3072,0,0,0,0),'AVI bottom-up BGR layout')
 frames=riff_chunks(movie,4,len(movie));require(len(frames)==4 and len(index)==64,'Four ordered DIB frames')
 for i,(tag,frame) in enumerate(frames):
  require(tag==b'00db' and len(frame)==3072 and struct.unpack_from('<4sIII',index,16*i)==(b'00db',16,4+3080*i,3072),'Original frame/index order')
 return True,b''.join(frame for _,frame in frames),'ok'

def quality(mode,actual,target):
 require(target[0],'Valid admitted clean target')
 if not actual[0]:return Fraction(0)
 a,b=actual[1],target[1]
 if mode==0:
  previous=list(range(len(b)+1))
  for i,observed in enumerate(a,1):
   following=[i]
   for j,wanted in enumerate(b,1):
    following.append(min(previous[j]+1,following[j-1]+1,previous[j-1]+int(observed!=wanted)))
   previous=following
  return Fraction(1)-Fraction(previous[-1],max(1,len(a),len(b)))
 n=(0,3072,16000,12288)[mode];require(len(a)==len(b)==n,'Complete raw quality dimensions')
 # AVI both sides use the same bottom-up BGR permutation; squared error is unchanged.
 sse=sum((x-y)*(x-y) for x,y in zip(a,b));span=65535 if mode==2 else 255
 return Fraction(1)-Fraction(sse,n*span*span)

def statistics(matrix):
 total=sum((sum(row,Fraction()) for row in matrix),Fraction())
 diagonal=sum((matrix[i][i] for i in range(8)),Fraction())
 d=diagonal/8;b=(total-diagonal)/56
 contributions=[(8*matrix[i][i]-sum(matrix[i],Fraction()))/7 for i in range(8)]
 return {'matrix':[[pair(q) for q in row] for row in matrix],'D':pair(d),'B':pair(b),'Delta':pair(d-b),
  'per_input_pairing_contributions':[pair(q) for q in contributions],
  'all_rows_identical_across_inputs':len({tuple(row) for row in matrix})==1,
  'each_row_constant_across_targets':[len(set(row))==1 for row in matrix],
  'per_target_input_range':[pair(sorted(matrix[i][j] for i in range(8))[-1]-sorted(matrix[i][j] for i in range(8))[0]) for j in range(8)],
  'independent_samples_or_population_test_claimed':False}

def verify(p,s,put,progress):
 manifest=s.obj('ARTIFACT_MANIFEST.json');listed={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in manifest['files']}
 require(len(manifest['files'])==len(listed)==939 and listed=={n:r for n,r in s.files.items() if n!='ARTIFACT_MANIFEST.json'},'Complete scientific artifact manifest')
 raw_manifest=p.obj('control/RAW_MANIFEST.json')
 require({n:{k:r[k] for k in ('bytes','sha256')} for n,r in raw_manifest['files'].items()}=={n:r for n,r in p.files.items() if n!='control/RAW_MANIFEST.json'},'Complete paired original archive manifest')
 external={n:p.get(n) for n in p.files if n.startswith('child/external_inputs/')}
 require(len(external)==36,'All36 exact original external inputs')
 bysha={ident(raw)['sha256']:raw for raw in external.values()}
 bank_raw=bysha['c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'];require(len(bank_raw)==61803,'Original bank metadata size')
 bank=parse(bank_raw);require([r['split'] for r in bank['packets']]==['eval']*8+['train']*8,'Unchanged original split')
 target_ids=[];targets=[];target_records=[]
 for i in range(8,16):
  descriptors=bank['packets'][i]['targets'];require(len(descriptors)==4,'Four clean train targets')
  current=[];hashes=[]
  for mode,desc in enumerate(descriptors):
   raw=bysha[desc['sha256']];require(ident(raw)=={k:desc[k] for k in ('bytes','sha256')},'Original complete target bytes')
   value=decode(mode,raw);require(value[0],'Valid clean target');current.append(value);hashes.append(desc['sha256'])
   target_records.append({'context_index':i,'mode':MODES[mode],'original_file':desc,'valid':True,'decoded_length':len(value[1])})
  targets.append(current);target_ids.append(hashes)
 require(len(target_records)==32,'Only32 training targets decoded');put('TARGET_IDENTITIES.private.json',target_records)
 cache=p.obj('child/SCORE_CACHE.private.json');require(len(cache['rows'])==762 and cache['complete_accounting'],'Original full typed cache')
 independent={};quality_records=[];progress['completed_quality_prefix']=quality_records
 for key,row in sorted(cache['rows'].items()):
  progress['active_typed_object']=key
  require(set(row)=={'mode','original_file','decoded_valid','decode_status','target_sha256','exact_target_scores','observed_payload_occurrences'},'Complete exact cache row fields')
  mode_word,digest=key.split(':');mode=int(mode_word);require(str(mode)==mode_word and 0<=mode<4,'Typed canonical cache key')
  desc=row['original_file'];name='objects/'+str(mode)+'/'+digest+('.txt','.png','.wav','.avi')[mode]
  require(desc==dict(name=name,**s.files[name]) and digest==desc['sha256'] and row['mode']==MODES[mode],'Raw typed source identity')
  actual=decode(mode,s.get(name));values=[quality(mode,actual,target[mode]) for target in targets]
  require(row['decoded_valid'] is actual[0] and row['decode_status']==actual[2]
   and row['target_sha256']==[r[mode] for r in target_ids]
   and row['exact_target_scores']==[pair(q) for q in values],'Independent all8 raw quality scores and decoder status')
  independent[key]=values;quality_records.append({'key':key,'source':desc,'target_sha256':row['target_sha256'],'valid':actual[0],
   'status':actual[2],'decoded_length':len(actual[1]),'independent_exact_scores':[pair(q) for q in values]})
  progress['typed_objects_checked']=len(independent)
 put('ALL6096_RAW_QUALITY_CHECKS.private.json',quality_records);progress.pop('completed_quality_prefix')
 content=p.obj('child/PAIRING_CONTENT.private.json');require(content['checkpoint_order']==list(LABELS),'All five predeclared checkpoints')
 occurrences=Counter();all_results=[];leaf_total=payload_total=0;checkpoint_records=[]
 expected_modes=[0,1,2,3]+[m for primary in range(8) for m in [primary//2,0,0,1,1,2,2,3,3]]
 for slot,(label,stem) in enumerate(zip(LABELS,STEMS)):
  progress['active_checkpoint']=label
  prefix='actual/'+stem;cpname='checkpoints/'+stem+'.f32le';cp=dict(name=cpname,**s.files[cpname]);require(ident(s.get(cpname))==s.files[cpname],'All checkpoint raw bytes')
  checkpoint_records.append(cp);evaluation=s.obj('evaluations/'+stem+'.json')
  require(p.get('child/original_evaluations/'+label+'.json')==s.get('evaluations/'+stem+'.json'),'Original evaluation bytes')
  require(evaluation['checkpoint_sha256']==cp['sha256'] and evaluation['prefix']==prefix and evaluation['context_indices']==list(range(8,16)),'Original checkpoint/evaluation binding')
  matrices={m:[[Fraction() for _ in range(8)] for _ in range(8)] for m in MODES+('joint',)}
  rows=[];tree_ids=[];checks=[]
  for i in range(8):
   progress['active_context_index']=i+8
   name=prefix+'/tree_%02d.json'%i;raw=s.get(name);require(p.get('child/original_trees/'+label+'/tree_%02d.json'%i)==raw,'Every saved tree original byte')
   tree=parse(raw);tid=ident(raw);tree_ids.append(tid)
   require(tree['context_index']==i+8 and tree['target_sha256']==target_ids[i] and evaluation['tree_sha256'][i]==tid['sha256'],'Original context/target/tree hash')
   require(tree['integer_total']==1024 and len(tree['payloads'])==76 and len(tree['policy_nodes'])==9 and len(tree['leaves'])==73,'Complete source law dimensions')
   keys=[];payload_checks=[]
   for index,(mode,payload) in enumerate(zip(expected_modes,tree['payloads'])):
    progress['active_payload_index']=index
    key=str(mode)+':'+payload['sha256'];row=cache['rows'][key];desc=payload['original_file']
    require(payload['mode']==MODES[mode] and desc==row['original_file'] and desc['bytes']==payload['bytes'] and desc['sha256']==payload['sha256'],'All original payload identities')
    require(payload['decoded_valid'] is row['decoded_valid'] and payload['decode_status']==row['decode_status'],'All original payload validity/status')
    require(rat(payload['quality'])==independent[key][i],'Every independently recomputed payload diagonal')
    keys.append(key);occurrences[key]+=1;payload_total+=1
    payload_checks.append({'payload_index':index,'mode':MODES[mode],'cache_key':key,'recorded_quality':payload['quality'],'computed_diagonal':pair(independent[key][i]),'passed':True})
   leaves=[];mass=0
   for l,leaf in enumerate(tree['leaves']):
    progress['active_leaf_index']=l
    count=leaf['count'];ids=leaf['payload_ids']
    require(type(count) is int and count>0 and type(ids) is list and len(ids)==4 and all(type(n) is int and 0<=n<76 for n in ids),'Full positive integer terminal law')
    require([expected_modes[n] for n in ids]==[0,1,2,3],'Complete typed terminal tuple')
    mass+=count;cross=[]
    for j in range(8):
     q=[independent[keys[n]][j] for n in ids];g=sum(q,Fraction())/8+min(q)/2;cross.append(g)
     for metric,value in zip(MODES+('joint',),q+[g]):matrices[metric][i][j]+=Fraction(count,1024)*value
    require(rat(leaf['quality'])==cross[i],'Every independent joint-content diagonal')
    leaves.append({'source_index':l,'count':count,'denominator':1024,'original_payload_ids':ids,
     'payload_cache_keys':[keys[n] for n in ids],'original_depth':leaf['depth'],'original_path':leaf['path'],
     'cross_target_joint_content':[pair(q) for q in cross],'recorded_joint_quality':leaf['quality'],'diagonal_exact':True})
    leaf_total+=1
   require(mass==1024,'Complete exact original mass')
   rows.append({'context_index':i+8,'tree':tid,'original_name':name,'payload_occurrence_cache_keys':keys,
    'payload_diagonal_checks':payload_checks,'leaves':leaves,'source_count':73,'total_count':1024})
   checks.append({'context_index':i+8,'payload_diagonals_checked':76,'leaf_joint_diagonals_checked':73,'all_exact':True})
  expected_ledger={'schema':'saved-training-complete-cross-target-leaf-ledger-v1','checkpoint':cp,'label':label,
   'prefix':prefix,'context_order':list(range(8,16)),'rows':rows,'sources':584,'mass_per_context':1024,'no_IID_sample_claim':True}
  require(p.obj('child/leaf_ledgers/'+label+'.private.json')==expected_ledger,'Every field of complete independently reconstructed ledger')
  put('RECOMPUTED_LEDGERS/'+label+'.private.json',expected_ledger)
  computed={m:statistics(matrix) for m,matrix in matrices.items()}
  expected_result={'label':label,'prefix':prefix,'checkpoint':cp,'context_order':list(range(8,16)),'tree_identities':tree_ids,
   'metrics':computed,'diagonal_checks':checks,'batch_modal_diagonals_exact':True,'batch_joint_diagonal_exact':True,
   'negative_results_retained':True,'head_or_neural_tensor_reconstruction_claimed':False,
   'feedback_or_actor_reexecuted_for_changed_targets':False}
  require(p.obj('child/matrices/'+label+'.private.json')==content['results'][slot]==expected_result,'All1600 matrix cells and every saved statistic/metadata field')
  original_summary=s.obj(prefix+'/summary.json')
  require(p.get('child/original_summaries/'+label+'.json')==s.get(prefix+'/summary.json'),'Original batch summary bytes')
  for mode,m in enumerate(MODES):
   require(rat(computed[m]['D'])==rat(evaluation['exact_modal_quality'][mode])==rat(original_summary['exact_modal_quality'][mode]),'All original batch modal means')
  require(rat(computed['joint']['D'])==rat(evaluation['exact_joint_quality'])==rat(original_summary['exact_expectations']['G']),'Original batch joint mean')
  all_results.append(expected_result);progress['checkpoints_checked']=len(all_results)
 require(set(occurrences)==set(independent) and payload_total==3040 and leaf_total==2920,'Complete coverage with no omitted or unused cache object')
 require(all(cache['rows'][key]['observed_payload_occurrences']==count for key,count in occurrences.items()),'Every independently counted source occurrence')
 for key in ('get_attempts_started','payload_occurrences','accounted_occurrences'):require(cache[key]==3040,'Complete recorded occurrence counter')
 for key in ('decode_attempts','completed_decodes','unique_complete_typed_objects'):require(cache[key]==762,'Complete recorded decode counter')
 for key in ('quality_attempts','completed_quality_returns'):require(cache[key]==6096,'Complete recorded quality counter')
 require(cache['partial_rows']=={} and cache['incomplete_attempts']==[] and cache['context_order']==list(range(8,16)),'No partial result accepted')
 put('ALL25_RECOMPUTED_MATRICES.private.json',all_results);put('ALL5_CHECKPOINT_BYTES.private.json',checkpoint_records)
 return {'objects':762,'train_targets':32,'exact_quality_scores':6096,'trees':40,'payload_occurrences':3040,
  'leaves':2920,'cross_target_joint_terms':23360,'matrices':25,'cells':1600,'whole_checkpoints':5,
  'source_occurrence_counts':dict(sorted(occurrences.items()))}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source-sha256',required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
 require(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0,'Isolated unoptimized checker')
 own_path=Path(__file__).resolve();own,own_stat=raw_file(own_path,262144);require(ident(own)['sha256']==args.source_sha256,'Fixed posthoc checker source')
 output=args.output.absolute();require(output.resolve()==output and not output.exists() and not output.is_symlink(),'Fresh independent output')
 for original in [own_path,*PATHS.values()]:
  require(not output.is_relative_to(original.parent) and not original.parent.is_relative_to(output),'No input/source overlap')
 os.umask(0o077);output.mkdir(mode=0o700,parents=True);written={}
 def put(name,value):
  raw=value if type(value) is bytes else canon(value);require(len(raw)<=4*1024**2,'Bounded complete audit file')
  path=output/name;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  with open(path,'xb') as stream:
   require(stream.write(raw)==len(raw),'Complete write');stream.flush();os.fsync(stream.fileno())
  require(raw_file(path,4*1024**2)[0]==raw,'Independent output readback');written[name]=ident(raw)
  require(len(written)<=512 and sum(v['bytes'] for v in written.values())<=CAP,'Complete raw output bound')
 started=time.monotonic();errors=[];archives={};post={};progress={};counts=None
 put('CHECKER_SOURCE.original.py',own)
 put('POSTHOC_DESIGN.json',{'written_after_actual_result':True,'input_pins':PINS,'source':ident(own),
  'imports_only_standard_library':True,'complete_codec_conformance_claim':False,
  'scope':'Admitted fixed-format raw quality arithmetic, exact source weights/ledger/matrices; no feedback/model/policy regeneration.'})
 try:
  for role in ('pairing','science'):archives[role]=Archive(role)
  put('INPUTS_BEFORE.json',{r:{'path':str(a.path),'identity':a.start_identity,'stat':a.before,'members':len(a.files)} for r,a in archives.items()})
  counts=verify(archives['pairing'],archives['science'],put,progress)
 except BaseException:
  trace=traceback.format_exc();errors.append(trace);sys.stderr.write(trace)
  try:put('FAILURE.original.txt',trace.encode())
  except BaseException:traceback.print_exc()
 finally:
  for role,a in archives.items():
   try:post[role]=a.close_checked()
   except BaseException:trace=traceback.format_exc();errors.append(trace);sys.stderr.write(trace)
  try:require(raw_file(own_path,262144)==(own,own_stat),'Checker source bytes/stats unchanged')
  except BaseException:trace=traceback.format_exc();errors.append(trace);sys.stderr.write(trace)
 require(not any(n.split('.')[0] in FORBIDDEN for n in sys.modules),'No frozen scorer/codec/model imports')
 report={'schema':'posthoc-independent-fixed-format-pairing-raw-quality-audit-v1','verification_passed':not errors and counts is not None,
  'source':ident(own),'source_written_after_observed_results':True,'original_inputs_before_after':post,'counts':counts,
  'progress':progress,'all_failures':errors,'elapsed_seconds':time.monotonic()-started,
  'complete_codec_conformance_claim':False,'fixed_admitted_format_quality_arithmetic':True,'feedback_f64_or_head_tensors_reconstructed':False,
  'original_295_bank_audit_reexecuted':False,'original_scorer_or_model_reexecuted':False,'original_checkpoint_selection_changed':False,
  'real_native_exit0_and_complete_archive_required':True}
 put('REPORT.private.json',report);put('FILE_MANIFEST.json',{'files':dict(written),'manifest_excludes_itself':True})
 archive_path=Path(str(output)+'.zip')
 try:
  found=set()
  def walk_error(error):raise error
  for parent,children,names in os.walk(output,followlinks=False,onerror=walk_error):
   parent=Path(parent);require(stat.S_ISDIR(parent.lstat().st_mode) and all(stat.S_ISDIR((parent/n).lstat().st_mode) for n in children),'No audit directory links')
   found.update((parent/n).relative_to(output).as_posix() for n in names)
  require(found==set(written),'Complete original output namespace')
  with open(archive_path,'xb') as stream:
   with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,descriptor in sorted(written.items()):
     word=raw_file(output/name,4*1024**2)[0];require(ident(word)==descriptor,'Original audit byte identity');z.writestr(name,word)
   stream.flush();os.fsync(stream.fileno())
  with zipfile.ZipFile(archive_path) as z:
   require(len(z.namelist())==len(set(z.namelist()))==len(written) and set(z.namelist())==set(written),'Exact complete audit ZIP namespace')
   for name,descriptor in written.items():require(ident(z.read(name))==descriptor,'Every original audit member CRC/SHA')
  terminal={'passed':report['verification_passed'],'archive':ident(raw_file(archive_path,CAP)[0]),'files':len(written),
   'raw_bytes':sum(v['bytes'] for v in written.values()),'report':written['REPORT.private.json'],'source':ident(own),'actual_native_exit0_required':True}
  raw=canon(terminal)
  with open(str(archive_path)+'.receipt.private.json','xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
  print(raw.decode(),end='');return 0 if terminal['passed'] else 1
 except BaseException:
  traceback.print_exc()
  try:put('ARCHIVE_FAILURE.original.txt',traceback.format_exc().encode())
  except BaseException:traceback.print_exc()
  return 1
if __name__=='__main__':raise SystemExit(main())
