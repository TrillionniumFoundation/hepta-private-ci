"""Regenerate the mechanism-qualification figure from every retained grid."""
from pathlib import Path
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parent
rows=json.loads((ROOT/'EVENTUAL_SMOOTHING_RESULTS.json').read_text())['runs']
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                     'savefig.bbox':'tight','pdf.fonttype':42})
fig,axes=plt.subplots(1,2,figsize=(10.6,4.0))
colors={.05:'#c24d42',.15:'#256b9b',.35:'#25805b'}
for horizon in [.05,.15,.35]:
    selected=[r for r in rows if r['horizon']==horizon]
    inv_h=np.array([1/r['h'] for r in selected])
    axes[0].loglog(inv_h,[r['state_tangent_l1'] for r in selected],'-o',
                   color=colors[horizon],label=f'T = {horizon:.2f}',markersize=4)
axes[0].set_xlabel('Inverse spatial step 1/h')
axes[0].set_ylabel('Complete-state tangent L1 norm')
axes[0].set_title('Before and after the refractory delay')
axes[0].legend(frameon=False)
axes[0].grid(alpha=.18,which='both')
selected=[r for r in rows if r['horizon']==.35]
inv_h=np.array([1/r['h'] for r in selected])
values=np.array([r['newest_birth_geometry_l1'] for r in selected])
axes[1].loglog(inv_h,values,'-o',color=colors[.35],markersize=4,label='Actual newest reset term')
axes[1].loglog(inv_h,values[0]*inv_h[0]/inv_h,'--',color='#6d6d6d',label='O(h) reference scale')
axes[1].set_xlabel('Inverse spatial step 1/h')
axes[1].set_ylabel('Newest release geometry L1 contribution')
axes[1].set_title('Renewed release at T = 0.35')
axes[1].legend(frameon=False)
axes[1].grid(alpha=.18,which='both')
fig.suptitle('Prescribed wall; centered FV + B3 reset + complete FIFO',fontsize=12)
fig.tight_layout()
fig.savefig(ROOT/'EVENTUAL_SMOOTHING.png',dpi=180)
fig.savefig(ROOT/'EVENTUAL_SMOOTHING.pdf')
plt.close(fig)
