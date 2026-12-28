"""Plot retained results; no new model or quality evaluation."""
import hashlib,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1')
A=json.loads((ROOT/'analysis/RESULT.json').read_text())
B=json.loads((ROOT/'crosshead_analysis/RESULT.json').read_text())
assert A['completed'] and B['completed'] and A['same_saved_QVI_input']
assert B['counts']['new_cross_saved_feature_head_replays']==2
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig=plt.figure(figsize=(12,9),layout='constrained')
grid=fig.add_gridspec(2,2,height_ratios=[1.35,1])
ax=fig.add_subplot(grid[0,:]);parts=B['exact_symmetric_decomposition']
x=np.array([r['output'] for r in parts])
for shift,key,color,label in [(-.19,'head_contribution','#267CB7','Head contribution'),(.19,'feature_contribution','#DC8D32','Feature contribution')]:
 ax.bar(x+shift,[r[key]['approximation'] for r in parts],.38,color=color,label=label)
ax.plot(x,[r['total_score_change']['approximation'] for r in parts],'o-',color='#28323C',lw=1.5,label='Total score change')
ax.axhline(0,color='#79838D',lw=.8)
ax.set(xticks=x,xlabel='Output index',ylabel='Logit contribution',ylim=(-33,22),title='A   HCSNQ001: head and feature changes can cancel')
ax.legend(ncol=3,frameon=False,loc='lower left');ax.grid(axis='y',alpha=.15)
ax.text(.99,.97,'Exact rational decomposition: 10 / 10 identities hold\nOne saved sequence; no class label attached',transform=ax.transAxes,ha='right',va='top',fontsize=9,bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
ax=fig.add_subplot(grid[1,0]);ax.axis('off')
ax.set_title('B   Saved-feature head swap: argmax',loc='left',pad=12)
diagonal=[max(range(10),key=lambda i:r['replayed_head_logits'][i]) for r in A['QVI_traces']]
cells=[[diagonal[0],None],[None,diagonal[1]]]
for r in B['new_cross_head_cells']:cells[r['feature_model']][r['readout_model']]=r['argmax']
tab=ax.table(cellText=[['raw features',*cells[0]],['anchored features',*cells[1]]],colLabels=['Saved features','raw head','anchored head'],cellLoc='center',bbox=[.02,.37,.96,.48],colWidths=[.44,.28,.28])
tab.auto_set_font_size(False);tab.set_fontsize(11)
for (row,col),cell in tab.get_celld().items():
 cell.set_edgecolor('#CCD3DB')
 if row==0:cell.set_facecolor('#E9EEF3')
 elif (row,col) in ((1,2),(2,1)):cell.set_facecolor('#EDF5FC')
ax.text(.02,.22,'Two new cross-head replays; zero new body steps.\nThe table measures behavior, not accuracy or NDU.',transform=ax.transAxes,fontsize=10,va='top')
ax=fig.add_subplot(grid[1,1]);s=A['shadow']
values=[s['exact_real_base_MSE']['approximation'],s['exact_real_candidate_MSE']['approximation']]
bars=ax.bar(['Original readout','Ridge candidate'],values,color=['#267CB7','#BC5F63'],width=.5)
for rect,value in zip(bars,values):ax.text(rect.get_x()+rect.get_width()/2,value+.001,f'{value:.6f}',ha='center',fontsize=11)
ax.set(ylim=(0,.061),ylabel='MSE on retained 48 rows',title='C   Separate streaming readout: retained regression')
ax.text(.5,.94,f"{len(s['improved_rows'])} better  /  {len(s['worsened_rows'])} worse  /  {len(s['equal_rows'])} equal",transform=ax.transAxes,ha='center',va='top',fontsize=10)
ax.grid(axis='y',alpha=.15)
fig.suptitle('Actual saved HCSN diagnostics | 20 December 2026',fontsize=16)
fig.supxlabel('A-B: two trained 166-word QVI exports.   C: separate 8-parameter shadow head, previously exposed rows.',fontsize=10)
outputs=[]
for ext in ('png','svg'):
 path=ROOT/f'Hepta_HCSN_Saved_Diagnostics_20261220.{ext}'
 fig.savefig(path,dpi=180,facecolor='white');raw=path.read_bytes()
 outputs.append({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
plt.close(fig)
print(json.dumps({'outputs':outputs,'new_scientific_executions':0},indent=2))
