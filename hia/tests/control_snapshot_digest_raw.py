"""Original ABI boundaries; complete expected digests are supplied by frozen Rust."""
import struct

from control_digest_stream_evidence import Evidence
from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity
from control_snapshot_digest_cases import DIGEST_FIELDS, OWNER_DIGEST_FIELDS, VECTOR_FIELDS
from control_snapshot_digest_protocol import altered

INVALID=(1<<32)-1;SHORT=INVALID-1;MAX=(1<<64)-1
ALPHABET=b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'

def header(op,field,payload=b''):return struct.pack('<4Q',1,op,field,len(payload))+payload

def begin_frame(count,value):
 generation,age,collected,expiry,digests=value
 assert len(digests)==160
 return header(0,count,struct.pack('<4Q',generation,age,collected,expiry)+digests)

def owner_frame(processed,value):
 identifier,revision,generation,observed,expiry,readiness,digests=value
 assert len(digests)==128
 return header(1,processed,struct.pack('<6Q',len(identifier),revision,generation,observed,expiry,readiness)+identifier.ljust(128,b'\0')+digests)

def id_frame(processed,value):
 return header(3,processed,struct.pack('<Q',len(value))+value.ljust(128,b'\0'))

def next_frame(count,stage):return header(2,count,struct.pack('<Q',stage))

def accepted(probe,source,work,count,processed,total,stage,label,digest=None,group='snapshot',outlen=105):
 op=struct.unpack_from('<Q',source,8)[0];phase=2 if op==4 else 1
 expected=struct.pack('<6Q',1,op,count,processed,total,phase)+(digest if op==4 else bytes(32))+struct.pack('<Q',stage)
 got,after,nextwork=probe.invoke(source,bytes([0x6D])*outlen,work,label,group,write_output=88,write_work=640)
 assert got==88 and after[:88]==expected,(label,got,after[:88].hex(),expected.hex())
 assert nextwork[128:320]==work[128:320]
 assert struct.unpack_from('<4Q',nextwork,608)==(count,processed,2,stage)
 assert struct.unpack_from('<5Q',nextwork)==(1,phase,total,0 if phase==2 else total%64,2)
 assert nextwork[40:64]==bytes(24)
 probe.evidence.checked()
 return nextwork

def reject(probe,source,work,label,expected=INVALID,outlen=101):
 output=bytes([0x6D])*outlen
 got,after,nextwork=probe.invoke(source,output,work,label,'rejection',write_output=0,write_work=0)
 assert got==expected and after==output and nextwork==work,(label,got,expected)
 probe.evidence.checked()

def oversized(probe,source,work,label):
 output=bytes([0x6D])*1048577
 got,after,nextwork=invoke_over_capacity(probe,source,output,work,label)
 assert got==INVALID and after==output and nextwork==work
 probe.evidence.checked()

def boundaries(probe, original_boundary_digest):
 raw=bytes((i*37+11)%256 for i in range(640))
 value=(1,MAX,0,MAX,bytes(range(160)))
 owner=(b'A',MAX,1,0,MAX,2,bytes(range(128)))
 begin=begin_frame(2,value)
 for n in range(32):reject(probe,bytes(n),raw,'short-source-'+str(n))
 for n in [*range(640),641,1024,1048576]:reject(probe,begin,bytes([0x5A])*n,'work-size-'+str(n))
 for n in range(88):reject(probe,begin,raw,'short-begin-'+str(n),SHORT,n)
 oversized(probe,begin,raw,'oversized-output-begin')
 accepted(probe,begin,raw,2,0,234,0,'maximum-output-begin',group='capacity',outlen=1048576)
 for which in ('source','workspace'):
  source=bytes(1048577) if which=='source' else begin
  work=bytes(1048577) if which=='workspace' else raw;output=bytes([0x6D])*105
  got,after,nextwork=invoke_over_capacity(probe,source,output,work,'oversized-'+which)
  assert got==INVALID and after==output and nextwork==work
  probe.evidence.checked()
 for offset,values in [(0,[0,2,MAX]),(8,[5,MAX]),(24,[0,191,193,MAX]),(32,[0])]:
  for bad in values:reject(probe,altered(begin,offset,bad),raw,'begin-metadata-'+str(offset)+'-'+str(bad))
 for n in (0,191,193):reject(probe,header(0,2,bytes(n)),raw,'begin-payload-'+str(n))
 w0=accepted(probe,begin,raw,2,0,234,0,'boundary-begin',group='boundary-setup')
 reject(probe,next_frame(0,1),w0,'next-before-owner-completion')
 reject(probe,id_frame(0,b'A'),w0,'id-in-owner-vector')
 reject(probe,header(4,0),w0,'finish-in-owner-vector')
 owner0=owner_frame(0,owner)
 for n in range(88):reject(probe,owner0,w0,'short-owner-'+str(n),SHORT,n)
 oversized(probe,owner0,w0,'oversized-output-owner')
 for offset,values in [(16,[1,MAX]),(24,[0,303,305,MAX]),(32,[0,129,MAX]),(40,[0]),(48,[0]),(72,[3,255,MAX])]:
  for bad in values:reject(probe,altered(owner0,offset,bad),w0,'owner-fields-'+str(offset)+'-'+str(bad))
 for n in (0,303,305):reject(probe,header(1,0,bytes(n)),w0,'owner-payload-'+str(n))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(owner0);bad[80]=byte
   reject(probe,bytes(bad),w0,'owner-invalid-id-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(owner0);bad[80+position]=65
  reject(probe,bytes(bad),w0,'owner-invalid-padding-'+str(position))
 for position in range(128):
  bad=bytearray(owner_frame(0,(b'A'*128,MAX,1,0,MAX,2,bytes(128))));bad[80+position]=255
  reject(probe,bytes(bad),w0,'owner-invalid-wide-id-'+str(position))
 w=accepted(probe,owner0,w0,2,1,400,0,'boundary-owner-first',group='boundary-setup')
 source=owner_frame(1,owner)
 for offset,values in [(0,[0,2]),(8,[0,2,3]),(16,[0,233,1<<61]),(24,[64,17]),(32,[0,1,7]),(40,[1]),(48,[1]),(56,[1]),(608,[0]),(616,[3]),(624,[0,1]),(632,[1,3,4,MAX])]:
  for bad in values:reject(probe,source,altered(w,offset,bad),'owner-state-'+str(offset)+'-'+str(bad))
 done=accepted(probe,source,w,2,2,566,0,'boundary-owner-second',group='boundary-setup')
 reject(probe,owner_frame(2,owner),done,'extra-owner')
 reject(probe,header(4,2),done,'finish-before-missing')
 next1=next_frame(2,1)
 for n in range(88):reject(probe,next1,done,'short-next-'+str(n),SHORT,n)
 oversized(probe,next1,done,'oversized-output-next')
 for bad in (0,2,3,4,MAX):reject(probe,next_frame(2,bad),done,'next1-index-'+str(bad))
 for n in (0,7,9):reject(probe,header(2,2,bytes(n)),done,'next-payload-'+str(n))
 w1=accepted(probe,next1,done,2,0,570,1,'boundary-next1',group='boundary-setup')
 reject(probe,owner_frame(0,owner),w1,'owner-in-id-vector')
 reject(probe,next_frame(0,2),w1,'next-before-id-completion')
 reject(probe,header(4,0),w1,'finish-before-stale')
 identifier=id_frame(0,b'A')
 for n in range(88):reject(probe,identifier,w1,'short-id-'+str(n),SHORT,n)
 oversized(probe,identifier,w1,'oversized-output-id')
 for offset,values in [(16,[1,MAX]),(24,[0,135,137,MAX]),(32,[0,129,MAX])]:
  for bad in values:reject(probe,altered(identifier,offset,bad),w1,'id-fields-'+str(offset)+'-'+str(bad))
 for n in (0,135,137):reject(probe,header(3,0,bytes(n)),w1,'id-payload-'+str(n))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(identifier);bad[40]=byte
   reject(probe,bytes(bad),w1,'id-invalid-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(identifier);bad[40+position]=65
  reject(probe,bytes(bad),w1,'id-invalid-padding-'+str(position))
 for position in range(128):
  bad=bytearray(id_frame(0,b'A'*128));bad[40+position]=255
  reject(probe,bytes(bad),w1,'id-invalid-wide-byte-'+str(position))
 first=accepted(probe,identifier,w1,2,1,575,1,'boundary-missing-first',group='boundary-setup')
 reject(probe,next_frame(0,2),first,'next-before-last-id')
 last=accepted(probe,id_frame(1,b'A'),first,2,2,580,1,'boundary-missing-second',group='boundary-setup')
 reject(probe,id_frame(2,b'A'),last,'extra-missing-id')
 for bad in (0,1,3,4,MAX):reject(probe,next_frame(0,bad),last,'next2-index-'+str(bad))
 w2=accepted(probe,next_frame(0,2),last,0,0,584,2,'boundary-next2',group='boundary-setup')
 reject(probe,id_frame(0,b'A'),w2,'extra-stale-id')
 reject(probe,header(4,0),w2,'finish-before-unavailable')
 for bad in (0,1,2,4,MAX):reject(probe,next_frame(1,bad),w2,'next3-index-'+str(bad))
 w3=accepted(probe,next_frame(1,3),w2,1,0,588,3,'boundary-next3',group='boundary-setup')
 reject(probe,header(4,0),w3,'finish-before-unavailable-completion')
 final_ready=accepted(probe,id_frame(0,b'B'),w3,1,1,593,3,'boundary-unavailable',group='boundary-setup')
 for bad in (0,1,2,3,4,MAX):reject(probe,next_frame(0,bad),final_ready,'next-after-unavailable-'+str(bad))
 finish=header(4,1)
 oversized(probe,finish,final_ready,'oversized-output-finish')
 for n in range(88):reject(probe,finish,final_ready,'short-finish-'+str(n),SHORT,n)
 for n in (1,8,128):reject(probe,header(4,1,bytes(n)),final_ready,'finish-payload-'+str(n))
 for bad in (0,2,MAX):reject(probe,header(4,bad),final_ready,'finish-progress-'+str(bad))
 expected=original_boundary_digest
 final=accepted(probe,finish,final_ready,1,1,593,3,'boundary-finish',expected,'boundary-setup')
 reject(probe,finish,final,'finish-after-finish')
 reject(probe,next_frame(0,3),final,'next-after-finish')
 reject(probe,id_frame(1,b'A'),final,'id-after-finish')
 reject(probe,owner_frame(1,owner),final,'owner-after-finish')
 for count in (0,(1<<32)-1,1<<32,(1<<63)-1,MAX):
  for target in range(4):
   reset=accepted(probe,begin_frame(count if target==0 else 0,value),final,count if target==0 else 0,0,234,0,'count-prefix-begin-'+str(target)+'-'+str(count),group='count-prefix')
   total=234
   for stage in range(1,target+1):
    total+=4;active=count if stage==target else 0
    reset=accepted(probe,next_frame(active,stage),reset,active,0,total,stage,'count-prefix-next-'+str(target)+'-'+str(stage)+'-'+str(count),group='count-prefix')
   start=64+(total-4)%64
   assert reset[start:start+4]==min(count,(1<<32)-1).to_bytes(4,'big')
 limit=(1<<61)-1
 for frame,state,total in ((source,w,limit-165),(identifier,w1,limit-4),(next1,done,limit-3)):
  synthetic=altered(altered(state,16,total),24,total%64)
  reject(probe,frame,synthetic,'canonical-byte-overflow-'+str(total))

def flow_original(probe, case, digest, label, fill=0x5A, group="original-snapshot"):
    value = case.snapshot
    prefix = (value.body_generation, value.maximum_owner_age_micros,
              value.collected_at_micros, value.expires_at_micros,
              b"".join(getattr(value, field) for field in DIGEST_FIELDS))
    owners = value.owner_summaries
    vectors = tuple(getattr(value, field) for field in VECTOR_FIELDS)
    total = 234
    work = accepted(probe, begin_frame(len(owners), prefix), bytes([fill]) * 640,
                    len(owners), 0, total, 0, label + "-begin", group=group)
    for index, owner in enumerate(owners):
        record = (owner.owner_id, owner.revision, owner.body_generation,
                  owner.observed_at_micros, owner.expires_at_micros, owner.readiness,
                  b"".join(getattr(owner, field) for field in OWNER_DIGEST_FIELDS))
        total += 165 + len(owner.owner_id)
        work = accepted(probe, owner_frame(index, record), work, len(owners), index + 1,
                        total, 0, label + "-owner-" + str(index), group=group)
    for stage, identifiers in enumerate(vectors, 1):
        total += 4
        work = accepted(probe, next_frame(len(identifiers), stage), work,
                        len(identifiers), 0, total, stage,
                        label + "-next-" + str(stage), group=group)
        for index, identifier in enumerate(identifiers):
            total += 4 + len(identifier)
            work = accepted(probe, id_frame(index, identifier), work, len(identifiers),
                            index + 1, total, stage,
                            label + "-id-" + str(stage) + "-" + str(index), group=group)
    return accepted(probe, header(4, len(vectors[2])), work, len(vectors[2]),
                    len(vectors[2]), total, 3, label + "-finish", digest, group=group), total
