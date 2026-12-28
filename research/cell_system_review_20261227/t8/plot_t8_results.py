import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

p=argparse.ArgumentParser()
for key in ['result','review','output']:p.add_argument('--'+key,type=Path,required=True)
a=p.parse_args()
raw=a.result.read_bytes();rr=a.review.read_bytes()
r=json.loads(raw);review=json.loads(rr)
assert review.get('verification_passed') is True
assert review.get('scientific_primary_endpoint_passed') is True
a.output.mkdir(exist_ok=False)
arms=['monotone_backtracking','armijo_a_guarded_backtracking','fixed_monotone_gate']
names=['Original backtracking','Guarded backtracking','Fixed gate']
colors=['#4D648D','#087F8C','#C08038']
calls=[r['arms'][x]['native_calls'] for x in arms]
cpu=[r['arms'][x]['measured_arm_cost_including_guard_close']['cpu_seconds'] for x in arms]
wall=[r['arms'][x]['measured_arm_cost_including_guard_close']['wall_seconds'] for x in arms]
ratios={k:[f['arms'][arms[1]]['complete_fit_cost'][k]/f['arms'][arms[0]]['complete_fit_cost'][k] for f in r['families']] for k in ['cpu_seconds','wall_seconds']}
values={'result_sha256':hashlib.sha256(raw).hexdigest(),'review_sha256':hashlib.sha256(rr).hexdigest(),
 'arms':arms,'native_calls':calls,'complete_arm_cpu_seconds':cpu,'complete_arm_wall_seconds':wall,
 'seeds':[f['seed'] for f in r['families']],'per_family_guard_baseline_ratios':ratios,
 'scope':'One retained finite-model run; same catalog. Per-family ratios exclude shared final guard close; arm aggregates include it.'}
(a.output/'T8_SOURCE_VALUES.json').write_text(json.dumps(values,indent=2,sort_keys=True)+'\n')
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig=plt.figure(figsize=(12.5,8),facecolor='white')
grid=fig.add_gridspec(2,2,hspace=.58,wspace=.4)
for axis,counts,title,label in [(fig.add_subplot(grid[0,0]),calls,'A  Actual native work','Native scalar calls'),
                               (fig.add_subplot(grid[0,1]),cpu,'B  Complete measured fit cost','CPU seconds')]:
 axis.barh(range(3),counts,color=colors,height=.55);axis.set_yticks(range(3),names);axis.invert_yaxis()
 axis.set_xlim(0,max(counts)*1.25);axis.set_xlabel(label);axis.set_title(title,loc='left',fontweight='bold',pad=12)
 axis.grid(axis='x',alpha=.15);axis.set_axisbelow(True)
 for i,v in enumerate(counts):axis.text(v+max(counts)*.025,i,f'{v:,}' if isinstance(v,int) else f'{v:.2f}',va='center',fontweight='bold')
axis=fig.add_subplot(grid[1,:]);x=list(range(1,25))
axis.axhline(1,color='#546E7A',ls='--',lw=1,label='Original backtracking')
axis.plot(x,ratios['cpu_seconds'],'o-',color=colors[1],lw=1.2,ms=4,label='Guard / original CPU')
axis.plot(x,ratios['wall_seconds'],'s-',color=colors[2],lw=1,ms=3.5,label='Guard / original wall')
axis.set_xticks(x,[f'{seed-278000:02d}' for seed in values['seeds']]);axis.set_xlim(.5,24.5);axis.set_ylim(0,1.12)
axis.set_ylabel('Within-family cost ratio');axis.set_xlabel('Retained draw (seed 278001–278024)')
axis.set_title('C  All 24 draws retained',loc='left',fontweight='bold',pad=12)
axis.grid(axis='y',alpha=.15);axis.legend(loc='upper center',ncol=3,frameon=False,fontsize=9)
fig.suptitle('T8 | Same accepted policy path, less rejected work',x=.04,y=.98,ha='left',fontsize=19,fontweight='bold',color='#172B4D')
fig.text(.04,.932,'24/24 final Q32 states and accepted-state sequences match; both backtracking arms have identical assessment scores.',fontsize=10,color='#455A64')
fig.text(.04,.04,'Finite known model, one run, same catalog. Costs include curvature, guard, durable logs and final guard close.',fontsize=9,color='#546E7A')
fig.text(.04,.019,f'Native calls: -{100*(1-calls[1]/calls[0]):.2f}% | CPU: -{100*(1-cpu[1]/cpu[0]):.2f}% | Wall: -{100*(1-wall[1]/wall[0]):.2f}% versus original. Fixed gate remains cheaper.',fontsize=9,color='#546E7A')
fig.subplots_adjust(left=.18,right=.965,top=.85,bottom=.14)
fig.savefig(a.output/'t8_online_guard_cost.png',dpi=190);fig.savefig(a.output/'t8_online_guard_cost.svg');plt.close(fig)
print(json.dumps({'figures':2,'source_values':str(a.output/'T8_SOURCE_VALUES.json')}))
