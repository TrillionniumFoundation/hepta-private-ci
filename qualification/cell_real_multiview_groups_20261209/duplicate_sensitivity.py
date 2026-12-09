from pathlib import Path
import json,gzip,hashlib,collections,time,os
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[k]='1'
import numpy as np
r=Path('mfeat-group-count-043f-v1');out=r/'rog-actual-v1';src=r/'acquisition'
a=[np.loadtxt(src/('mfeat-'+v)) for v in ['fac','fou','kar','mor','pix','zer']]
rows=np.concatenate(a,axis=1).astype('<f8')
sha=lambda b:hashlib.sha256(b).hexdigest()
sig=[sha(row.tobytes()) for row in rows]
testids=[];trainids=[]
for label in range(10):
 ids=sorted(range(label*200,(label+1)*200),key=lambda i:sha(('hepta-mfeat-frozen-043f-20261209-v1/'+str(i)).encode()))
 trainids+=ids[:140];testids+=ids[140:]
train=set(sig[i] for i in trainids);testdups=[i for i in testids if sig[i] in train]
seen=set();clean=[]
for pos,i in enumerate(testids):
 if sig[i] not in train and sig[i] not in seen:clean.append(pos)
 seen.add(sig[i])
test=json.loads(gzip.decompress((out/'mfeat-test.json.gz').read_bytes()));ind=json.loads((out/'mfeat-independent.json').read_bytes())
items=[]
for stage,q in zip(test['stages'],ind['stages']):
 row={};s={}
 for k,v in stage['rows'].items():
  if not isinstance(v,dict) or 'char_error_count' not in v:continue
  m=np.asarray(v['char_mean_mse']);e=np.asarray(v['char_error_count'])/v['measurements'];assert len(e)==len(testids)==600
  row[k]={'all':[float(m.mean()),float(e.mean())],'unique_unseen':[float(m[clean].mean()),float(e[clean].mean())]}
 group=q['complexity_selections']['0.002'];main='hard_k'+str(group)
 for n in ['soft_pool','raw_private']:
  delta=[]
  for metric in [0,1]:
   det=(np.asarray(stage['rows'][main]['char_mean_mse'])-np.asarray(stage['rows'][n]['char_mean_mse'])) if metric==0 else (np.asarray(stage['rows'][main]['char_error_count'])/6-np.asarray(stage['rows'][n]['char_error_count'])/6)
   yy=np.asarray(test['labels'])[clean];rng=np.random.default_rng(4312209)
   b=np.concatenate([rng.choice(np.flatnonzero(yy==lab),size=(2000,(yy==lab).sum()),replace=True) for lab in range(10)],axis=1)
   delta.append([float(np.mean(det[clean])),*np.quantile(det[clean][b].mean(axis=1),[.025,.975]).tolist()])
  s[n]=delta
 items.append({'per_class':stage['examples'],'selected':q['complexity_selections'],'groups':q['groups'][str(group)],'metrics':row,'clean_paired_ci':s})
d={'posthoc':True,'new_fits':0,'checkpoint_sha256':ind['checkpoint_sha256'],'exact_duplicate_hold_ids':testdups,'held_row_count':len(testids),'unique_unseen_rows':len(clean),'unique_train':len(train),'within_test_duplicate_count':len(testids)-len(seen),'rows_with_cross_label_exact_match':sum(len({k//200 for k,v in enumerate(sig) if v==s})>1 for s in set(sig)),'stages':items}
(out/'DUPLICATE_SENSITIVITY.json').write_text(json.dumps(d,indent=2)+'\n')
print('dups',testdups,len(clean),d['within_test_duplicate_count'],d['rows_with_cross_label_exact_match'])
for q in items:
 print(q['per_class'],q['selected'],q['groups'], {k:[round(z,5) for z in a['all']] for k,a in q['metrics'].items()},q['clean_paired_ci'])
