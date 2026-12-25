"""Plot completed public-record replay; no models or new resampling."""
from pathlib import Path
import csv
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = Path('/tmp/hepta-wsp-3b67-diagnosis-records')
result = json.loads((BASE/'results_q1/RESULT.json').read_text())
assert result['complete'] and result['input_identity_after_unchanged']
assert result['bootstrap_csv_comparison']['byte_identical']
with (BASE/'upstream/outputs/uncertainty/paired_bootstrap.csv').open() as f:
    intervals = {(r['method'],r['reference']):r for r in csv.DictReader(f) if r['group']=='all nine'}
history = [('ASTRA','Astra',8), ('ADAM_SINGLE_ROW__budget','Adam, one row',8),
           ('ANALYTICAL_LOCALIZED_DAMPED','Analytical, one row',9),
           ('CONSTRAINED_ROW_DAMPED','Constrained, one row',9)]
future = [('adam_single_row','Adam, one row'),('analytical_local','Analytical, one row'),
          ('analytical_local_damped','Analytical, damped'),('qp_damped','Constrained, damped'),
          ('analytical_original','Analytical, all rows'),('row_scale','Row scaling'),('peer_norm','Peer norm')]
colors = ['#cf6b44','#316da6','#37917c','#6956a5']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                     'axes.spines.right':False,'axes.titleweight':'bold','savefig.facecolor':'white'})
fig,axes=plt.subplots(1,2,figsize=(12.8,6.2),gridspec_kw={'width_ratios':[1,1.22]})
for i,((method,label,success),color) in enumerate(zip(history,colors)):
    row=intervals[method,'SOURCE']; m,l,h=(float(row[k]) for k in ('estimate','low','high'))
    axes[0].errorbar(m,i,xerr=[[m-l],[h-m]],fmt='o',color=color,capsize=5,markersize=7,lw=2)
    axes[0].text(3.91,i,f'{success}/9',va='center',ha='right',color='#333333')
axes[0].set_yticks(range(4),[v[1] for v in history]);axes[0].invert_yaxis()
axes[0].set_xlim(3.12,3.94);axes[0].set_ylim(3.6,-0.65)
axes[0].set_title('A  Historical sources: paired image uncertainty',loc='left',fontsize=11,pad=16)
axes[0].set_xlabel('Balanced accuracy gain (percentage points)')
axes[0].text(3.91,-0.45,'Held-out',ha='right',color='#666666',fontsize=9)
axes[0].text(0,-.22,'Astra − Adam: −0.0062 pp\nPaired 95% interval: [−0.0765, +0.0668]',
             transform=axes[0].transAxes,va='top',fontsize=10,color='#333333')
lookup={r['method']:r for r in result['transfer']['summaries'] if r['selection']=='validation'}
for i,(method,label) in enumerate(future):
    r=lookup[method];g=r['gain_mean_of_observed_published_decimals']['approximate']
    color='#316da6' if method=='adam_single_row' else '#37917c'
    axes[1].barh(i,g,height=.52,color=color,alpha=.9)
    axes[1].text(g+.04,i,f'{g:.3f}  |  {r["heldout_recorded_true"]}/15',va='center',fontsize=9)
axes[1].set_yticks(range(7),[v[1] for v in future]);axes[1].invert_yaxis()
axes[1].set_xlim(0,4.3);axes[1].set_ylim(6.6,-.65)
axes[1].set_title('B  Published transfer: validation-assisted selection',loc='left',fontsize=11,pad=16)
axes[1].set_xlabel('Mean gain (pp)  |  held-out successes / 15 sources')
axes[1].text(0,-.22,'Same constrained menu, repair-only selection:\n0/15 passed private validation; deployed gain 0.',
             transform=axes[1].transAxes,va='top',fontsize=10,color='#333333')
for a in axes:a.grid(axis='x',color='#dddddd',alpha=.7);a.set_axisbelow(True)
fig.suptitle('Released records: local weight edits and gradient repair',fontsize=16,x=.04,ha='left',y=.98)
fig.text(.04,.02,'Record replay only: no new editor/model calls. A: 9 checkpoints, 4,000 paired class-stratified replicates.\n'
         'Intervals condition on saved models and test images. B: 15 source cases share dataset/seed initialization groups.',
         fontsize=9,color='#555555',va='bottom')
fig.subplots_adjust(left=.16,right=.98,top=.84,bottom=.29,wspace=.65)
out=Path('/workspace/scratch/3b67c274e91c/delivery/Hepta_Diagnosis_Paired_20261225.png')
assert not out.exists();fig.savefig(out,dpi=180);plt.close(fig)
b=out.read_bytes();print(json.dumps({'path':str(out),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'new_scientific_runs':0}))
