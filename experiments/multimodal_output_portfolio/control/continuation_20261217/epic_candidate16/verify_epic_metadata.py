import csv,hashlib,io,json
from fractions import Fraction as F
from pathlib import Path,PurePosixPath
R=Path('/dev/shm/hepta-ndu-control-theory-publication/epic_candidate16');O=Path('/dev/shm/hepta-ndu-environment-publication')
m=json.loads((R/'EPIC_CANDIDATE16_MANIFEST.json').read_bytes())
pins={('EPIC_100_train.csv' if s=='train' else 'EPIC_100_validation.csv'):p for s,p in m['sources']['annotations'].items()};pins.update({p['name']:p for p in m['sources']['metadata']});texts={};ids=[]
for name,p in pins.items():
 b=(R/name).read_bytes();h=hashlib.sha256(b).hexdigest();g=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();assert len(b)==p['bytes'] and h==p['sha256'] and g==p.get('git_blob',p.get('git_blob_computed'));texts[name]=b.decode();ids.append({'path':name,'bytes':len(b),'sha256':h,'git_blob':g})
def rows(n):return list(csv.DictReader(io.StringIO(texts[n])))
def sec(s):
 h,n,z=s.split(':');assert 0<=int(n)<60 and 0<=F(z)<60;return int(h)*3600+int(n)*60+F(z)
info={x['video_id']:x for x in rows('video_info.csv')};spl={x['video_id']:x for x in rows('splits.csv')};pub={}
for x in rows('publisher_md5.csv'):
 p=PurePosixPath(x['file_remote_path'])
 if p.suffix.upper()=='.MP4':
  assert p.stem not in pub;pub[p.stem]=x
anns={};byvid={};lines={}
for sp,name in [('train','EPIC_100_train.csv'),('validation','EPIC_100_validation.csv')]:
 rr=rows(name);assert len(rr)==m['sources']['annotations'][sp]['data_rows'];lines[sp]=texts[name].splitlines()
 for x in rr:
  k=x['narration_id'];assert k not in anns;anns[k]=(sp,x);byvid.setdefault(x['video_id'],[]).append((sp,x))
eligible=[];available=0
for vid,aa in byvid.items():
 if vid not in pub or vid not in info:continue
 available+=1;dur=F(info[vid]['duration']);valid=[]
 for sp,a in aa:
  x,y=sec(a['start_timestamp']),sec(a['stop_timestamp']);t=(x+y-1)/2;b=a['narration'].encode()
  if y-x>=F(6,5) and 1<=len(b)<=63 and not any(c in a['narration'] for c in '\r\n\0') and 0<t<t+1<dur:valid.append((x,a['narration_id'],sp,a))
 if valid:
  a=min(valid,key=lambda x:x[:2]);eligible.append((dur,vid,a[2],a[3]))
used=set();chosen=[]
for sp,exp in [('validation','eval'),('train','train')]:
 count=0
 for dur,vid,s,a in sorted(eligible,key=lambda x:x[:2]):
  if s!=sp or a['participant_id'] in used:continue
  chosen.append((vid,a['narration_id'],exp));used.add(a['participant_id']);count+=1
  if count==8:break
 assert count==8
assert chosen==[(x['id'],x['annotation']['narration_id'],x['experimental_split']) for x in m['selected']]
assert len(used)==len(set(x['id'] for x in m['selected']))==16
for x in m['selected']:
 sp,a=anns[x['annotation']['narration_id']];assert a==x['annotation'] and sp==x['split'];assert lines[sp][x['annotation_source_line']-1]==x['annotation_csv_raw_line'];v=x['id'];p=pub[v]
 assert all(info[v][k]==x[k] for k in ['duration','fps','resolution']);assert spl[v]['ar_train' if sp=='train' else 'ar_val']=='TRUE'
 assert p['md5']==x['publisher']['md5'] and p['file_remote_path']==x['publisher']['remote_path'] and p['version']==x['publisher']['version'];assert len(p['md5'])==32
 a0,b0=sec(a['start_timestamp']),sec(a['stop_timestamp']);t0,t1=F(x['window_start_seconds_exact']),F(x['window_end_seconds_exact']);assert t0==(a0+b0-1)/2 and t1==t0+1 and a0<t0<t1<b0 and t0-a0==b0-t1>=F(1,10)
 assert a['narration'].encode().hex()==x['target_utf8_hex'] and len(a['narration'].encode())+1==x['target_tokens_with_one_eos'];assert x['media_received'] is False and x['media_sha256'] is None
r={'schema':'hepta.epic-candidate16.root-metadata-reception.v1','verified':True,'sources':ids,'available_annotated_publisher_videos':available,'eligible_videos':len(eligible),'selected':chosen,'exact_deterministic_selection_reproduced':True,'participants_disjoint':True,'media_received':False,'training_executed':False};O.mkdir(exist_ok=True);(O/'EPIC_ROOT_METADATA_RECEPTION.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r))
