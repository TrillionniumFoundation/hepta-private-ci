"""Plot retained numerical traces and the distinct half-line static curve."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'upstream'))
from stationary import equilibrium_bias


def main():
    result=json.loads((ROOT/'FV_HYSTERESIS_RESULTS.json').read_text())
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                        'savefig.dpi':180,'figure.constrained_layout.use':True})
    fig, axes=plt.subplots(1,2,figsize=(12,4.8))
    b=np.linspace(-.4499,-.0501,2200)
    drive=equilibrium_bias(b,.7,14.5)
    axes[0].plot(drive,b,color='.55',ls='--',lw=1.4,label='Half-line stationary curve')
    colors={60:'#2166ac',120:'#b2182b'}
    for ramp in [60,120]:
        group=[x for x in result['runs'] if x['ramp_time']==ramp]
        finest=np.load(ROOT/group[-1]['trace_file'])['trace']
        relevant=finest[:,10]>=1
        xy=finest[relevant]
        axes[0].plot(xy[:,1],xy[:,2],color=colors[ramp],lw=1.6,
                     label=f'FV/FIFO ramp {ramp}, h=.0125')
        for phase,fraction in [(1,.25),(3,.25)]:
            row=finest[finest[:,10]==phase]
            index=round(fraction*(len(row)-1))
            j=min(index+20,len(row)-1)
            axes[0].annotate('',xy=(row[j,1],row[j,2]),
                xytext=(row[index,1],row[index,2]),
                arrowprops={'arrowstyle':'->','color':colors[ramp],'lw':1.4})
        for row,style in zip(group[:-1],['-',':']):
            trace=np.load(ROOT/row['trace_file'])['trace']
            difference=np.abs(trace[:,2]-finest[:,2])
            axes[1].plot(trace[:,0],difference,color=colors[ramp],ls=style,lw=1.3,
                         label=f'Ramp {ramp}: h={row["h"]} vs .0125')
    for fold in result['fold_bias_reference']['lower'],result['fold_bias_reference']['upper']:
        axes[0].axvline(fold,color='.8',ls=':',lw=1,zorder=-1)
    axes[0].set(xlabel='Drive d',ylabel='Continuous boundary b',xlim=(-4.67,-3.73),
                ylim=(-.45,-.05),title='A. Finite-rate loops and static reference')
    axes[1].set(xlabel='Physical time',ylabel='Absolute boundary difference',
                title='B. Mesh comparison at the same input knots',ylim=(0,None))
    for ax in axes:
        ax.grid(alpha=.16)
        ax.legend(loc='best',frameon=False,fontsize=8)
    fig.suptitle('Actual centered FV + B3 reset + complete FIFO; permanent escape retained',fontsize=12)
    fig.savefig(ROOT/'HYSTERESIS.png')
    fig.savefig(ROOT/'HYSTERESIS.pdf')
    print(json.dumps({'created':['HYSTERESIS.png','HYSTERESIS.pdf'],
        'note':'Mesh differences are against the finest computed grid, not certified continuum errors.'}))


if __name__=='__main__':main()
