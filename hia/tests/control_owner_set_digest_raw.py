"""Actual borrowed-buffer calls and the reviewed original boundary cases."""
from collections import Counter
import hashlib
import json
import struct
import threading
import zlib

from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity
from control_owner_set_digest_protocol import altered

class Evidence:
    def __init__(self, directory):
        self.data = (directory / "native-buffers.zlib.bin").open("xb")
        self.rows = (directory / "native-calls.jsonl").open("x")
        self.index = {}
        self.lock = threading.Lock()
        self.counts = Counter()
        self.verified = 0

    def put(self, raw):
        digest = hashlib.sha256(raw).hexdigest()
        key = (len(raw), digest)
        if key not in self.index:
            packed = zlib.compress(raw, 1)
            assert zlib.decompress(packed) == raw
            self.index[key] = dict(offset=self.data.tell(), bytes=len(raw), sha256=digest,
                encoding="zlib", stored_bytes=len(packed),
                stored_sha256=hashlib.sha256(packed).hexdigest())
            self.data.write(packed)
        return self.index[key]

    def record(self, row, buffers):
        with self.lock:
            row["buffers"] = {name: self.put(raw) for name, raw in buffers.items()}
            self.rows.write(json.dumps(row, sort_keys=True) + "\n")
            self.rows.flush()
            self.data.flush()
            self.counts[row["group"]] += 1

    def checked(self):
        with self.lock:
            self.verified += 1

    def close(self):
        self.data.close()
        self.rows.close()

DOMAIN=b'hepta.control.required-owner-set.v1'
INVALID=(1<<32)-1;SHORT=INVALID-1
ALPHABET=b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:'
def request(op,field,payload=b''):
 return struct.pack('<4Q',1,op,field,len(payload))+payload
def accepted(probe,op,count,processed,total,work,payload,label,digest=None,group='owner-list',outlen=105):
 field=count if op==0 else processed
 wanted_processed=0 if op==0 else processed+(op==1)
 wanted_total=39 if op==0 else total+(4+len(payload) if op==1 else 0)
 phase=2 if op==2 else 1
 expected=struct.pack('<6Q',1,op,count,wanted_processed,wanted_total,phase)+(digest if op==2 else bytes(32))+bytes(8)
 got,after,nextwork=probe.invoke(request(op,field,payload),bytes([0x6D])*outlen,work,label,group,write_output=88,write_work=640)
 assert got==88 and after[:88]==expected,(label,got,after[:88].hex(),expected.hex())
 assert nextwork[128:320]==work[128:320]
 assert struct.unpack_from('<4Q',nextwork,608)==(count,wanted_processed,1,0)
 assert struct.unpack_from('<5Q',nextwork)==(1,phase,wanted_total,0 if phase==2 else wanted_total%64,1)
 assert nextwork[40:64]==bytes(24)
 probe.evidence.checked()
 return nextwork,wanted_processed,wanted_total
def canonical(owners):
 return DOMAIN+min(len(owners),(1<<32)-1).to_bytes(4,'big')+b''.join(len(x).to_bytes(4,'big')+x for x in owners)
def flow(probe,owners,label,fill=0x5A,group='owner-list'):
 w,p,t=accepted(probe,0,len(owners),0,0,bytes([fill])*640,b'',label+'-begin',group=group)
 for i,item in enumerate(owners):
  w,p,t=accepted(probe,1,len(owners),p,t,w,item,label+'-owner-'+str(i),group=group)
 digest=hashlib.sha256(canonical(owners)).digest()
 w,p,t=accepted(probe,2,len(owners),p,t,w,b'',label+'-finish',digest,group)
 return w,p,t
def reject(probe,src,work,label,expected=INVALID,outlen=101):
 output=bytes([0x6D])*outlen
 got,after,nextwork=probe.invoke(src,output,work,label,'rejection',write_output=0,write_work=0)
 assert got==expected and after==output and nextwork==work,(label,got,expected)
 probe.evidence.checked()

def oversized(probe,source,work,label):
 output=bytes([0x6D])*1048577
 got,after,nextwork=invoke_over_capacity(probe,source,output,work,label)
 assert got==INVALID and after==output and nextwork==work
 probe.evidence.checked()

def boundaries(probe):
 raw=bytes((i*37+11)%256 for i in range(640))
 begin=request(0,2)
 oversized(probe,begin,raw,'oversized-output-begin')
 accepted(probe,0,2,0,0,raw,b'','maximum-output-begin',group='capacity',outlen=1048576)
 for which in ('source','workspace'):
  source=bytes(1048577) if which=='source' else begin
  work=bytes(1048577) if which=='workspace' else raw
  output=bytes([0x6D])*105
  got,after,nextwork=invoke_over_capacity(probe,source,output,work,'oversized-'+which)
  assert got==INVALID and after==output and nextwork==work
  probe.evidence.checked()
 for n in range(32):reject(probe,bytes(n),raw,'short-source-'+str(n))
 for n in [*range(640),641,1024,1048576]:reject(probe,begin,bytes([0x5A])*n,'work-size-'+str(n))
 for n in range(88):reject(probe,begin,raw,'short-begin-'+str(n),SHORT,n)
 for offset,values in [(0,[0,2,(1<<64)-1]),(8,[3,(1<<64)-1]),(24,[1,128,(1<<64)-1])]:
  for value in values:reject(probe,altered(begin,offset,value),raw,'header-'+str(offset)+'-'+str(value))
 reject(probe,request(0,2,b'A'),raw,'begin-payload')
 w,p,t=accepted(probe,0,2,0,0,raw,b'','boundary-begin',group='boundary-setup')
 reject(probe,request(2,0),w,'premature-finish-empty')
 w,p,t=accepted(probe,1,2,p,t,w,b'A','boundary-first',group='boundary-setup')
 for value in (0,2,(1<<64)-1):reject(probe,request(1,value,b'A'),w,'stale-'+str(value))
 oversized(probe,request(1,p,b'B'),w,'oversized-output-owner')
 reject(probe,request(2,p),w,'premature-finish')
 for n in range(88):reject(probe,request(1,p,b'B'),w,'short-owner-'+str(n),SHORT,n)
 for size in (0,129):reject(probe,request(1,p,b'A'*size),w,'invalid-id-size-'+str(size))
 for byte in range(256):
  if byte not in ALPHABET:reject(probe,request(1,p,bytes([byte])),w,'invalid-id-byte-'+str(byte))
 for pos in range(128):
  bad=b'A'*pos+b'\xff'+b'A'*(127-pos)
  reject(probe,request(1,p,bad),w,'wide-invalid-'+str(pos))
 for offset,values in [(0,[0,2]),(8,[0,2,3]),(16,[0,38,1<<61]),(24,[64,(t+1)%64]),(32,[0,2]),(40,[1]),(48,[1]),(56,[1]),(608,[0]),(616,[3]),(624,[0,2]),(632,[1])]:
  for value in values:reject(probe,request(1,p,b'B'),altered(w,offset,value),'state-'+str(offset)+'-'+str(value))
 reject(probe,altered(request(1,p,b'B'),24,0),w,'payload-length')
 done,dp,dt=accepted(probe,1,2,p,t,w,b'B','boundary-second',group='boundary-setup')
 oversized(probe,request(2,dp),done,'oversized-output-finish')
 reject(probe,request(1,dp,b'C'),done,'extra-owner')
 for n in range(88):reject(probe,request(2,dp),done,'short-finish-'+str(n),SHORT,n)
 reject(probe,request(2,dp,b'X'),done,'finish-payload')
 final,fp,ft=accepted(probe,2,2,dp,dt,done,b'','boundary-final',hashlib.sha256(canonical([b'A',b'B'])).digest(),'boundary-setup')
 reject(probe,request(1,fp,b'C'),final,'owner-after-finish')
 reject(probe,request(2,fp),final,'finish-after-finish')
 for count in (0,(1<<32)-1,1<<32,(1<<63)-1,(1<<64)-1):
  reset,_,_=accepted(probe,0,count,0,0,final,b'','full-width-count-'+str(count),group='count-prefix')
  assert reset[99:103]==min(count,(1<<32)-1).to_bytes(4,'big')
 synthetic=altered(altered(w,16,(1<<61)-2),24,62)
 reject(probe,request(1,p,b'B'),synthetic,'canonical-byte-overflow')
