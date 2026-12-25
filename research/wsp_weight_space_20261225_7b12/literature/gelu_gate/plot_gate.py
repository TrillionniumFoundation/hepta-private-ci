"""Plot the recorded mechanism scope; no model evaluation or fitting."""
from pathlib import Path
import json
import math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.special import ndtr

root=Path(__file__).parent
target=root/'GELU_GATE_AND_TAILS_20261225.png'
if target.exists():raise ValueError('OUTPUT_EXISTS')
r=json.loads((root/'GELU_GATE_MECHANISM.json').read_text())
x=np.linspace(-2,5,1401);k=r['K'];c=math.sqrt(2/math.pi)
g=lambda a:.5*a*(1+np.tanh(c*(a+.044715*a**3)))
e=lambda a:a*ndtr(a)
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(1,2,figsize=(12.8,4.5),layout='constrained')
ax[0].plot(x,np.clip(x/k,0,1),color='#aeb5c0',lw=2,ls=':',label='Ideal clipped ramp (reference)')
ax[0].plot(x,(g(x)-g(x-k))/k,color='#d77839',lw=2,label='Pinned author tanh GELU')
ax[0].plot(x,(e(x)-e(x-k))/k,color='#277e9c',lw=1.4,ls='--',label='Exact erf GELU')
ax[0].axhline(0,color='#ddd',lw=.7);ax[0].axhline(1,color='#ddd',lw=.7)
ax[0].set(xlabel='Gate preactivation a',ylabel='Normalized gate g(a) / K',title='Tails and overshoot remain',ylim=(-.1,1.1))
ax[0].annotate('negative tail',xy=(-.75,-.0565),xytext=(-1.7,.16),arrowprops={'arrowstyle':'->','color':'#555'})
ax[0].annotate('above one',xy=(3.75,1.0565),xytext=(3.65,.77),arrowprops={'arrowstyle':'->','color':'#555'})
ax[0].legend(loc='upper left',fontsize=8.7,frameon=False)
for name,color in [('author_tanh','#d77839'),('exact_erf','#277e9c')]:
 rows=[z for z in r['tail_checks'] if z['kind']==name]
 ax[1].semilogy([z['margin'] for z in rows],[z['real_tail_bound']/k for z in rows],'-o',color=color,label=name.replace('_',' ')+' real bound')
 ax[1].semilogy([z['margin'] for z in rows],[z['observed_grid_tail_max']/k for z in rows],':x',color=color,label=name.replace('_',' ')+' grid observation')
ax[1].set(xlabel='Distance m from the transition region',ylabel='Normalized tail bound / observed error',title='Separation reduces leakage')
ax[1].set_xticks([1,2,4,6]);ax[1].legend(fontsize=8.7,frameon=False);ax[1].grid(axis='y',alpha=.2)
fig.suptitle('Two-unit GELU correction | synthetic mechanism, K = 3',fontsize=14)
fig.savefig(target,dpi=180)
print(target)
