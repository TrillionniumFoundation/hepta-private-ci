import gzip,json,time,numpy as np
from pathlib import Path
from speech import read,vectorize
from capacity import trial
from cpu_replay import SEEDS
a,y,_=read('Train_Arabic_Digit.txt',6600);b,t,_=read('Test_Arabic_Digit.txt',2200)
tr=(vectorize(a,'chronological',1),y);te=(vectorize(b,'chronological',2),t)
records=[]
for s in SEEDS:
 for rev in (False,True): records.append(trial(tr,te,s,rev))
 print('speaker controls',s,flush=True)
raw=json.dumps(records,separators=(',',':'),allow_nan=False).encode();Path('speech_capacity.json.gz').write_bytes(gzip.compress(raw,mtime=0))
full=json.loads(gzip.decompress(Path('speech_trials.json.gz').read_bytes()))['protocols']['chronological'];o={}
for k in records[0]['methods']:
 rows=[r['methods'][k] for r in records];o[k]={a:float(np.mean([i[a] for i in rows])) for a in ['new','old']};o[k]['q_within_1pp_both']=sum(all(y['methods']['half'][t]>=x[t]-.01 for t in ('new','old')) for y,x in zip(full,rows))
Path('speech_capacity_summary.json').write_text(json.dumps(o,indent=2)+'\n');print(o)