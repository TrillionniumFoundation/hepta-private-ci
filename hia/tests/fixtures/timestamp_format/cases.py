import collections,hashlib,json
LOW=-8334601228800;HIGH=8210266876799
NANOS=(0,1,999,1000,999999,1000000,123456000,123456789,999999999,1000000000,1000000001,1000001000,1001000000,1999999999)
def variants(seconds,nanos):
 for operation in (1,2,3,4,5,6,7,9):yield(operation,seconds,nanos,0,0)
 for precision in range(5):
  for z in(0,1):yield(8,seconds,nanos,precision,z)
def cases(year_seeds):
 for day in range(146097):yield "positive-full-cycle",(8,946684800+day*86400+45296,NANOS[(day//10)%9],day%5,(day//5)%2)
 for day in range(146097):yield "negative-full-cycle",(8,-62167219200-day*86400-1,NANOS[9+day%5],4,day%2)
 anchors=sorted({int(line.split("\t")[-1])+delta for line in year_seeds.read_text().splitlines() for delta in(-1,0,1)})
 for seconds in anchors:
  for nanos in NANOS:
   for row in variants(seconds,nanos):yield "year-and-day-edges",row
 for i in range(4096):
  seconds=LOW+i*(HIGH-LOW)//4095
  for row in variants(seconds,NANOS[i%9]):yield "complete-domain-stride",row
 endpoints=[-(1<<63),LOW-1,LOW,LOW+1,LOW+59,LOW+60,LOW+86399,-86401,-86400,-86399,-61,-60,-59,-1,0,1,58,59,60,61,86399,86400,86401,HIGH-86400,HIGH-60,HIGH-59,HIGH-1,HIGH,HIGH+1,(1<<63)-1]
 for seconds in endpoints:
  for nanos in(*NANOS,2000000000,(1<<32)-1,(1<<64)-1):
   for row in variants(seconds,nanos):yield "integer-and-timestamp-edges",row
def write(year_seeds,path):
 families=collections.Counter();operations=collections.Counter();precisions=collections.Counter();count=0
 with path.open("xb")as out:
  for family,row in cases(year_seeds):
   out.write(("\t".join(map(str,row))+"\n").encode());families[family]+=1;operations[str(row[0])]+=1
   if row[0]==8:precisions[str(row[3])+":"+str(row[4])]+=1
   count+=1
 raw=path.read_bytes()
 return {"schema":"hia.timestamp-format.input-corpus.v1","cases":count,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"families":dict(families),"operations":dict(operations),"rfc_precision_and_suffix":dict(precisions),"expected_results_embedded":False,"year_seed_bytes":year_seeds.stat().st_size,"year_seed_sha256":hashlib.sha256(year_seeds.read_bytes()).hexdigest(),"positive_cycle_days":146097,"negative_cycle_days":146097,"native_calls":0}
