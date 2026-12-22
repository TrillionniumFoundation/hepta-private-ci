from pathlib import Path
import argparse, hashlib, json, time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

started=time.perf_counter()
p=argparse.ArgumentParser()
p.add_argument('--comparison',required=True)
p.add_argument('--residual',required=True)
p.add_argument('--improved',required=True)
p.add_argument('--out',required=True)
a=p.parse_args()
root=Path(a.comparison)
out=Path(a.out)
out.mkdir(exist_ok=False)
def sha(b): return hashlib.sha256(b).hexdigest()
manifest_raw=(root/'PACKAGE_MANIFEST.json').read_bytes()
assert sha(manifest_raw)=='62aee97c21e86e1fb5b6d3375a1b6086924978e854c2ccf3a49faab21a20f848'
manifest={x['path']:x for x in json.loads(manifest_raw)['files']}
inputs=[]
def selected(name):
    relative='saved-original-local-v2/selected/'+name+'/SUMMARY.json'
    b=(root/relative).read_bytes();m=manifest[relative]
    assert len(b)==m['bytes'] and sha(b)==m['sha256']
    inputs.append({'path':relative,'bytes':len(b),'sha256':sha(b)})
    return json.loads(b)
initial=selected('initial')['details']
order=['bp_search','direct_search','plain_bp']
arms={k:selected(k) for k in order}
def pinned(path,digest):
    b=Path(path).read_bytes();assert sha(b)==digest
    inputs.append({'path':str(path),'bytes':len(b),'sha256':sha(b)})
    return json.loads(b)
old=pinned(a.residual,'0b1e70589e586d69be7eb3cf5ae448152c2667f94a7473871d7184d1d64f99ba')
new=pinned(a.improved,'1d0a2f46ee4ed08b515c55b8ba7afe4b83a793b92bf8adce113e69df7f36def5')
assert old['complete'] and new['complete']
metrics=[]
for name in order:
    record=arms[name];d=record['details']
    assert record['complete'] and d['frozen134'] and d['rounds']==24 and d['changed_raw_parameters']==32
    metrics.append({'arm':name,'training_wall_seconds_including_recording':d['training_seconds_including_round_artifacts'],
                    'fit_ce_change':d['final_fit']['mean_ce']-initial['fit']['mean_ce'],
                    'exposed_development_ce_change':d['final_development']['mean_ce']-initial['development']['mean_ce'],
                    'extra_candidate_forwards':record['work']['candidate_evaluated']*32,
                    'body_vjp_attempts':record['work']['vjp_attempts']})
bounds=[old['summary']['linear_sum']['feature_bound_inf']['median'],
        new['summary']['linear_sum']['new_bound_inf']['median'],
        new['summary']['column_max_state_cap']['new_bound_inf']['median'],
        old['summary']['actual']['feature_error_inf']['median']]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
                     'axes.labelsize':10,'axes.spines.top':False,'axes.spines.right':False,
                     'savefig.facecolor':'white','svg.fonttype':'none'})
fig,axes=plt.subplots(1,3,figsize=(14.5,6.1),gridspec_kw={'width_ratios':[1,1.15,1.2]})
fig.subplots_adjust(left=.085,right=.985,bottom=.30,top=.76,wspace=.66)
fig.suptitle('Upper32: measured training and the remaining error-bound gap',x=.04,y=.96,ha='left',fontsize=17,fontweight='bold')
fig.text(.04,.888,'Shared warm start | 32 mutable parameters, 134 frozen | 24 updates per arm',fontsize=11,color='#425268')
labels=['BP + search','Direct + search','Plain BP']
colors=['#315B8A','#C26032','#287A72']
x=np.arange(3)
ax=axes[0]
ax.barh(x,[r['training_wall_seconds_including_recording'] for r in metrics],color=colors,height=.57)
ax.set_yticks(x,labels);ax.invert_yaxis();ax.set_xlim(0,23)
ax.set_xlabel('Training wall time (seconds)')
ax.set_title('A. Recorded training cost',loc='left',pad=16)
for i,r in enumerate(metrics):
    v=r['training_wall_seconds_including_recording'];ax.text(v+.35,i,f'{v:.3f}',va='center',fontsize=10)
ax.xaxis.grid(True,alpha=.16);ax.set_axisbelow(True)
ax=axes[1]
w=.34
fit=np.array([r['fit_ce_change'] for r in metrics])*1e4
dev=np.array([r['exposed_development_ce_change'] for r in metrics])*1e4
ax.bar(x-w/2,fit,width=w,label='Fit set',color='#315B8A')
ax.bar(x+w/2,dev,width=w,label='Exposed development',color='#79A7A0')
ax.axhline(0,color='#49566A',lw=.9)
ax.set_xticks(x,['BP +\nsearch','Direct +\nsearch','Plain\nBP'])
ax.set_ylim(-8.3,2.3)
ax.set_ylabel('Change in mean CE (×10⁻⁴)')
ax.set_title('B. Quality at fixed endpoint',loc='left',pad=16)
for shift,values in [(-w/2,fit),(w/2,dev)]:
    for i,v in enumerate(values):
        ax.text(i+shift,v+(.16 if v>=0 else -.19),f'{v:+.3f}',ha='center',va='bottom' if v>=0 else 'top',fontsize=8)
ax.legend(loc='lower left',bbox_to_anchor=(-.10,-.27),frameon=False,fontsize=8,ncol=2)
ax.yaxis.grid(True,alpha=.16);ax.set_axisbelow(True)
ax=axes[2]
y=np.arange(4)
bound_labels=['Original linear\nbound','Refined linear\nbound','Refined state-\ncapped bound','Observed feature\nerror']
for i,(v,col) in enumerate(zip(bounds,['#A5ADB8','#315B8A','#C26032','#287A72'])):
    ax.hlines(i,1e-3,v,color=col,lw=3)
    ax.scatter(v,i,color=col,s=50,zorder=3)
    ax.annotate(f'{v:.3g}',(v,i),xytext=(-5,8) if i==0 else (6,0),textcoords='offset points',ha='right' if i==0 else 'left',va='bottom' if i==0 else 'center',fontsize=9)
ax.set_xscale('log');ax.set_xlim(1e-3,2e12);ax.set_ylim(3.5,-.5)
ax.set_yticks(y,bound_labels);ax.set_xticks([1e-2,1e2,1e6,1e10])
ax.set_xlabel('Median feature L∞ value (log scale)')
ax.set_title('C. Saved candidate comparison',loc='left',pad=16)
ax.xaxis.grid(True,which='major',alpha=.16);ax.set_axisbelow(True)
fig.text(.04,.15,'A–B: one fixed-order run; wall time includes round records. Search arms each use 6,144 extra candidate forwards;',fontsize=9.4,color='#425268')
fig.text(.04,.112,'plain BP uses none. Lower CE is better. Development data were already exposed; these are descriptive endpoint values.',fontsize=9.4,color='#425268')
fig.text(.04,.074,'C: medians over the same 192 candidates × 32 examples. The refined bounds still yield 0/192 batch CE guarantees.',fontsize=9.4,color='#425268')
fig.text(.04,.036,'The bound calculation is a binary64 diagnostic in an exact-real domain, with no native rounding enclosure or new model run.',fontsize=9.4,color='#425268')
png=out/'upper32_training_and_bounds_20261221.png'
svg=out/'upper32_training_and_bounds_20261221.svg'
fig.savefig(png,dpi=300)
fig.savefig(svg)
plt.close(fig)
data={'schema':'hepta.upper32.descriptive-figure-inputs.v1','comparison_package_manifest_sha256':sha(manifest_raw),
      'inputs':inputs,'shared_initial_fit_ce':initial['fit']['mean_ce'],'shared_initial_exposed_development_ce':initial['development']['mean_ce'],
      'arms':metrics,'bound_or_error_medians':dict(zip(['original_linear','refined_linear','refined_state_capped','observed_error'],bounds)),
      'scope':'Rendering of already recorded results only; no model, training, solver, recurrence, or inferential test executed.',
      'numpy_version':np.__version__,'matplotlib_version':matplotlib.__version__,'renderer_sha256':sha(Path(__file__).read_bytes())}
(out/'FIGURE_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps({'files':[{'name':f.name,'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())} for f in [png,svg,out/'FIGURE_INPUTS.json']],
                  'render_wall_seconds':time.perf_counter()-started},indent=2))
