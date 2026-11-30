"""Publication figure for the full-contract dual-force cell."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.interpolate import CubicHermiteSpline
from scipy.special import ndtr


def draw(table,out):
    p=json.loads(table.read_text())
    equity=CubicHermiteSpline(p['knots'],p['equity'],p['slope'])
    x=np.linspace(0,1.2,1401);gamma=p['gamma']
    ke,kp,a,mu=.025,.018,.22,-.25
    e=equity(x);put=(1+x)**(-gamma)/gamma
    v=a*a+4*(ke*e+kp*put)
    ze=cumulative_trapezoid(1/np.sqrt(v),x,initial=0)
    reset=np.interp(.2,x,ze)
    with plt.rc_context({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'font.family':'DejaVu Sans','axes.titlelocation':'left'}):
        fig,axs=plt.subplots(1,3,figsize=(12.4,3.75),layout='constrained')
        ax=axs[0];ax.plot(x,e,lw=2,color='#15705b',label='Equity')
        ax.plot(x,put,lw=2,color='#a4492c',label='Co-barrier put')
        ax.set_title('A   Full rollover contract',fontweight='bold');ax.set_ylabel('Price / default boundary')
        ax.legend(frameon=False)
        ax=axs[1];eqforce=ke*equity.derivative()(x);putforce=-kp*(1+x)**(-gamma-1)
        ax.plot(x,eqforce,color='#15705b',lw=2,label='Equity gradient')
        ax.plot(x,putforce,color='#a4492c',lw=2,label='Put gradient')
        ax.plot(x,mu*np.sqrt(v)+eqforce+putforce,color='#293d54',lw=2,label='Total incl. input drive')
        ax.axhline(0,lw=.7,color='gray');ax.set_title('B   Physical drift',fontweight='bold')
        ax.set_ylabel('Margin per model time unit');ax.legend(frameon=False,fontsize=8)
        ax=axs[2]
        for n,color in [(1,'#293d54'),(2,'#426da3'),(3,'#a4492c')]:
            t=1-(n-1)*.08;d=ze+(n-1)*reset
            prob=ndtr((-d-mu*t)/np.sqrt(t))+np.exp(-2*mu*d)*ndtr((mu*t-d)/np.sqrt(t))
            ax.plot(x,prob,lw=2,color=color,label='At least '+str(n))
            ax.plot(.35,np.interp(.35,x,prob),'o',color=color,ms=4)
        ax.set_title('C   Repeated firing by time 1',fontweight='bold')
        ax.set_ylabel('Probability');ax.set_ylim(-.015,1.035);ax.legend(frameon=False)
        for ax in axs:
            ax.set_xlabel('Initial asset margin  V / B − 1')
            ax.set_xlim(0,1.2);ax.grid(axis='y',color='#dadfe1',alpha=.65,lw=.6);ax.set_axisbelow(True)
        fig.savefig(out,dpi=155,facecolor='white')
        plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('table',type=Path);parser.add_argument('out',type=Path)
    args=parser.parse_args();draw(args.table,args.out)
