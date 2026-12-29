"""Actual borrowed-buffer calls and the complete reviewed boundary cases."""
import struct
from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity
from control_digest_stream_evidence import Evidence
from control_ndu_evaluation_digest_protocol import altered

DOMAIN=b'hepta.control.ndu-plan-evaluation-binding.v1'
INVALID=(1<<32)-1;SHORT=INVALID-1;MAX=(1<<64)-1
ALPHABET=b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'
def header(op,field,payload):return struct.pack('<4Q',1,op,field,len(payload))+payload
def begin_frame(count,value):
 generation,digests=value
 assert len(digests)==96
 return header(0,count,struct.pack('<Q',generation)+digests)
def id_frame(processed,value):
 return header(1,processed,struct.pack('<Q',len(value))+value.ljust(128,b'\0'))
def next_frame(count,stage):return header(2,count,struct.pack('<Q',stage))
def finish_frame(processed,value):
 advisory,uncertainty,disposition=value
 assert len(uncertainty)==32
 return header(3,processed,struct.pack('<2Q',int(advisory is not None),len(advisory or b''))+(advisory or b'').ljust(128,b'\0')+uncertainty+struct.pack('<Q',disposition))
def accepted(probe,source,work,count,processed,total,stage,label,digest=None,group='ndu-evaluation',outlen=105):
 op=struct.unpack_from('<Q',source,8)[0];phase=2 if op==3 else 1
 expected=struct.pack('<6Q',1,op,count,processed,total,phase)+(digest if op==3 else bytes(32))+struct.pack('<Q',stage)
 got,after,nextwork=probe.invoke(source,bytes([0x6D])*outlen,work,label,group,write_output=88,write_work=640)
 assert got==88 and after[:88]==expected,(label,got,after[:88].hex(),expected.hex())
 assert nextwork[128:320]==work[128:320]
 assert struct.unpack_from('<4Q',nextwork,608)==(count,processed,5,stage)
 assert struct.unpack_from('<5Q',nextwork)==(1,phase,total,0 if phase==2 else total%64,5)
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
 value=(1,bytes(range(96)));tail=(b'R',bytes(range(32)),4);begin=begin_frame(2,value)
 for n in range(32):reject(probe,bytes(n),raw,'short-source-'+str(n))
 for n in [*range(640),641,1024,1048576]:reject(probe,begin,bytes([0x5A])*n,'work-size-'+str(n))
 for n in range(88):reject(probe,begin,raw,'short-begin-'+str(n),SHORT,n)
 oversized(probe,begin,raw,'oversized-output-begin')
 accepted(probe,begin,raw,2,0,152,0,'maximum-output-begin',group='capacity',outlen=1048576)
 for which in ('source','workspace'):
  source=bytes(1048577) if which=='source' else begin
  work=bytes(1048577) if which=='workspace' else raw;output=bytes([0x6D])*105
  got,after,nextwork=invoke_over_capacity(probe,source,output,work,'oversized-'+which)
  assert got==INVALID and after==output and nextwork==work
  probe.evidence.checked()
 for offset,values in [(0,[0,2,MAX]),(8,[4,MAX]),(24,[0,103,105,MAX]),(32,[0])]:
  for badvalue in values:reject(probe,altered(begin,offset,badvalue),raw,'begin-metadata-'+str(offset)+'-'+str(badvalue))
 for n in (0,103,105):reject(probe,header(0,2,bytes(n)),raw,'begin-payload-'+str(n))
 w0=accepted(probe,begin,raw,2,0,152,0,'boundary-begin',group='boundary-setup')
 reject(probe,next_frame(1,1),w0,'premature-next-empty')
 reject(probe,finish_frame(0,tail),w0,'premature-finish-empty')
 w=accepted(probe,id_frame(0,b'A'),w0,2,1,157,0,'boundary-first',group='boundary-setup')
 source=id_frame(1,b'A')
 for badvalue in (0,2,MAX):reject(probe,altered(source,16,badvalue),w,'stale-'+str(badvalue))
 oversized(probe,source,w,'oversized-output-id')
 reject(probe,next_frame(1,1),w,'premature-next')
 reject(probe,finish_frame(1,tail),w,'premature-finish')
 for n in range(88):reject(probe,source,w,'short-id-'+str(n),SHORT,n)
 for badvalue in (0,129,MAX):reject(probe,altered(source,32,badvalue),w,'invalid-id-size-'+str(badvalue))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(source);bad[40]=byte
   reject(probe,bytes(bad),w,'invalid-id-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(source);bad[40+position]=65
  reject(probe,bytes(bad),w,'invalid-id-padding-'+str(position))
 for position in range(128):
  bad=bytearray(id_frame(1,b'A'*128));bad[40+position]=255
  reject(probe,bytes(bad),w,'invalid-wide-vector-id-'+str(position))
 for offset,values in [(0,[0,2]),(8,[0,2,3]),(16,[0,151,1<<61]),(24,[64,30]),(32,[0,1,7]),(40,[1]),(48,[1]),(56,[1]),(608,[0]),(616,[3]),(624,[0,1]),(632,[3,MAX])]:
  for badvalue in values:reject(probe,source,altered(w,offset,badvalue),'state-'+str(offset)+'-'+str(badvalue))
 reject(probe,altered(source,24,0),w,'payload-length')
 reject(probe,header(1,1,source[32:-1]),w,'short-id-record')
 reject(probe,header(1,1,source[32:]+b'\0'),w,'long-id-record')
 done=accepted(probe,source,w,2,2,162,0,'boundary-second',group='boundary-setup')
 reject(probe,id_frame(2,b'A'),done,'extra-id')
 reject(probe,finish_frame(2,tail),done,'finish-before-rejected-vector')
 next1=next_frame(1,1)
 for n in range(88):reject(probe,next1,done,'short-next1-'+str(n),SHORT,n)
 oversized(probe,next1,done,'oversized-output-next1')
 for bad in (0,2,3,MAX):reject(probe,next_frame(1,bad),done,'next1-stage-'+str(bad))
 for n in (0,7,9):reject(probe,header(2,1,bytes(n)),done,'next1-payload-'+str(n))
 w1=accepted(probe,next1,done,1,0,166,1,'boundary-next1',group='boundary-setup')
 reject(probe,next_frame(0,2),w1,'next2-before-rejected-completion')
 reject(probe,finish_frame(0,tail),w1,'finish-before-pareto-vector')
 done1=accepted(probe,id_frame(0,b'B'),w1,1,1,171,1,'boundary-rejected-id',group='boundary-setup')
 next2=next_frame(0,2)
 for n in range(88):reject(probe,next2,done1,'short-next2-'+str(n),SHORT,n)
 oversized(probe,next2,done1,'oversized-output-next2')
 for bad in (0,1,3,MAX):reject(probe,next_frame(0,bad),done1,'next2-stage-'+str(bad))
 final_ready=accepted(probe,next2,done1,0,0,175,2,'boundary-next2',group='boundary-setup')
 for bad in (0,1,2,3,MAX):reject(probe,next_frame(0,bad),final_ready,'next-after-pareto-'+str(bad))
 reject(probe,id_frame(0,b'A'),final_ready,'extra-pareto-id')
 finish=finish_frame(0,tail);none=finish_frame(0,(None,bytes(32),0))
 for frame,kind in ((finish,'some'),(none,'none')):
  oversized(probe,frame,final_ready,'oversized-output-finish-'+kind)
  for n in range(88):reject(probe,frame,final_ready,'short-finish-'+kind+'-'+str(n),SHORT,n)
 for n in (0,183,185):reject(probe,header(3,0,bytes(n)),final_ready,'finish-payload-'+str(n))
 for bad in (1,MAX):reject(probe,altered(finish,16,bad),final_ready,'finish-progress-'+str(bad))
 for bad in (2,MAX):reject(probe,altered(finish,32,bad),final_ready,'option-flag-'+str(bad))
 for bad in (0,129,MAX):reject(probe,altered(finish,40,bad),final_ready,'some-length-'+str(bad))
 for bad in (1,128,MAX):reject(probe,altered(none,40,bad),final_ready,'none-length-'+str(bad))
 for bad in (5,255,256,MAX):reject(probe,altered(finish,208,bad),final_ready,'disposition-'+str(bad))
 for position in range(128):
  bad=bytearray(none);bad[48+position]=65
  reject(probe,bytes(bad),final_ready,'none-nonzero-slot-'+str(position))
  wide=bytearray(finish_frame(0,(b'R'*128,bytes(32),0)));wide[48+position]=255
  reject(probe,bytes(wide),final_ready,'some-invalid-wide-byte-'+str(position))
 for byte in range(256):
  if byte not in ALPHABET:
   bad=bytearray(finish);bad[48]=byte
   reject(probe,bytes(bad),final_ready,'some-invalid-byte-'+str(byte))
 for position in range(1,128):
  bad=bytearray(finish);bad[48+position]=65
  reject(probe,bytes(bad),final_ready,'some-invalid-padding-'+str(position))
 expected=original_boundary_digest
 final=accepted(probe,finish,final_ready,0,0,214,2,'boundary-final',expected,'boundary-setup')
 reject(probe,finish,final,'finish-after-finish')
 reject(probe,next_frame(0,2),final,'next-after-finish')
 reject(probe,id_frame(0,b'A'),final,'id-after-finish')
 for count in (0,(1<<32)-1,1<<32,(1<<63)-1,MAX):
  for target in range(3):
   reset=accepted(probe,begin_frame(count if target==0 else 0,value),final,count if target==0 else 0,0,152,0,'count-prefix-begin-'+str(target)+'-'+str(count),group='count-prefix')
   total=152
   for stage in range(1,target+1):
    total+=4;active=count if stage==target else 0
    reset=accepted(probe,next_frame(active,stage),reset,active,0,total,stage,'count-prefix-next-'+str(target)+'-'+str(stage)+'-'+str(count),group='count-prefix')
   start=64+(total-4)%64
   assert reset[start:start+4]==min(count,(1<<32)-1).to_bytes(4,'big')
 limit=(1<<61)-1
 for frame,state,total in ((source,w,limit-2),(next1,done,limit-3),(finish,final_ready,limit-38),(none,final_ready,limit-33)):
  synthetic=altered(altered(state,16,total),24,total%64)
  reject(probe,frame,synthetic,'canonical-byte-overflow-'+str(total))

def flow_original(probe, case, digest, label, fill=0x5A, group="original-ndu-evaluation"):
    value = case.evaluation
    prefix = (value.body_generation, value.objective_digest
              + value.evaluation_policy_digest + value.evaluation_digest)
    vectors = (value.evaluated_candidate_ids, value.rejected_candidate_ids,
               value.pareto_candidate_ids)
    total = 152
    workspace = accepted(probe, begin_frame(len(vectors[0]), prefix),
                         bytes([fill]) * 640, len(vectors[0]), 0, total, 0,
                         label + "-begin", group=group)
    for stage, identifiers in enumerate(vectors):
        if stage:
            total += 4
            workspace = accepted(probe, next_frame(len(identifiers), stage),
                                 workspace, len(identifiers), 0, total, stage,
                                 label + "-next-" + str(stage), group=group)
        for position, identifier in enumerate(identifiers):
            total += 4 + len(identifier)
            workspace = accepted(probe, id_frame(position, identifier), workspace,
                                 len(identifiers), position + 1, total, stage,
                                 label + "-id-" + str(stage) + "-" + str(position), group=group)
    tail = (value.advisory_candidate_id, value.uncertainty_digest, value.disposition)
    total += 34 + (0 if tail[0] is None else 4 + len(tail[0]))
    return accepted(probe, finish_frame(len(vectors[2]), tail), workspace,
                    len(vectors[2]), len(vectors[2]), total, 2,
                    label + "-finish", digest, group)
