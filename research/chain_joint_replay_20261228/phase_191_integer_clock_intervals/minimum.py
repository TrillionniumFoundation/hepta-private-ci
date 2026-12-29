"""Exact minimum integral vertical padding with a free positive rate."""
import json,sys
from pathlib import Path
from fractions import Fraction as Q
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from verify import need,hosts
def interval(data,pad):
 ln,ld=0,1
 hn,hd=1,0
 il=ih=None
 # Compare slopes using integer products. Only x brackets must be disjoint.
 for j,(a,b,c,d) in enumerate(data):
  for i,(e,f,g,h) in enumerate(data[:j]):
   u,v=c-h-pad*2,b-e
   if u*ld>ln*v:ln,ld,il=u,v,[i,j]
   w,y=d-g+pad*2,a-f
   if w*hd<hn*y:hn,hd,ih=w,y,[i,j]
  if hn*ld<ln*hd or hn<=0:return None,[il,ih]
 return (Q(ln,ld),Q(hn,hd)),[il,ih]
def solve(data):
 need(len(data)>=2 and all(a<=b and c<=d for a,b,c,d in data),'width')
 need(all(i[1]<j[0] for i,j in zip(data,data[1:])),'order')
 left=-1
 right=max(0,(max(c-b for a,b,c,d in data)-min(d-a for a,b,c,d in data)+1)//2)
 while left+1<right:
  mid=(left+right)//2
  if interval(data,mid)[0] is None:left=mid
  else:right=mid
 z,_=interval(data,right)
 slope=sum(z)/2
 y=max(c-right-slope*b for a,b,c,d in data)
 need(slope>0 and all(y+slope*a<=d+right and y+slope*b>=c-right for a,b,c,d in data),'witness')
 bad=[]
 if left>=0:
  no,bad=interval(data,left)
  need(no is None,'minimal')
  sub=[data[i]for i in sorted({k for pair in bad if pair for k in pair})]
  need(interval(sub,left)[0]is None,'short proof')
 return dict(min_ns=right,rate=str(slope),offset=str(y),rules_out_one_less=bad)
def main():
 out={}
 for h in hosts:
  p=sum((json.loads((root/f'{h}-{k}.json').read_bytes())['data']['points']for k in 'abc'),[])
  out[h]={}
  for tag,idx in [('wall_by_mono',(1,3,2,2)),('wall_by_raw',(0,4,2,2)),('mono_by_raw',(0,4,1,3))]:
   out[h][tag]=solve([tuple(x[i]for i in idx)for x in p])
 return out
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
