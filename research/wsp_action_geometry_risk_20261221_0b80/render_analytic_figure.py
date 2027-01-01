"""Render analytic formulas only; no checkpoints, experimental data, or optimization."""
from pathlib import Path
import os, resource, signal
ROOT=Path(__file__).resolve().parent
os.environ['MPLCONFIGDIR']=str(ROOT/'.mpl_config')
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
signal.alarm(30)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
    'axes.spines.right':False,'svg.fonttype':'none','savefig.facecolor':'white'})
fig,axes=plt.subplots(1,2,figsize=(11.8,4.6),layout='constrained')
x=[-1.25+i/200 for i in range(501)]
for lam,color in [(1,'#225ea8'),(5,'#e08116'),(20,'#087e70')]:
    y=[]
    for a in x:
        if a<=-1 or a>=1: g=0
        elif a<=0: g=lam*(1+a)/(2+lam*(1+a))
        else: g=lam*(1-a)/(2+lam*(1+a))
        y.append(g)
    axes[0].plot(x,y,lw=2.4,label=rf'$\lambda={lam}$',color=color)
axes[0].set(title='Risk threshold from a fixed global objective',
    xlabel=r'Accumulated cost relative to threshold: $f-\eta$',
    ylabel=r'Shared terminal threshold $\gamma$',ylim=(-.02,1.02))
axes[0].axvline(0,color='#78808a',ls=':',lw=1)
axes[0].text(.04,.94,r'$\max\gamma=\lambda/(2+\lambda)$',transform=axes[0].transAxes,va='top')
axes[0].legend(loc='upper right',frameon=False)
axes[0].grid(axis='y',alpha=.2)

xs=sorted(set([i/1000 for i in range(1001)]+[95/99,95/98]))
def risk(t):
    bad=t*.01;stop=1-t;tau=.05
    if bad>=tau:return 1.
    if bad+stop>=tau:return bad/tau
    return -1+(2*bad+stop)/tau
ys=[risk(t) for t in xs]
axes[1].axhline(0,color='#78808a',lw=1)
axes[1].axvspan(95/98,1,color='#c5e8dc',alpha=.85)
axes[1].plot(xs,ys,color='#7d3c98',lw=2.4)
axes[1].scatter([0,.5,1],[0,.1,-.6],s=38,color=['#087e70','#c53e3e','#087e70'],zorder=3)
axes[1].annotate('Both endpoints feasible',xy=(1,-.6),xytext=(.37,-.48),
    arrowprops={'arrowstyle':'->','color':'#78808a'},color='#254d40')
axes[1].annotate('Mixture violates risk cap',xy=(.5,.1),xytext=(.13,.22),
    arrowprops={'arrowstyle':'->','color':'#78808a'},color='#9c2828')
axes[1].set(title='A fixed-threshold safe set can be conservative',
    xlabel='Probability of retaining the submit action',
    ylabel='Worst 5% loss CVaR',xlim=(-.02,1.02),ylim=(-.7,.32))
axes[1].text(.04,.06,r'$q=0.99,\ f=0;$ feasible: $\{0\}\cup[95/98,1]$',
    transform=axes[1].transAxes,fontsize=9)
axes[1].grid(axis='y',alpha=.2)
name='Hepta_Risk_Threshold_and_Policy_Mixture_20261221_0b80'
for suffix in ['png','svg']:
    target=ROOT/(name+'.'+suffix)
    if target.exists():raise FileExistsError(target)
    fig.savefig(target,dpi=220)
plt.close(fig)
print('Rendered analytic formulas; no model evaluation.')
