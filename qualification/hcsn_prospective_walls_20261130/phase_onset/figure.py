"""Plot the exact-calibrated gain curve and rate near the fold."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from study import noisy_rate
root=Path(__file__).parent
r=json.loads((root/'results.json').read_text());x0=np.array(r['curve']['x']);x=np.linspace(0,.3,3073)
from scipy.interpolate import CubicSpline
e=CubicSpline(x0,r['curve']['equity_tanh'])(x);p=CubicSpline(x0,r['curve']['put_tanh'])(x)
g=r['g_critical'];top=r['x_critical']
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(9.5,3.9),layout='constrained')
a,b=axes
a.plot(x,e*(.3-x)/p,color='#294c72',lw=2.3)
a.scatter([top],[g],color='#294c72',s=26,zorder=4)
a.axhline(.95*g,ls='--',color='#ab4f35',lw=1.4,label='Gain below onset (0.95 × critical)')
a.axhline(1.05*g,ls=':',color='#258378',lw=1.8,label='Gain above onset (1.05 × critical)')
a.scatter(r['profiles'][1]['roots'],[.95*g]*2,color='#ab4f35',s=26,zorder=4)
a.set(xlabel='Log distance from default boundary',ylabel='Put gain at force balance',title='A. Resting states merge at the fold',ylim=(0,.098))
a.legend(frameon=False,fontsize=8,loc='lower center')
offset=np.linspace(-.06,.06,91)
for noise,color in [(.005,'#285a82'),(.00125,'#2a887f')]:
    vals=[noisy_rate(x,e,p,g*(1+z),noise**2/2)[0] for z in offset]
    b.plot(100*offset,vals,color=color,lw=1.8,label=f'Neural noise {noise:g}')
# For the deterministic branch, source-table points are actual first-passage quadratures.
d=r['deterministic'];offs=[100*z['relative_gap'] for z in d if z['relative_gap']<=.06];vals=[z['rate'] for z in d if z['relative_gap']<=.06]
b.plot([-6,0,*reversed(offs)],[0,0,*reversed(vals)],color='#202830',lw=1.8,marker='.',ms=4,label='Deterministic')
b.axvline(0,ls=':',color='#83909a',lw=1)
b.set(xlabel='Put gain relative to critical value (%)',ylabel='Long-run events per model time unit',title='B. Noise smooths the steady firing rate',xlim=(-6,6),ylim=(-.003,.055))
b.legend(frameon=False,fontsize=8,loc='upper left')
fig.savefig(root/'onset.png',dpi=180,facecolor='white')
