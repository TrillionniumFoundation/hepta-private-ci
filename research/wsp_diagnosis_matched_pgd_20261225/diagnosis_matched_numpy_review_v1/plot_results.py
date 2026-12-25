"""Publication figures from frozen summary, without model or optimizer calls."""
from pathlib import Path
import json
import time
import os
import hashlib

started=time.process_time();wall=time.perf_counter()
ROOT=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR',str(ROOT.parent/'numpy_pgd_plot_cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

summary=json.loads((ROOT/'SUMMARY.json').read_text())
rows=summary['rows'];x=np.arange(len(rows))
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'font.family':'DejaVu Sans'})
fig,axes=plt.subplots(1,2,figsize=(12.6,5.2),gridspec_kw={'width_ratios':[1.25,1]})
left,right=axes
for offset,key,label,color,marker in [(-.13,'weak_Adam_v2_gap','Historical Adam: biased geometry','#b54a44','x'),
                                      (0.,'same_hardware_direct_gap','Direct multiplier solve','#2b6a9c','s'),
                                      (.13,'NumPy_PGD_gap','Stable NumPy ball PGD','#228566','o')]:
    left.scatter(x+offset,[r[key] for r in rows],label=label,color=color,marker=marker,s=46,zorder=3)
left.set_yscale('log');left.set_ylim(3e-14,1.)
left.set_xticks(x,[r['case'].replace('FashionMNIST_','Fashion ').replace('MNIST_','MNIST ').replace('_1001','')+'\n'+r['domain'] for r in rows])
left.set_ylabel('Exact objective minus valid dual lower bound')
left.set_title('A. Six fixed-feature quadratic problems',loc='left',fontweight='bold')
left.grid(axis='y',which='major',alpha=.16)
left.legend(loc='center right',frameon=False,fontsize=9)
p=summary['PGD_timing'];d=summary['same_environment_direct_timing']
segments=[('Solve / explicit gradient',[d['solver_CPU'],p['explicit_gradient_update_CPU_subset']],'#2b6a9c'),
          ('Exact projection checks',[0.,p['exact_projection_CPU_subset']],'#228566'),
          ('Durable per-step records',[0.,p['durable_callback_CPU_subset']],'#b98534'),
          ('Exact verification',[d['final_verification_CPU'],p['retained_direct_bound_verification_CPU']+p['final_verification_CPU']],'#8661a6'),
          ('Shared input / statistics',[d['common_inputs_and_exact_statistics_CPU'],p['common_inputs_and_exact_statistics_CPU']],'#7f98aa')]
used=np.sum([values for _,values,_ in segments],axis=0)
other=np.array([d['process_CPU_seconds'],p['process_CPU_seconds']])-used
segments.append(('Other incl. save / qualification / cache',other,'#d6d8db'))
bottom=np.zeros(2)
for label,values,color in segments:
    right.bar([0,1],values,bottom=bottom,label=label,color=color,width=.6)
    bottom+=values
for i,total in enumerate(bottom):right.text(i,total+.45,f'{total:.3f}s',ha='center',fontweight='bold')
right.set_xticks([0,1],['6 direct solves','6 × 1024 PGD updates'])
right.set_ylabel('Measured process CPU seconds')
right.set_ylim(0,29.)
right.set_title('B. Same primary runtime, one CPU',loc='left',fontweight='bold')
right.legend(loc='upper left',frameon=False,fontsize=8)
right.grid(axis='y',alpha=.14)
fig.suptitle('Corrected training matches all six direct F32 models byte for byte',fontsize=14,fontweight='bold',y=.99)
fig.text(.06,.012,'No new model forwards; quality reuses previously measured predictions under exact full-state identity.\nDirect timing was frozen after PGD; this one-run, instrumented comparison is not a universal speedup claim.',fontsize=8,color='#444444')
fig.tight_layout(rect=[0,.09,1,.95])
files=[]
for suffix in ['png','pdf']:
    path=ROOT/('MATCHED_PGD_QUALITY_COST.'+suffix)
    assert not path.exists()
    fig.savefig(path,dpi=180,bbox_inches='tight')
    files.append({'file':path.name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
plt.close(fig)
receipt={'files':files,'CPU_seconds':time.process_time()-started,'wall_seconds':time.perf_counter()-wall,
         'new_model_calls':0,'new_optimizer_updates':0,'summary_SHA256':hashlib.sha256((ROOT/'SUMMARY.json').read_bytes()).hexdigest()}
(ROOT/'PLOT_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
