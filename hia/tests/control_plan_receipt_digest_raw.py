"""Actual borrowed-buffer calls and all original plan-receipt ABI boundaries."""
import struct

from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity
from control_digest_stream_evidence import Evidence
from control_plan_receipt_digest_protocol import altered
from control_plan_receipt_digest_cases import BEGIN_DIGEST_FIELDS, FINISH_DIGEST_FIELDS

INVALID = (1 << 32) - 1
SHORT = INVALID - 1
MAX = (1 << 64) - 1
ALPHABET = b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'

def header(op,field,payload):return struct.pack('<4Q',1,op,field,len(payload))+payload

def begin_frame(count,value):
 plan,generation,digests=value
 assert len(digests)==256
 return header(0,count,struct.pack('<2Q',len(plan),generation)+plan.ljust(128,b'\0')+digests)

def id_frame(processed,value):
 return header(1,processed,struct.pack('<Q',len(value))+value.ljust(128,b'\0'))

def finish_frame(processed,value):
 expiry,disposition,search,chosen_id,chosen_digest,digests=value
 assert len(digests)==128 and (chosen_digest is None or len(chosen_digest)==32)
 payload=struct.pack('<6Q',expiry,disposition,search,int(chosen_id is not None),len(chosen_id or b''),int(chosen_digest is not None))
 return header(2,processed,payload+(chosen_id or b'').ljust(128,b'\0')+(chosen_digest if chosen_digest is not None else bytes(32))+digests)

def tail_size(value):return 140+(0 if value[3] is None else 4+len(value[3]))+(0 if value[4] is None else 32)

def accepted(probe,op,count,processed,total,work,value,label,digest=None,group='plan-receipt',outlen=105):
 source=begin_frame(count,value) if op==0 else id_frame(processed,value) if op==1 else finish_frame(processed,value)
 wanted_processed=0 if op==0 else processed+(op==1)
 wanted_total=310+len(value[0]) if op==0 else total+(4+len(value) if op==1 else tail_size(value))
 phase=2 if op==2 else 1
 expected=struct.pack('<6Q',1,op,count,wanted_processed,wanted_total,phase)+(digest if op==2 else bytes(32))+bytes(8)
 got,after,nextwork=probe.invoke(source,bytes([0x6D])*outlen,work,label,group,write_output=88,write_work=640)
 assert got==88 and after[:88]==expected,(label,got,after[:88].hex(),expected.hex())
 assert nextwork[128:320]==work[128:320]
 assert struct.unpack_from('<4Q',nextwork,608)==(count,wanted_processed,6,0)
 assert struct.unpack_from('<5Q',nextwork)==(1,phase,wanted_total,0 if phase==2 else wanted_total%64,6)
 assert nextwork[40:64]==bytes(24)
 probe.evidence.checked()
 return nextwork,wanted_processed,wanted_total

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
 value=(b'P',1,bytes(range(256)));begin=begin_frame(2,value)
 tail=(MAX,4,3,b'C',bytes(range(32)),bytes(range(128)))
 for n in range(32):reject(probe,bytes(n),raw,'short-source-'+str(n))
 for n in [*range(640),641,1024,1048576]:reject(probe,begin,bytes([0x5A])*n,'work-size-'+str(n))
 for n in range(88):reject(probe,begin,raw,'short-begin-'+str(n),SHORT,n)
 oversized(probe,begin,raw,'oversized-output-begin')
 accepted(probe,0,2,0,0,raw,value,'maximum-output-begin',group='capacity',outlen=1048576)
 for which in ('source','workspace'):
  source=bytes(1048577) if which=='source' else begin
  work=bytes(1048577) if which=='workspace' else raw;output=bytes([0x6D])*105
  got,after,nextwork=invoke_over_capacity(probe,source,output,work,'oversized-'+which)
  assert got==INVALID and after==output and nextwork==work
  probe.evidence.checked()
 for offset,values in [(0,[0,2,MAX]),(8,[3,MAX]),(24,[0,399,401,MAX]),(32,[0,129,MAX]),(40,[0])]:
  for badvalue in values:reject(probe,altered(begin,offset,badvalue),raw,'begin-metadata-'+str(offset)+'-'+str(badvalue))
 for n in (0,399,401):reject(probe,header(0,2,bytes(n)),raw,'begin-payload-'+str(n))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(begin);bad[48]=byte
   reject(probe,bytes(bad),raw,'invalid-plan-id-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(begin);bad[48+position]=65
  reject(probe,bytes(bad),raw,'invalid-plan-id-padding-'+str(position))
 w,p,t=accepted(probe,0,2,0,0,raw,value,'boundary-begin',group='boundary-setup')
 reject(probe,finish_frame(0,tail),w,'premature-empty')
 w,p,t=accepted(probe,1,2,p,t,w,b'A','boundary-first',group='boundary-setup')
 source=id_frame(p,b'A')
 for badvalue in (0,2,MAX):reject(probe,altered(source,16,badvalue),w,'stale-'+str(badvalue))
 oversized(probe,source,w,'oversized-output-id')
 reject(probe,finish_frame(p,tail),w,'premature-finish')
 for n in range(88):reject(probe,source,w,'short-id-'+str(n),SHORT,n)
 for badvalue in (0,129,MAX):reject(probe,altered(source,32,badvalue),w,'invalid-id-size-'+str(badvalue))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(source);bad[40]=byte
   reject(probe,bytes(bad),w,'invalid-id-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(source);bad[40+position]=65
  reject(probe,bytes(bad),w,'invalid-id-padding-'+str(position))
 for frame,offset,state in ((begin_frame(2,(b'P'*128,1,bytes(256))),48,raw),(id_frame(p,b'A'*128),40,w)):
  for position in range(128):
   bad=bytearray(frame);bad[offset+position]=255
   reject(probe,bytes(bad),state,'invalid-wide-id-'+str(offset)+'-'+str(position))
 for offset,values in [(0,[0,2]),(8,[0,2,3]),(16,[0,310,1<<61]),(24,[64,(t+1)%64]),(32,[0,1,7]),(40,[1]),(48,[1]),(56,[1]),(608,[0]),(616,[3]),(624,[0,1]),(632,[1])]:
  for badvalue in values:reject(probe,source,altered(w,offset,badvalue),'state-'+str(offset)+'-'+str(badvalue))
 reject(probe,altered(source,24,0),w,'payload-length')
 reject(probe,header(1,p,source[32:-1]),w,'short-id-record')
 reject(probe,header(1,p,source[32:]+b'\0'),w,'long-id-record')
 done,dp,dt=accepted(probe,1,2,p,t,w,b'A','boundary-second',group='boundary-setup')
 reject(probe,id_frame(dp,b'A'),done,'extra-id')
 finish=finish_frame(dp,tail)
 oversized(probe,finish,done,'oversized-output-finish')
 for n in range(88):reject(probe,finish,done,'short-finish-'+str(n),SHORT,n)
 for n in (0,335,337):reject(probe,header(2,dp,bytes(n)),done,'finish-payload-'+str(n))
 for offset,values in [(16,[0,1,3,MAX]),(24,[0,335,337,MAX]),(40,[5,255,MAX]),(48,[4,255,MAX]),(56,[0,2,MAX]),(64,[0,129,MAX]),(72,[0,2,MAX])]:
  for bad in values:reject(probe,altered(finish,offset,bad),done,'finish-field-'+str(offset)+'-'+str(bad))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(finish);bad[80]=byte
   reject(probe,bytes(bad),done,'chosen-id-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(finish);bad[80+position]=65
  reject(probe,bytes(bad),done,'chosen-id-padding-'+str(position))
 wide_tail=(MAX,4,3,b'A'*128,bytes(32),bytes(128))
 wide_finish=finish_frame(dp,wide_tail)
 for position in range(128):
  bad=bytearray(wide_finish);bad[80+position]=255
  reject(probe,bytes(bad),done,'chosen-wide-id-'+str(position))
 none_tail=(0,0,0,None,None,bytes(128));none_finish=finish_frame(dp,none_tail)
 for position in range(128):
  bad=bytearray(none_finish);bad[80+position]=65
  reject(probe,bytes(bad),done,'none-id-padding-'+str(position))
 for position in range(32):
  bad=bytearray(none_finish);bad[208+position]=1
  reject(probe,bytes(bad),done,'none-digest-padding-'+str(position))
 for bad in (1,128,MAX):reject(probe,altered(none_finish,64,bad),done,'none-id-length-'+str(bad))
 reject(probe,altered(none_finish,56,1),done,'some-empty-id')
 expected=original_boundary_digest
 accepted(probe,2,2,dp,dt,done,tail,'maximum-output-finish',expected,'capacity',1048576)
 final,fp,ft=accepted(probe,2,2,dp,dt,done,tail,'boundary-final',expected,'boundary-setup')
 reject(probe,id_frame(fp,b'A'),final,'id-after-finish')
 reject(probe,finish_frame(fp,tail),final,'finish-after-finish')
 for count in (0,(1<<32)-1,1<<32,(1<<63)-1,MAX):
  reset,_,total=accepted(probe,0,count,0,0,final,value,'full-width-count-'+str(count),group='count-prefix')
  start=64+(total-4)%64
  assert reset[start:start+4]==min(count,(1<<32)-1).to_bytes(4,'big')
 limit=(1<<61)-1
 for frame,state,total in ((source,w,limit-4),(finish,done,limit-tail_size(tail)+1),(none_finish,done,limit-tail_size(none_tail)+1),(wide_finish,done,limit-tail_size(wide_tail)+1)):
  synthetic=altered(altered(state,16,total),24,total%64)
  reject(probe,frame,synthetic,'canonical-byte-overflow-'+str(total))

def flow_original(probe, case, digest, label, fill=0x5A, group="original-receipt"):
    receipt = case.receipt
    value = (receipt.plan_id, receipt.body_generation,
             b"".join(getattr(receipt, name) for name in BEGIN_DIGEST_FIELDS))
    identifiers = receipt.resource_rejected_candidate_ids
    tail = (receipt.expires_at_micros, receipt.evaluation_disposition,
            receipt.search_disclosure, receipt.chosen_candidate_id,
            receipt.chosen_plan_digest,
            b"".join(getattr(receipt, name) for name in FINISH_DIGEST_FIELDS))
    workspace, processed, total = accepted(
        probe, 0, len(identifiers), 0, 0, bytes([fill]) * 640, value,
        label + "-begin", group=group)
    for index, identifier in enumerate(identifiers):
        workspace, processed, total = accepted(
            probe, 1, len(identifiers), processed, total, workspace, identifier,
            label + "-id-" + str(index), group=group)
    return accepted(probe, 2, len(identifiers), processed, total, workspace, tail,
                    label + "-finish", digest, group)
