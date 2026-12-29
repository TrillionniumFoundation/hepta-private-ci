"""Read sealed per-window native receipts and recompute matched changes, including interactions."""
import hashlib,json,sys,math,statistics
from pathlib import Path
from statistics import fmean

def check(v,msg):
 if not v:raise ValueError(msg)


def measure(values):
 m=fmean(values)
 positive=sum(a>0 for a in values)
 return dict(mean=m,positive=positive,n=len(values),median=statistics.median(values),
             trim_top=fmean(sorted(values)[:-math.ceil(len(values)/10)]),
             passes=m>0 and positive>len(values)/2)


def differences(a):
 # A,B,C,D = root support (old/new) crossed with temporal rule (old/new).
 x,y,z,w=a[20],a[21],a[22],a[18]
 b0=x-y
 b1=z-w
 t0=x-z
 t1=y-w
 check(abs((b0+b1+t0+t1)/2-(x-w))<1e-12,'decomposition')
 return dict(total=x-w,background_first=b0,background_after=b1,
     event_first=t0,event_after=t1,interaction=t1-t0,
     background_average=(b0+b1)/2,event_average=(t0+t1)/2,
     matched_count=a[7]-a[15],matched_instant=a[11]-a[15],
     matched_mean=a[13]-a[15],matched_fast=a[16]-a[15])


def summarize(items):
 results={}
 for block in ['whole','0','32','128','256']:
  active=[v[block] if block=='whole' else v[block][0] for v in items]
  diff=[differences(x) for x in active]
  effects={key:measure([x[key] for x in diff]) for key in diff[0]}
  controls={key:measure([x[i]-x[18] for x in active]) for i,key in enumerate(ARMS[:15])}
  if block!='whole':
   for name,q in [('wrong',1),('absent',2)]:
    controls[name]=measure([v[block][q][18]-v[block][0][18] for v in items])
    for label,j in [('A',20),('B',21),('C',22),('D',18)]:
     effects[name+'_'+label]=measure([v[block][q][j]-v[block][0][j] for v in items])
  results[block]=dict(effects=effects,loss=dict(zip(ARMS,map(fmean,zip(*active)))),
        controls=controls,failures=[key for key,x in controls.items() if not x['passes']])
 return results


def grouped(items):
 a={}
 for k in ['whole','0','32','128','256']:
  if k=='whole':a[k]=list(map(fmean,zip(*(x[k] for x in items))))
  else:a[k]=[list(map(fmean,zip(*(x[k][j] for x in items)))) for j in range(3)]
 return a


def report(folder):
 global ARMS
 index=json.loads((folder/'INDEX.json').read_bytes())
 ARMS=index['arms']
 check(ARMS[15:]==['role','extra_fast','native','mass','old_root_new_signal',
                    'q52_old_old','q52_new_old','q52_old_new'],'arms')
 files=[]
 for i,e in enumerate(index['files']):
  check(e['name']==f'{i:02d}.json','name')
  raw=(folder/e['name']).read_bytes()
  check(hashlib.sha256(raw).hexdigest()==e['sha256'],'integrity')
  r=json.loads(raw)
  h=r['header']
  check(e['language']==r['language'] and len(h)==13,'language')
  check(h[:2]==[23552,21504] and h[8]==21504*4*256 and h[9]==21504 and h[12]>=7499,'traffic')
  check(max(r['peak_mean'])<3e-12 and len(r['q52_windows'])==16*3*4,'summary')
  for j,k in enumerate(['0','32','128','256']):
   for p in range(3):
    a=r['q52_windows'][j*48+p:j*48+48:3]
    for q,idx in enumerate((20,21,22,18)):
     check(abs(fmean(v[q] for v in a)-r['means'][k][p][idx])<1e-13,'window')
  files.append(r)
 check(len(files)==len({v['language'] for v in files})==48,'files')
 raw={}
 for r in files:raw.setdefault(r['group'],[]).append(r['means'])
 check(len(raw)==10,'groups')
 groups={k:grouped(v) for k,v in sorted(raw.items())}
 language=summarize([x['means'] for x in files])
 script=summarize(list(groups.values()))
 primary=all(not layer[k]['failures'] for layer in (language,script) for k in ('whole','128','256'))
 counts=[sum(x['header'][j] for x in files) for j in [0,1,2,3,4,8,9,10,11]]
 traffic=dict(zip(('per_pass_spikes','per_pass_events','per_pass_active_rows','per_pass_nonzero_role',
        'per_pass_inhibited','coordinates','reopened_records','per_pass_counts','per_pass_skips'),counts))
 traffic.update(quad_bytes=sum(x['wire_bytes'] for x in files),passes=2,
   min_prior_role=min(r['header'][5] for r in files),min_prior_any=min(r['header'][12] for r in files),
   min_numerator_any=min(r['header'][6] for r in files),max_numerator_any=max(r['header'][7] for r in files),
   candidate_v8_sum=str(sum(int(x['integer_sum']) for x in files)))
 check(traffic['candidate_v8_sum']=='3921661920631136746381518','prior integer sum')
 errors=dict(zip(ARMS,map(max,zip(*(v['peak_mean'] for v in files)))))
 peak=dict(zip(('D_vs_float','D_vs_q27','A_vs_float','B_vs_float','C_vs_float'),
               map(max,zip(*(v['peak_target'] for v in files)))))
 return dict(primary=primary,traffic=traffic,peak_target=peak,peak_mean=errors,means_per_arm=48*(1+192+12),
    groups=groups,language=language,script=script)


if __name__=='__main__':
 print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,separators=(',',':'),allow_nan=False))
