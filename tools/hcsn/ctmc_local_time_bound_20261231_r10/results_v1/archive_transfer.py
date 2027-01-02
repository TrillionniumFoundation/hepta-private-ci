import base64,hashlib,json,os,resource,time,zipfile
from fractions import Fraction as Q
from decimal import Decimal,localcontext
from pathlib import Path
from uuid import uuid4
started=time.monotonic();os.sched_setaffinity(0,{2})
resource.setrlimit(resource.RLIMIT_AS,(192*1024**2,192*1024**2))
base=Path('/home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-local-time-r10-20261231-v1')
out=base/'archive_transfer_v1';out.mkdir(mode=0o700,exist_ok=False);(out/'parts').mkdir()
record={'execution_id':str(uuid4()),'status':'started','new_core_calls':0,
 'saved_comparisons':0,'files':[],'parts':[]}
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,obj):
 text=json.dumps(obj,indent=2,sort_keys=True)+'\n';(out/name).write_text(text);return text
def approximate(q):
 with localcontext() as c:
  c.prec=24;return str(Decimal(q.numerator)/Decimal(q.denominator))
try:
 raw=(base/'science'/'RESULTS.json').read_bytes();zb=(base/'R10_LOCAL_TIME_V1.zip').read_bytes()
 assert len(raw)==3738658 and sha(raw)=='961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221'
 assert len(zb)==1550624 and sha(zb)=='6cb666a648a1dd10781f02e716b2b408ff81b67f82150a1c1a03f41724b3a158'
 obj=json.loads(raw);wrap=json.loads((base/'WRAPPER_STATUS.json').read_bytes())
 assert obj['acceptance'] is True and wrap['acceptance'] is True
 rows=[]
 for row in obj['rows']:
  for ch in row['channels']:
   record['saved_comparisons']+=2*len(ch['cells'])
   worst=max(ch['cells'],key=lambda a:Q(a['local_total_upper']))
   old=max(ch['cells'],key=lambda a:Q(a['original_total_upper']))
   assert Q(worst['local_total_upper'])==Q(ch['maximum_local_total_upper'])
   assert worst['index']==ch['worst_cell_index']
   rows.append({'name':row['name'],'mu':row['mu'],'delta':row['delta'],
    'channel':ch['channel'],'passing_cells':ch['passing_cells'],'cells':len(ch['cells']),
    'original_channel_gate':row['original_channel_gates'][ch['channel']],
    'maximum_new_upper_exact':ch['maximum_local_total_upper'],
    'maximum_new_upper_approximate':approximate(Q(ch['maximum_local_total_upper'])),
    'maximum_original_upper_exact':old['original_total_upper'],
    'maximum_original_upper_approximate':approximate(Q(old['original_total_upper'])),
    'new_worst_cell':worst,'original_worst_cell_index':old['index'],
    'original_worst_cell':old})
 compact={'schema':'hepta.hcsn.r10.six-channel-decomposition.v1','execution_id':obj['execution_id'],
  'source_sha256':sha(raw),'source_bytes':len(raw),'acceptance':obj['acceptance'],
  'rows':rows,'science_seconds':obj['science_seconds'],'budget':obj['budget'],
  'note':'Exact copied stored endpoints; decimal renderings are descriptive, not new qualification or intervals.'}
 compact.pop('budget')
 compact['actual_counts']=obj['budget']['counts'];compact['actual_failures']=obj['budget']['failures']
 write('SIX_CHANNEL_DECOMPOSITION.json',compact)
 with zipfile.ZipFile(base/'R10_LOCAL_TIME_V1.zip') as z:
  assert z.namelist()==[x['path'] for x in wrap['archive']['members']]
  for m in wrap['archive']['members']:
   b=z.read(m['path']);assert len(b)==m['bytes'] and sha(b)==m['sha256']
 record['zip_members_checked']=len(wrap['archive']['members'])
 for label,data,text in [('raw',raw,raw.decode('ascii')),('zip',zb,base64.b64encode(zb).decode('ascii'))]:
  entry={'label':label,'bytes':len(data),'sha256':sha(data),
    'git_blob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),
    'transport_characters':len(text),'parts':[]}
  for i,pos in enumerate(range(0,len(text),49152)):
   name='parts/%s_%03d.txt'%(label,i);b=text[pos:pos+49152].encode()
   with (out/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
   part={'path':str(out/name),'name':name,'bytes':len(b),'sha256':sha(b)}
   entry['parts'].append(part);record['parts'].append(part)
  record['files'].append(entry)
 assert sha((base/'science'/'RESULTS.json').read_bytes())==sha(raw)
 assert sha((base/'R10_LOCAL_TIME_V1.zip').read_bytes())==sha(zb)
 record.update(status='completed',elapsed_seconds=time.monotonic()-started,
   source_input_unchanged=True,affinity=sorted(os.sched_getaffinity(0)),
   address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)))
except BaseException as error:
 record.update(status='failed',error=repr(error),elapsed_seconds=time.monotonic()-started)
 raise
finally:
 write('TRANSFER_RECEIPT.json',record)
 print(json.dumps({k:v for k,v in record.items() if k!='parts'},sort_keys=True),flush=True)
