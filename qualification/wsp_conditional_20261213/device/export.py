"""Export aggregate-only metrics. Requires unpacked evaluate.py captures as positional arguments."""
from pathlib import Path as P
import sys,csv,json,hashlib,math
folder=P(sys.argv[1]);folder.mkdir(exist_ok=True)
methods={};t1=[];t2=[];seen={};lookup={}
def write(name,items):
 with (folder/name).open('w',newline='') as f:
  w=csv.DictWriter(f,list(items[0]));w.writeheader();w.writerows(items)
for n,p in enumerate(sys.argv[2:]):
 r=json.load(open(p));assert r['counts']==[[224,200,3],[229,208,8],[482,426,16],[476,424,15]]
 for i,v in enumerate(r['arms']):
  arm=str(n)+'_'+v['name'];base=seen.setdefault(v['sha'],arm)
  assert math.hypot(*v['norm'])<=v['radius']+1e-8
  assert sum(v['changes'])<=2304
  fields=dict(name=arm,canonical=base,changed=sum(v['changes']),n_first=v['norm'][0],n_last=v['norm'][1],runtime_s=v['seconds'],selected_by_C=int(i in r['choice'].values()))
  for j,k in enumerate(['B','C','F','F_later']):
   row=r['raw'][j][i];m=r['v8'][j][i]
   fields.update({k+'_nll':row[0],k+'_brier':row[1],k+'_hit':int(row[2]),k+'_day_nll':row[4],k+'_day_score':row[5],k+'_v8_nll':m[0],k+'_v8_hit':int(m[2])})
   for read in ('raw','v8','sym10','sym25'):
    vals=r['trades'][read+'_'+k][i]
    if (base,k,read) in lookup:assert lookup[base,k,read]==vals
    else:
     lookup[base,k,read]=vals
     t2.append(dict(model=base,panel=k,readout=read,**dict(zip('calls puts missing known_cash ndu_lo ndu_hi absolute relative worst_deletion min_upper'.split(),vals,strict=True))))
  t1.append(fields)
write('device.csv',t1);write('actions.csv',t2)
print('runs',len(t1),'distinct',len(seen))
for k in ('B','C','F','F_later'):
 a=[v for v in t2 if v['panel']==k]
 print(k,len(a)*12,sum(q['absolute']for q in a),sum(q['relative']for q in a))
