"""Actual borrowed-buffer calls and the complete reviewed boundary cases."""
import struct
from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity
from control_digest_stream_evidence import Evidence
from control_prepared_plan_digest_protocol import altered

DOMAIN=b'hepta.control.prepared-plan.v1'
INVALID=(1<<32)-1;SHORT=INVALID-1;MAX=(1<<64)-1
ALPHABET=b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'
def header(op,field,payload):return struct.pack('<4Q',1,op,field,len(payload))+payload
def begin_frame(count,value):
 plan,generation,digests=value
 assert len(digests)==256
 return header(0,count,struct.pack('<2Q',len(plan),generation)+plan.ljust(128,b'\0')+digests)
def id_frame(processed,value):
 return header(1,processed,struct.pack('<Q',len(value))+value.ljust(128,b'\0'))
def accepted(probe,op,count,processed,total,work,value,label,digest=None,group='prepared-plan',outlen=105):
 source=begin_frame(count,value) if op==0 else id_frame(processed,value) if op==1 else header(2,processed,struct.pack('<Q',value))
 wanted_processed=0 if op==0 else processed+(op==1)
 wanted_total=302+len(value[0]) if op==0 else total+(4+len(value) if op==1 else 8)
 phase=2 if op==2 else 1
 expected=struct.pack('<6Q',1,op,count,wanted_processed,wanted_total,phase)+(digest if op==2 else bytes(32))+bytes(8)
 got,after,nextwork=probe.invoke(source,bytes([0x6D])*outlen,work,label,group,write_output=88,write_work=640)
 assert got==88 and after[:88]==expected,(label,got,after[:88].hex(),expected.hex())
 assert nextwork[128:320]==work[128:320]
 assert struct.unpack_from('<4Q',nextwork,608)==(count,wanted_processed,4,0)
 assert struct.unpack_from('<5Q',nextwork)==(1,phase,wanted_total,0 if phase==2 else wanted_total%64,4)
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
 reject(probe,header(2,0,struct.pack('<Q',0)),w,'premature-empty')
 w,p,t=accepted(probe,1,2,p,t,w,b'A','boundary-first',group='boundary-setup')
 source=id_frame(p,b'A')
 for badvalue in (0,2,MAX):reject(probe,altered(source,16,badvalue),w,'stale-'+str(badvalue))
 oversized(probe,source,w,'oversized-output-id')
 reject(probe,header(2,p,struct.pack('<Q',0)),w,'premature-finish')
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
 for offset,values in [(0,[0,2]),(8,[0,2,3]),(16,[0,302,1<<61]),(24,[64,(t+1)%64]),(32,[0,1,7]),(40,[1]),(48,[1]),(56,[1]),(608,[0]),(616,[3]),(624,[0,1]),(632,[1])]:
  for badvalue in values:reject(probe,source,altered(w,offset,badvalue),'state-'+str(offset)+'-'+str(badvalue))
 reject(probe,altered(source,24,0),w,'payload-length')
 reject(probe,header(1,p,source[32:-1]),w,'short-id-record')
 reject(probe,header(1,p,source[32:]+b'\0'),w,'long-id-record')
 done,dp,dt=accepted(probe,1,2,p,t,w,b'A','boundary-second',group='boundary-setup')
 reject(probe,id_frame(dp,b'A'),done,'extra-id')
 finish=header(2,dp,struct.pack('<Q',MAX))
 oversized(probe,finish,done,'oversized-output-finish')
 for n in range(88):reject(probe,finish,done,'short-finish-'+str(n),SHORT,n)
 for n in (0,7,9):reject(probe,header(2,dp,bytes(n)),done,'finish-payload-'+str(n))
 final,fp,ft=accepted(probe,2,2,dp,dt,done,MAX,'boundary-final',original_boundary_digest,'boundary-setup')
 reject(probe,id_frame(fp,b'A'),final,'id-after-finish')
 reject(probe,header(2,fp,struct.pack('<Q',MAX)),final,'finish-after-finish')
 for count in (0,(1<<32)-1,1<<32,(1<<63)-1,MAX):
  reset,_,_=accepted(probe,0,count,0,0,final,value,'full-width-count-'+str(count),group='count-prefix')
  assert reset[107:111]==min(count,(1<<32)-1).to_bytes(4,'big')
 for frame,state,total in ((source,w,(1<<61)-3),(finish,done,(1<<61)-8)):
  synthetic=altered(altered(state,16,total),24,total%64)
  reject(probe,frame,synthetic,'canonical-byte-overflow-'+str(total))

def flow_original(probe, case, digest, label, fill=0x5A, group="original-prepared-plan"):
    prepared = case.prepared
    identifiers = prepared.resource_rejected_candidate_ids
    value = (prepared.plan_id, prepared.body_generation,
             prepared.objective_digest + prepared.configuration_digest
             + prepared.revocation_frontier_digest + prepared.snapshot_digest
             + prepared.evaluation_policy_digest + prepared.resource_profile_digest
             + prepared.source_candidate_set_digest + prepared.candidate_set_digest)
    workspace, processed, total = accepted(
        probe, 0, len(identifiers), 0, 0, bytes([fill]) * 640,
        value, label + "-begin", group=group)
    for index, identifier in enumerate(identifiers):
        workspace, processed, total = accepted(
            probe, 1, len(identifiers), processed, total, workspace, identifier,
            label + "-id-" + str(index), group=group)
    return accepted(probe, 2, len(identifiers), processed, total, workspace,
                    prepared.expires_at_micros, label + "-finish", digest, group)
