from pathlib import Path
import hashlib,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path(__file__).resolve().parent
raw=(p/'actual/RESULT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='062f500ae0ac68b3f62e008e198b456c97f23f7d8a594ea92e1a833c2d4302cd'
r=json.loads(raw)
names=['protection_only','radial','analytic','projected_gradient_2000']
labels=['Protection only','Radial scaling','Analytic edit','PGD (2000 steps)']
base=r['arms'][names[0]]['spectral_objective']
vals=[100*(base-r['arms'][k]['spectral_objective'])/base for k in names]
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig,(a,b)=plt.subplots(1,2,figsize=(13,5.4))
a.barh(labels,vals,color=['#98a6b3','#e6a14a','#237c6e','#4876b5'])
a.invert_yaxis();a.set_xlim(0,2)
a.set_xlabel('Frozen objective decrease vs protection only (%)')
a.set_title('Same target and effective-weight budget',weight='bold')
for i,v in enumerate(vals):a.text(v+.04,i,f'{v:.4f}%',va='center')
c=r['clocks'];common=1000*c['shared_preprocessing']['wall_seconds']
times=[1000*c[k]['wall_seconds'] for k in ['direct_secular_solution','projected_gradient_2000']]
for i,v in enumerate(times):
 b.barh(i,common,color='#cbd4dc')
 b.barh(i,v,left=common,color=['#237c6e','#4876b5'][i])
 b.text(common+v+5,i,f'{common+v:.2f} ms',va='center')
b.set_yticks([0,1],['Analytic','PGD2000']);b.invert_yaxis();b.set_xlim(0,370)
b.set_title('Local solver timing',weight='bold')
b.set_xlabel('Shared preprocessing + method wall time (ms)')
for x in [a,b]:x.grid(axis='x',alpha=.15);x.set_axisbelow(True)
fig.suptitle('Pocket4 V80: analytic and PGD produce identical F32 candidate bytes',weight='bold',fontsize=15)
fig.text(.19,.17,'Shared preprocessing: 232.99 ms. Incremental analytic / PGD: 1.71 / 58.16 ms.',fontsize=10)
fig.text(.19,.12,'Complete worker: 418.41 ms; wrapper: 2445.88 ms. One run; not end-to-end training speed.',fontsize=10)
fig.text(.19,.055,'Saved-data chart. All four budgets passed; all quality_qualified flags are false. No new model calls.',fontsize=9)
fig.subplots_adjust(left=.19,right=.97,top=.84,bottom=.31,wspace=.65)
outs=[]
for ext in ['png','svg']:
 o=p/('Pocket4_Protected_Response_Comparison_V80.'+ext)
 assert not o.exists()
 fig.savefig(o,dpi=180,facecolor='white')
 outs.append({'name':o.name,'bytes':o.stat().st_size,'sha256':hashlib.sha256(o.read_bytes()).hexdigest()})
print(json.dumps({'source_sha256':hashlib.sha256(raw).hexdigest(),'new_model_calls':0,'outputs':outs}))
