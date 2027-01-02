"""Four-stage wire transport, with no expected planning decisions."""
import struct
INPUT=(17536,15984,4928,612928)
OUTPUT=(18624,17072,5504,647808)
WORK=4096
MAXIMUM=1048576
INVALID=0xffffffff
SHORT=0xfffffffe
MASK=(1<<64)-1
def put(data,at,value):struct.pack_into("<Q",data,at,value&MASK)
def word(data,at):return struct.unpack_from("<Q",data,at)[0]
def identifier(data,at,value):
 raw=value.encode("ascii");assert 1<=len(raw)<=128
 put(data,at,len(raw));data[at+8:at+8+len(raw)]=raw
def digest(value):
 if isinstance(value,bytes):assert len(value)==32;return value
 return bytes([value])*32
def frame(op):
 data=bytearray(INPUT[op]);put(data,0,1);put(data,8,op);return data
def prefix(ids=("work","abstain"),*,now=1,deadline=2,expiry=3,evaluation=1,profile=2,count=None,reservations=1):
 data=frame(0);count=len(ids) if count is None else count
 for at,value in ((16,now),(24,deadline),(32,expiry),(40,count),(48,reservations)):put(data,at,value)
 data[64:96]=digest(evaluation);data[96:128]=digest(profile)
 if count<=128:
  assert count==len(ids)
  for index,value in enumerate(ids):identifier(data,128+index*136,value)
 return bytes(data)
def candidate(name="work",*,previous=None,rank=None,plan=1,owners=("ready",),payloads=(2,),costs=(("cpu",0),),snapshot=(("ready",0),),counts=None):
 data=frame(1);rank=(0 if previous is None else 1) if rank is None else rank
 counts=(len(owners),len(payloads),len(costs)) if counts is None else counts
 for at,value in ((16,rank),(24,int(previous is not None)),(32,counts[0]),(40,counts[1]),(48,counts[2]),(56,len(snapshot))):put(data,at,value)
 identifier(data,64,name)
 if previous is not None:identifier(data,200,previous)
 data[336:368]=digest(plan)
 for index,(name,readiness) in enumerate(snapshot):
  identifier(data,368+index*144,name);put(data,504+index*144,readiness)
 if counts[0]<=32:
  assert counts[0]==len(owners)
  for index,owner in enumerate(owners):identifier(data,4976+index*136,owner)
 if counts[1]<=64:
  assert counts[1]==len(payloads)
  for index,value in enumerate(payloads):data[9328+index*32:9360+index*32]=digest(value)
 if counts[2]<=32:
  assert counts[2]==len(costs)
  for index,(axis,value) in enumerate(costs):
   at=11376+index*144;identifier(data,at,axis);put(data,at+136,value)
 return bytes(data)

def reservations(rows=(("cpu",10,0),)):
 data=frame(2);put(data,16,len(rows))
 for index,(axis,endowment,floor) in enumerate(rows):
  at=64+index*152;identifier(data,at,axis);put(data,at+136,endowment);put(data,at+144,floor)
 return bytes(data)
def feasibility(candidates=(("abstain",(("cpu",0),)),("work",(("cpu",1),))),available=(("cpu",1),)):
 data=frame(3);put(data,16,len(candidates));put(data,24,len(available))
 for index,(axis,value) in enumerate(available):
  at=64+index*144;identifier(data,at,axis);put(data,at+136,value)
 for index,(name,costs) in enumerate(candidates):
  at=4672+index*4752;identifier(data,at,name);put(data,at+136,len(costs))
  for ordinal,(axis,value) in enumerate(costs):
   cost_at=at+144+ordinal*144;identifier(data,cost_at,axis);put(data,cost_at+136,value)
 return bytes(data)
def records(values):
 return struct.pack("<Q",len(values))+b"".join(struct.pack("<Q",len(value))+value for value in values)
def split_records(raw):
 count,at=word(raw,0),8;result=[]
 for _ in range(count):
  size=word(raw,at);at+=8;assert at+size<=len(raw);result.append(raw[at:at+size]);at+=size
 assert at==len(raw);return result
class Writer:
 def __init__(self):self.parts=[]
 def q(self,value):self.parts.append(struct.pack("<Q",value&MASK))
 def id(self,text):
  raw=text.encode("ascii");self.q(len(raw));self.parts.append(raw)
 def digest(self,value):self.parts.append(digest(value))
 def done(self):return b"".join(self.parts)
def plan_record(plan):
 w=Writer()
 for value in (plan.get("collected",100),plan.get("snapshot_expiry",MASK),plan.get("maximum_age",100)):w.q(value)
 required=plan.get("required",["owner"])
 summaries=plan.get("summaries",[(name,0,99,MASK) for name in required])
 w.q(len(required))
 for name in required:w.id(name)
 w.q(len(summaries))
 for name,readiness,observed,expiry in summaries:
  w.id(name)
  for value in (readiness,observed,expiry):w.q(value)
 w.id(plan.get("plan_id","plan"));w.q(plan.get("now",100));w.q(plan.get("deadline",MASK));w.digest(plan.get("evaluation",1));w.digest(plan.get("profile",2))
 w.q(len(plan["candidates"]))
 for row in plan["candidates"]:
  w.id(row["name"]);w.id(row.get("operation","operation"));w.digest(row.get("plan",3))
  owners=row.get("owners",required);w.q(len(owners))
  for owner in owners:w.id(owner)
  payloads=row.get("payloads",[] if row["name"]=="abstain" else [4]);w.q(len(payloads))
  for value in payloads:w.digest(value)
  w.q(len(row["costs"]))
  for axis,value in row["costs"]:w.id(axis);w.q(value)
 w.q(len(plan["reservations"]))
 for axis,endowment,floor in plan["reservations"]:w.id(axis);w.q(endowment);w.q(floor)
 return w.done()
