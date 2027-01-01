"""Actual borrowed-buffer calls and the complete reviewed boundary cases."""
import struct
from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity
from control_digest_stream_evidence import Evidence
from control_grant_request_digest_protocol import altered

DOMAIN=b'hepta.control.grant-request-set.v1'
INVALID=(1<<32)-1;SHORT=INVALID-1;MAX=(1<<64)-1
ALPHABET=b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'
def header(op,field,payload):
 return struct.pack('<4Q',1,op,field,len(payload))+payload
def grant_frame(processed,item):
 a,b,digests,expires=item
 assert len(digests)==160
 return header(1,processed,struct.pack('<3Q',len(a),len(b),expires)+a.ljust(128,b'\0')+b.ljust(128,b'\0')+digests)
def accepted(probe,op,count,processed,total,work,value,label,digest=None,group='request-set',outlen=105):
 source=header(0,count,value) if op==0 else grant_frame(processed,value) if op==1 else header(2,processed,b'')
 wanted_processed=0 if op==0 else processed+(op==1)
 wanted_total=70 if op==0 else total+(176+len(value[0])+len(value[1]) if op==1 else 0)
 phase=2 if op==2 else 1
 expected=struct.pack('<6Q',1,op,count,wanted_processed,wanted_total,phase)+(digest if op==2 else bytes(32))+bytes(8)
 got,after,nextwork=probe.invoke(source,bytes([0x6D])*outlen,work,label,group,write_output=88,write_work=640)
 assert got==88 and after[:88]==expected,(label,got,after[:88].hex(),expected.hex())
 assert nextwork[128:320]==work[128:320]
 assert struct.unpack_from('<4Q',nextwork,608)==(count,wanted_processed,7,0)
 assert struct.unpack_from('<5Q',nextwork)==(1,phase,wanted_total,0 if phase==2 else wanted_total%64,7)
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
 raw=bytes((i*37+11)%256 for i in range(640));receipt=bytes(range(32))
 begin=header(0,2,receipt);item=(b'A',b'B',bytes(range(160)),MAX)
 for n in range(32):reject(probe,bytes(n),raw,'short-source-'+str(n))
 for n in [*range(640),641,1024,1048576]:reject(probe,begin,bytes([0x5A])*n,'work-size-'+str(n))
 for n in range(88):reject(probe,begin,raw,'short-begin-'+str(n),SHORT,n)
 oversized(probe,begin,raw,'oversized-output-begin')
 accepted(probe,0,2,0,0,raw,receipt,'maximum-output-begin',group='capacity',outlen=1048576)
 for which in ('source','workspace'):
  source=bytes(1048577) if which=='source' else begin
  work=bytes(1048577) if which=='workspace' else raw;output=bytes([0x6D])*105
  got,after,nextwork=invoke_over_capacity(probe,source,output,work,'oversized-'+which)
  assert got==INVALID and after==output and nextwork==work
  probe.evidence.checked()
 for offset,values in [(0,[0,2,MAX]),(8,[3,MAX]),(24,[0,31,33,440,MAX])]:
  for value in values:reject(probe,altered(begin,offset,value),raw,'header-'+str(offset)+'-'+str(value))
 for n in (0,31,33):reject(probe,header(0,2,bytes(n)),raw,'begin-payload-'+str(n))
 w,p,t=accepted(probe,0,2,0,0,raw,receipt,'boundary-begin',group='boundary-setup')
 reject(probe,header(2,0,b''),w,'premature-empty')
 w,p,t=accepted(probe,1,2,p,t,w,item,'boundary-first',group='boundary-setup')
 source=grant_frame(p,item)
 for value in (0,2,MAX):reject(probe,altered(source,16,value),w,'stale-'+str(value))
 oversized(probe,source,w,'oversized-output-grant')
 reject(probe,header(2,p,b''),w,'premature-finish')
 for n in range(88):reject(probe,source,w,'short-grant-'+str(n),SHORT,n)
 for offset in (32,40):
  for value in (0,129,MAX):reject(probe,altered(source,offset,value),w,'invalid-id-size-'+str(offset)+'-'+str(value))
 for offset in (56,184):
  for byte in range(256):
   if byte not in ALPHABET:
    bad=bytearray(source);bad[offset]=byte
    reject(probe,bytes(bad),w,'invalid-id-byte-'+str(offset)+'-'+str(byte))
  for position in range(1,128):
   bad=bytearray(source);bad[offset+position]=65
   reject(probe,bytes(bad),w,'invalid-id-padding-'+str(offset)+'-'+str(position))
 wide=grant_frame(p,(b'A'*128,b'B'*128,bytes(160),0))
 for offset in (56,184):
  for position in range(128):
   bad=bytearray(wide);bad[offset+position]=255
   reject(probe,bytes(bad),w,'invalid-wide-id-'+str(offset)+'-'+str(position))
 for offset,values in [(0,[0,2]),(8,[0,2,3]),(16,[0,69,1<<61]),(24,[64,(t+1)%64]),(32,[0,1,8]),(40,[1]),(48,[1]),(56,[1]),(608,[0]),(616,[3]),(624,[0,1]),(632,[1])]:
  for value in values:reject(probe,source,altered(w,offset,value),'state-'+str(offset)+'-'+str(value))
 reject(probe,altered(source,24,0),w,'payload-length')
 reject(probe,header(1,p,source[32:-1]),w,'short-grant-record')
 reject(probe,header(1,p,source[32:]+b'\0'),w,'long-grant-record')
 done,dp,dt=accepted(probe,1,2,p,t,w,item,'boundary-second',group='boundary-setup')
 reject(probe,grant_frame(dp,item),done,'extra-grant')
 oversized(probe,header(2,dp,b''),done,'oversized-output-finish')
 for n in range(88):reject(probe,header(2,dp,b''),done,'short-finish-'+str(n),SHORT,n)
 reject(probe,header(2,dp,b'X'),done,'finish-payload')
 final,fp,ft=accepted(probe,2,2,dp,dt,done,None,'boundary-final',original_boundary_digest,'boundary-setup')
 reject(probe,grant_frame(fp,item),final,'grant-after-finish')
 reject(probe,header(2,fp,b''),final,'finish-after-finish')
 for count in (0,(1<<32)-1,1<<32,(1<<63)-1,MAX):
  reset,_,_=accepted(probe,0,count,0,0,final,receipt,'full-width-count-'+str(count),group='count-prefix')
  assert reset[66:70]==min(count,(1<<32)-1).to_bytes(4,'big')
 total=(1<<61)-101
 synthetic=altered(altered(w,16,total),24,total%64)
 reject(probe,source,synthetic,'canonical-byte-overflow')


def flow_original(probe, case, digest, label, fill=0x5A, group="original-grant-requests"):
    workspace, processed, total = accepted(
        probe, 0, len(case.requests), 0, 0, bytes([fill]) * 640,
        case.plan_receipt_digest, label + "-begin", group=group)
    for index, grant in enumerate(case.requests):
        value = (grant.operation_id, grant.candidate_id,
                 grant.plan_digest + grant.final_payload_digest + grant.objective_digest
                 + grant.snapshot_digest + grant.revocation_frontier_digest,
                 grant.expires_at_micros)
        workspace, processed, total = accepted(
            probe, 1, len(case.requests), processed, total, workspace, value,
            label + "-grant-" + str(index), group=group)
    return accepted(probe, 2, len(case.requests), processed, total, workspace, None,
                    label + "-finish", digest, group)
