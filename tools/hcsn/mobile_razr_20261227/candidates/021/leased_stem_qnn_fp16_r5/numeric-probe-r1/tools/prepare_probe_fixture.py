#!/usr/bin/env python3
"""Derive a new phone reference sidecar from immutable F64 oracle features.
This is not the separate 41-row historical phone fixture or a new training run.
"""
import argparse, hashlib, json, math, os, pathlib, struct

FIXTURE_SHA="2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac"
HEAD_SHA="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
CASES=[("zero_inputs_zero_elapsed",128),("signed_coordinate_impulses",64),("dense_bounded_synthetic",256),("elapsed_and_receipt_edges",64),("receipt_frontier_with_zero_elapsed",64),("long_continuous_trajectory",768)]
def pin(p):
 b=p.read_bytes()
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def parse(data):
 assert len(data)==4854762 and hashlib.sha256(data).hexdigest()==FIXTURE_SHA
 at=0
 def take(fmt):
  nonlocal at
  size=struct.calcsize(fmt)
  assert at+size<=len(data)
  r=struct.unpack_from(fmt,data,at);at+=size
  return r
 assert take("<8sI2d")== (b"HCSNREF1",6,3e-12,3e-12)
 events=[]
 for expected_name,count in CASES:
  n=take("<I")[0];assert 1<=n<=128
  name=take("<%ds"%n)[0].decode("ascii")
  assert name==expected_name and take("<I")[0]==count
  physical=0.;receipt=0;receipt_cursor=-1
  for e in range(count):
   x=take("<32d"); elapsed=take("<d")[0]; y=take("<28d");state=take("<316d");features=take("<71d")
   cursor,stamp,actual_receipt,actual_receipt_cursor=take("<qdiq")
   assert all(math.isfinite(v) for v in (*x,elapsed,*y,*state,*features,stamp))
   assert all(abs(v)<=1 for v in x) and x[0] in (-1.,0.,1.) and 0<=elapsed<=1e6
   physical+=elapsed
   if x[0]!=0:receipt=int(x[0]);receipt_cursor=e
   assert cursor==e+1 and stamp==physical and actual_receipt==receipt and actual_receipt_cursor==receipt_cursor
   assert features[68]==receipt and features[69]==(receipt==0) and features[70]==1.
   assert all(-1.000001<=v<=1.000001 for v in state[:128]) and all(0<=v<=1 for v in state[128:256])
   events.append((name,e,x,elapsed,y,state,features,cursor,stamp,receipt,receipt_cursor))
 assert at==len(data) and len(events)==1344
 return events
def create(path,data):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def main():
 a=argparse.ArgumentParser();a.add_argument("--fixture",type=pathlib.Path,required=True);a.add_argument("--head",type=pathlib.Path,required=True);a.add_argument("--out",type=pathlib.Path,required=True);v=a.parse_args()
 data=v.fixture.read_bytes();events=parse(data);b=v.head.read_bytes()
 assert len(b)==7952 and hashlib.sha256(b).hexdigest()==HEAD_SHA
 head=struct.unpack("<1988f",b);assert all(math.isfinite(x) for x in head)
 for r in range(28):
  for c in range(71):
   if r not in (21,22,23) or c in (68,69):assert head[r*71+c]==0.
 buf=bytearray(struct.pack("<8sII",b"LSQPHN01",1344,28)+FIXTURE_SHA.encode()+HEAD_SHA.encode())
 for event in events:
  feat=event[6];out=[]
  for r in range(28):
   total=0.
   for c in range(71):total+=float(head[r*71+c])*feat[c]
   assert math.isfinite(total);out.append(total)
  buf.extend(struct.pack("<28d",*out))
 assert len(buf)==301200
 v.out.mkdir(parents=True,exist_ok=False);create(v.out/"phone-reference-f64.bin",buf)
 result={"schema":"hepta.leased-qnn.phone-reference-derived.v1","passed":True,"original_fixture":pin(v.fixture),"original_head":pin(v.head),"sidecar":pin(v.out/"phone-reference-f64.bin"),"events":1344,"case_counts":CASES,"expected_phone_scalars":37632,"oracle":"Sequential F64 dot of original independent reference features and unchanged F32 head; no candidate state or output used","new_derived_reference":True,"same_as_41_row_historical_fixture":False,"model_training":False,"phone_operations":0}
 create(v.out/"RESULT.json",(json.dumps(result,indent=2)+"\n").encode());print(json.dumps(result))
if __name__=="__main__":main()
