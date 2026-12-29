#!/usr/bin/env python3
"""Retained Candidate preflight cases, now using complete original Rust results."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from control_candidate_digest_raw import Evidence,Probe
from control_candidate_digest_protocol import record,split_records
from control_candidate_digest_cases import Candidate as OriginalCandidate,Case as OriginalCase,pack_case,canonical_message_size
sys.dont_write_bytecode=True
def sha(raw):return hashlib.sha256(raw).hexdigest()
from dataclasses import dataclass,replace
import itertools,random
DOMAIN=b'hepta.control.plan-candidate-set.v1'
INVALID=(1<<32)-1;SHORT=INVALID-1
ALPHABET=b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'
@dataclass(frozen=True)
class Candidate:
 identifier:bytes
 operation:bytes
 plan:bytes
 owners:tuple=()
 payloads:tuple=()
 axes:tuple=()
def id_slot(value):return struct.pack('<Q',len(value))+value.ljust(128,b'\0')
def frame(values):
 body=bytearray();maximum=0
 for row in values:
  maximum=max(maximum,len(row.owners),len(row.payloads),len(row.axes))
  body+=id_slot(row.identifier)+id_slot(row.operation)+row.plan
  body+=struct.pack('<3Q',len(row.owners),len(row.payloads),len(row.axes))
  for value in row.owners:body+=id_slot(value)
  for value in row.payloads:body+=value
  for axis,value in row.axes:body+=id_slot(axis)+struct.pack('<q',value)
 return struct.pack('<4Q',1,len(values),maximum,len(body))+body,640+16*(len(values)+maximum)
def to_original(label,values):
 return OriginalCase(label,tuple(OriginalCandidate(row.identifier,row.operation,row.plan,row.owners,row.payloads,row.axes) for row in values))
def check(probe,values,label,group='candidate',fill=0x5A,tail=17):
 raw,needed=frame(values)
 case=to_original(label,values);message_bytes=canonical_message_size(case)
 digest=probe.original_digests[pack_case(case)]
 expected=struct.pack('<4Q',1,len(values),message_bytes,needed)+digest
 original_work=bytes([fill])*(needed+tail);original_output=bytes([0x6D])*(64+tail)
 assert max(len(raw),len(original_work),len(original_output))<=1048576
 got,out,work=probe.invoke(bytes(raw),original_output,original_work,label,group,write_output=64,write_work=needed)
 assert got==64 and out[:64]==expected,(label,got,out[:64].hex(),expected.hex())
 assert struct.unpack_from('<5Q',work)==(1,2,message_bytes,0,3)
 assert work[40:64]==bytes(24) and work[128:320]==original_work[128:320]
 assert struct.unpack_from('<4Q',work,608)==(len(values),message_bytes,needed,3)
 assert b''.join(struct.unpack_from('<Q',work,320+8*i)[0].to_bytes(8,'big') for i in range(4))==digest
 probe.evidence.checked()
 return {'label':label,'symbol':probe.symbol,'candidates':len(values),'canonical_bytes':message_bytes,'input_bytes':len(raw),'workspace_bytes':needed,'original_digest':digest.hex()}
def reject(probe,raw,work,label,expected=INVALID,outlen=81):
 output=bytes([0x6D])*outlen
 got,out,after=probe.invoke(bytes(raw),output,work,label,'rejection',write_output=0,write_work=0)
 assert got==expected and out==output and after==work,(label,got,expected)
 probe.evidence.checked()
def pattern(n):return bytes((n+17*i)&255 for i in range(32))
def ident(n):return ('id:'+str(n)).encode()
def base(n=0):
 return Candidate(ident(n),('op:'+str(n)).encode(),pattern(n),(b'z',b'a',b'z'),(pattern(n+3),pattern(n+1),pattern(n+3)),((b'z',1),(b'a',-1),(b'a',0),(b'a',-(1<<63)),(b'a',(1<<63)-1)))
def cases():
 yield 'empty',[]
 yield 'full-six-fields',[base()]
 for n in range(1,129):
  yield 'identifier-length-'+str(n),[Candidate(b'X'*n,b'Y'*(129-n),pattern(n),(b'Z'*n,b'A'),(bytes(32),bytes([255])*32),((b'V'*n,-n),(b'V'*n,n)))]
 edges=(-(1<<63),-(1<<63)+1,-(1<<32),-1,0,1,(1<<32)-1,(1<<63)-2,(1<<63)-1)
 for k in range(len(edges)):
  values=edges[k:]+edges[:k]
  yield 'signed-rotation-'+str(k),[Candidate(b'C',b'O',pattern(k),(),(),tuple((b'A',x) for x in reversed(values)))]
 tied=[replace(base(i),identifier=b'tie') for i in range(4)]
 for i,rows in enumerate(itertools.permutations(tied)):
  yield 'stable-tie-permutation-'+str(i),list(rows)
 for n in (2,3,7,15,31,64,127,128,129,257,511,512,513,1025,2048):
  yield 'candidate-count-'+str(n),[Candidate(ident(i//2),ident(i),pattern(i)) for i in range(n-1,-1,-1)]
 for kind in ('owner','payload','axis'):
  for n in (0,1,2,3,7,31,127,128,129,257,1025,4097):
   row=Candidate(b'C',b'O',pattern(n))
   if kind=='owner':row=replace(row,owners=tuple(ident(i//2) for i in range(n-1,-1,-1)))
   elif kind=='payload':row=replace(row,payloads=tuple(pattern(i//2) for i in range(n-1,-1,-1)))
   else:row=replace(row,axes=tuple((ident(i%13),edges[i%len(edges)]) for i in range(n-1,-1,-1)))
   yield kind+'-count-'+str(n),[row]
 r=random.Random(914_681)
 for j in range(320):
  rows=[]
  for i in range(r.randrange(17)):
   rows.append(Candidate(ident(r.randrange(9)),ident(r.randrange(19)),r.randbytes(32),
    tuple(ident(r.randrange(17)) for _ in range(r.randrange(9))),
    tuple(pattern(r.randrange(17)) for _ in range(r.randrange(9))),
    tuple((ident(r.randrange(7)),r.choice(edges)) for _ in range(r.randrange(9)))))
  yield 'random-'+str(j),rows

def boundaries(probe,declared_extent_checks):
 positives=[]
 empty,empty_needed=frame([])
 for n in range(64):reject(probe,empty,bytes([0xA7])*empty_needed,'empty-output-short-'+str(n),SHORT,n)
 for n in range(empty_needed):reject(probe,empty,bytes([0xA7])*n,'empty-work-short-'+str(n),SHORT)
 row=Candidate(b'A',b'B',bytes(32),(b'C',),(bytes(32),),((b'D',-1),))
 raw,needed=frame([row]);work=bytes([0xB9])*needed
 for n in range(len(raw)):
  value=bytearray(raw[:n])
  if n>=32:struct.pack_into('<Q',value,24,n-32)
  reject(probe,value,work,'complete-frame-truncate-'+str(n))
 value=bytearray(raw+b'x');struct.pack_into('<Q',value,24,len(value)-32)
 reject(probe,value,work,'complete-frame-trailing')
 mutations=[]
 for offset,value in [(0,0),(0,2),(8,0),(8,2),(8,(1<<64)-1),(16,0),(16,2),(16,(1<<64)-1),(24,0),(24,len(raw)-31)]:
  changed=bytearray(raw);struct.pack_into('<Q',changed,offset,value);mutations.append(('header-'+str(offset)+'-'+str(value),changed))
 for offset in (336,344,352):
  for value in (0,2,(1<<63),(1<<64)-1):
   changed=bytearray(raw);struct.pack_into('<Q',changed,offset,value);mutations.append(('list-count-'+str(offset)+'-'+str(value),changed))
 for offset in (32,168,360,528):
  for value in (0,129,(1<<64)-1):
   changed=bytearray(raw);struct.pack_into('<Q',changed,offset,value);mutations.append(('id-length-'+str(offset)+'-'+str(value),changed))
  changed=bytearray(raw);changed[offset+9]=1;mutations.append(('id-padding-'+str(offset),changed))
 for label,value in mutations:
  for outlen in (0,81):reject(probe,value,work,label+'-capacity-'+str(outlen),outlen=outlen)
 for kind,offset in [('candidate',32),('operation',168),('owner',360),('axis',528)]:
  for value in range(256):
   label='id-byte-'+kind+'-'+str(value);changed=bytearray(raw);changed[offset+8]=value
   if value in ALPHABET:
    byte=bytes([value])
    if kind=='candidate':case=replace(row,identifier=byte)
    elif kind=='operation':case=replace(row,operation=byte)
    elif kind=='owner':case=replace(row,owners=(byte,))
    else:case=replace(row,axes=((byte,-1),))
    new_frame,_=frame([case]);assert new_frame==changed
    positives.append(check(probe,[case],label,'identifier-byte'))
   else:reject(probe,changed,work,label)
 for label,rows in [('empty-exact',[]),('small-exact',[row]),('tie-exact',[base(3),base(1),base(3)])]:
  positives.append(check(probe,rows,label,'exact-capacity',fill=0xFF,tail=0))
 for output_len,work_len in [(0,needed),(63,needed),(64,0),(64,needed-1)]:
  reject(probe,raw,bytes([0xA7])*work_len,'small-short-'+str(output_len)+'-'+str(work_len),SHORT,output_len)
 for buffer_index in range(3):
  for declared_extent in (1<<63,(1<<64)-1):
   declared_extent_checks.append(probe.reject_declared_extent(
    bytes(raw),bytes([0x6D])*81,work,buffer_index,declared_extent,
    'declared-extent-'+str(buffer_index)+'-'+str(declared_extent)))
 return positives

def auxiliary_cases():
 result=[to_original(label,values) for label,values in cases()]
 row=Candidate(b'A',b'B',bytes(32),(b'C',),(bytes(32),),((b'D',-1),))
 for kind in ('candidate','operation','owner','axis'):
  for value in range(256):
   if value not in ALPHABET:continue
   byte=bytes([value])
   if kind=='candidate':changed=replace(row,identifier=byte)
   elif kind=='operation':changed=replace(row,operation=byte)
   elif kind=='owner':changed=replace(row,owners=(byte,))
   else:changed=replace(row,axes=((byte,-1),))
   result.append(to_original('id-byte-'+kind+'-'+str(value),[changed]))
 for label,values in [('empty-exact',[]),('small-exact',[row]),('tie-exact',[base(3),base(1),base(3)])]:
  result.append(to_original(label,values))
 for i in range(32):result.append(to_original('concurrent-'+str(i),[base(i),base(i//2),base(i+1)]))
 assert len(result)==833 and len({case.label for case in result})==833
 return result

def main():
 p=argparse.ArgumentParser()
 for name in ('native-dir','output','auxiliary-input','expected-checked','expected-optimized'):
  p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(mode=0o700)
 objects=auxiliary_cases()
 encoded=b''.join(record(pack_case(case)) for case in objects)
 assert a.auxiliary_input.read_bytes()==encoded
 expected=a.expected_checked.read_bytes()
 assert expected==a.expected_optimized.read_bytes()
 digests=split_records(expected)
 assert len(digests)==len(objects)==833 and all(len(value)==32 for value in digests)
 reference={}
 for case,digest in zip(objects,digests):
  key=pack_case(case)
  assert key not in reference or reference[key]==digest
  reference[key]=digest
 e=Evidence(out)
 r={'schema':'codex.hia.control-candidate-digest-boundaries.v1','passed':False,
  'python_expected_digest_used':False,'auxiliary_original_objects':833,
  'original_checked_and_optimized_equal':True,'memory_profile':'candidate-owned-slice-extents-v1',
  'original_preflight_cases_preserved':True,'whole_owner_qualified':False,'whole_product_qualified':False,
  'typed_planner_qualified':False,'dedicated_dynamic_bridge_qualified':False,
  'original_locked_probe_capacity_preserved':True,'sets':[],'symbols':[],
  'declared_extent_rejections':[],'declared_extent_cases_are_not_large_object_execution':True,
  'auxiliary_input':{'path':str(a.auxiliary_input),'bytes':len(encoded),'sha256':sha(encoded)},
  'original_checked':{'path':str(a.expected_checked),'bytes':len(expected),'sha256':sha(expected)},
  'original_optimized':{'path':str(a.expected_optimized),'bytes':len(expected),'sha256':sha(expected)}}
 try:
  for filename,symbol in [('control_candidate_digest.so','f0'),('libcodex_hia_control_candidate_digest.so','codex_hia_control_candidate_digest')]:
   path=a.native_dir/filename
   entry={'path':str(path),'symbol':symbol,'bytes':path.stat().st_size,'sha256':sha(path.read_bytes())}
   probe=Probe(entry,e);probe.original_digests=reference;r['symbols'].append(entry)
   for i,(label,values) in enumerate(cases()):
    r['sets'].append(check(probe,values,symbol+'-'+label,fill=(0,0x5A,0xFF)[i%3]))
   r['sets'].extend(boundaries(probe,r['declared_extent_rejections']))
   def threaded(i):return check(probe,[base(i),base(i//2),base(i+1)],symbol+'-concurrent-'+str(i),'concurrent',fill=i)
   with ThreadPoolExecutor(max_workers=4) as pool:r['sets'].extend(pool.map(threaded,range(32)))
  assert len(r['declared_extent_rejections'])==12
  assert {(value['symbol'],value['buffer'],value['declared_extent'])
   for value in r['declared_extent_rejections']}=={
    (symbol,buffer,extent)
    for symbol in ('f0','codex_hia_control_candidate_digest')
    for buffer in ('source','output','workspace')
    for extent in (1<<63,(1<<64)-1)}
  assert e.verified==sum(e.counts.values())==6112
  assert len(r['sets'])==1666
  r['passed']=True
 except BaseException as exc:
  r['error']=repr(exc);raise
 finally:
  e.close();r.update(native_attempts=sum(e.counts.values()),verified_native_calls=e.verified,candidate_sets_verified=len(r['sets']),groups=dict(e.counts))
  r['evidence']={name:{'path':str(out/name),'bytes':(out/name).stat().st_size,'sha256':sha((out/name).read_bytes())} for name in ('native-buffers.zlib.bin','native-calls.jsonl')}
  path=out/'report.json';path.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
  print(json.dumps({'passed':r['passed'],'verified_native_calls':e.verified,'report':str(path),'sha256':sha(path.read_bytes())}),flush=True)
if __name__=='__main__':main()
