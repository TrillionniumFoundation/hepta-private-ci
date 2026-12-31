#!/usr/bin/env python3
"""Static V4 scientific plot from all-method CSV; no model imports or fits."""
from pathlib import Path
import csv,gzip,hashlib,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

HERE=Path(__file__).resolve().parent
metadata=json.loads((HERE/'PLOT_DATA_MANIFEST.json').read_text())
data=(HERE/'V4_ALL_METHODS.csv.gz').read_bytes()
assert hashlib.sha256(data).hexdigest()==metadata['compressed_csv_sha256']
rows=list(csv.DictReader(gzip.decompress(data).decode().splitlines()))
assert len(rows)==18*2*28
methods=[('bounded_modes','Bounded modes (primary)', '#1264a3'),
 ('legacy_stem','Legacy Stem', '#bb6634'),('legacy_diff','Legacy mode differences', '#bb6634'),
 ('selected_bounded_modes_stateless','Selected stateless', '#bb6634'),
 ('bounded_stem','Bounded Stem', '#6d757c'),('bounded_compact','Bounded compact memory', '#6d757c'),
 ('bounded_ema64','Bounded EMA-64', '#6d757c'),('bounded_lag23','Bounded lag-23', '#6d757c'),
 ('zero_prior','Zero prediction / no action', '#6d757c'),
 ('known_process_kalman','Known-process Kalman', '#8153a3')]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(2,2,figsize=(17,10.3),sharey=True)
fig.subplots_adjust(left=.215,right=.91,top=.84,bottom=.11,wspace=.34,hspace=.29)
for row,split in enumerate(['test_id','test_shift']):
 for col,metric in enumerate(['mse','action_cost']):
  ax=axes[row,col]
  for j,(name,label,color) in enumerate(methods):
   selected=sorted((r for r in rows if r['split']==split and r['method']==name),key=lambda r:int(r['replica']))
   assert [int(r['replica']) for r in selected]==list(range(18))
   values=np.array([float(r[metric]) for r in selected]);mean=float(values.mean())
   ax.scatter(values,j+np.linspace(-.17,.17,18),color=color,alpha=.36,s=20,edgecolors='none',zorder=2)
   ax.scatter([mean],[j],marker='D',color=color,s=51,edgecolors='white',linewidths=.7,zorder=3)
   ax.text(1.025,j,f'{mean:.3f}',transform=ax.get_yaxis_transform(),va='center',fontsize=10,color=color)
  ax.set_yticks(range(len(methods)),[x[1] for x in methods]);ax.set_ylim(len(methods)-.5,-.55)
  ax.grid(axis='x',color='#dde1e4',linewidth=.7);ax.set_axisbelow(True)
  if row==1 and col==0:
   ax.set_xscale('log');ax.set_xlabel('Test MSE (logarithmic scale; all replicas retained)')
  else:ax.set_xlabel('Test MSE' if col==0 else 'Test action cost')
  if col==1:
   z=np.mean([float(r[metric]) for r in rows if r['split']==split and r['method']=='zero_prior'])
   ax.axvline(z,color='#4c5358',linestyle='--',linewidth=1.,zorder=1)
  ax.set_title(('A  ID prediction' if row==0 and col==0 else
   'B  ID decisions' if row==0 else 'C  Shift prediction' if col==0 else 'D  Shift decisions'),loc='left',fontsize=14,pad=13)
  ax.text(1.025,1.015,'Mean',transform=ax.transAxes,fontsize=9,color='#51585c')
fig.suptitle('V4 frozen holdout: stable readouts still fall short of the full acceptance goal',
 x=.055,ha='left',y=.975,fontsize=17,fontweight='bold')
fig.text(.055,.936,'18 independent training replicas  |  4,608 test episodes  |  1 of 12 preregistered gates passed',fontsize=12)
fig.text(.055,.907,'Small points: replica means. Diamonds: mean over all 18 replicas. Dashed line: no-action cost. Lower is better.',fontsize=10.5,color='#46515a')
handles=[Line2D([],[],marker='D',linestyle='',color=c,label=l,markersize=6) for c,l in [
 ('#1264a3','Primary readout'),('#bb6634','Preregistered comparators'),('#6d757c','Additional controls'),('#8153a3','Privileged known-process reference')]]
fig.legend(handles=handles,loc='lower left',bbox_to_anchor=(.05,.035),ncol=4,frameon=False,fontsize=10)
fig.text(.055,.017,'Same V4 split and runtime throughout. No output clipping. All 28 methods and all 12 tests remain in the accompanying data/report.',fontsize=9.5,color='#46515a')
fig.savefig(HERE/'V4_RESULTS.png',dpi=180,facecolor='white')
plt.close(fig)
print(json.dumps({'png':str(HERE/'V4_RESULTS.png'),'bytes':(HERE/'V4_RESULTS.png').stat().st_size,
 'model_forward_calls':0,'fits':0,'task_generations':0}))
