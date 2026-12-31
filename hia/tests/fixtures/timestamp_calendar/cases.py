import calendar,collections,hashlib,json
from pathlib import Path
def write(destination):
 families=collections.Counter();count=0
 with Path(destination).open("xb")as stream:
  def emit(family,row):
   nonlocal count
   year,*values=row
   assert -(1<<31)<=year<(1<<31)and len(values)==5 and all(0<=v<(1<<32)for v in values)
   stream.write(("\t".join(map(str,row))+"\n").encode());families[family]+=1;count+=1
  for name,years in [("negative-complete-calendar-cycle",range(-400,0)),("positive-complete-calendar-cycle",range(2000,2400))]:
   for year in years:
    for month in range(1,13):
     for day in range(1,calendar.monthrange(year,month)[1]+1):emit(name,(year,month,day,year%24,(month*5)%60,(day*11)%60))
  for year in range(-262143,262143):emit("every-supported-year-february-29",(year,2,29,23,59,59))
  years=sorted({-(1<<31),-999999,-262144,-262143,-262142,-10000,-9999,-401,-400,-399,-101,-100,-99,-4,-1,0,1,4,99,100,101,399,400,401,1900,1970,2000,2100,9999,10000,262141,262142,262143,999999,(1<<31)-1})
  for year in years:
   for month in [0,*range(1,14),255,256,(1<<32)-1]:
    for day in [0,1,28,29,30,31,32,255,256,(1<<32)-1]:
     for hour,minute,second in [(0,0,0),(23,59,59),(23,59,60),(24,0,0),(0,60,0),(0,0,61),(255,256,(1<<32)-1)]:
      emit("calendar-and-integer-boundaries",(year,month,day,hour,minute,second))
  for index in range(1,6):
   for value in(0,1,23,24,28,29,30,31,32,59,60,61,255,256,(1<<32)-1):
    row=[2000,2,29,12,34,56];row[index]=value;emit("individual-component-boundaries",row)
 data=Path(destination).read_bytes()
 return {"schema":"hia.timestamp-calendar.input-corpus.v1","cases":count,"families":dict(families),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"expected_results_embedded":False,"native_calls":0}
