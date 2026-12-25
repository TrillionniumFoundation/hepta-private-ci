"""Render saved B49 scalars. No model, native kernel, optimization or DP calls."""
from pathlib import Path
import hashlib,json,os,time

ROOT=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.matplotlib-cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

COLORS={'baseline':'#526478','direct':'#cf5d3a','bp':'#2c7ea3'}
LABELS={'baseline':'Baseline BP4','direct':'Direct QP/SOC','bp':'BP Adam1000'}

def pin(path):
    raw=path.read_bytes();return {'name':path.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def main():
    start=time.process_time();wall=time.monotonic()
    d=json.loads((ROOT/'B49_VALUE_FIGURE_DATA.json').read_bytes())
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10.5,'axes.titlesize':13,
        'axes.titleweight':'bold','axes.labelsize':11,'axes.spines.top':False,'axes.spines.right':False,
        'axes.edgecolor':'#a5adb5','axes.labelcolor':'#253748','text.color':'#253748',
        'xtick.color':'#253748','ytick.color':'#253748','grid.color':'#dde2e7','grid.alpha':.8,
        'svg.fonttype':'none','svg.hashsalt':'hepta-b49-fixed177-20261221-4f65'})
    fig,axs=plt.subplots(2,2,figsize=(14.4,10.8))
    fig.subplots_adjust(left=.075,right=.975,bottom=.13,top=.875,wspace=.25,hspace=.56)
    fig.suptitle('Lower proxy loss did not preserve task value',fontsize=20,fontweight='bold',x=.075,ha='left',y=.975)
    fig.text(.075,.935,'B49 matched objective + three fixed endpoints on 177 exposed worlds / two fixed laws',fontsize=12,color='#526478')

    ax=axs[0,0];arms=['baseline','direct','bp'];x=np.arange(3)
    values=[d['proxy_loss'][a]*1e6 for a in arms]
    bars=ax.bar(x,values,width=.6,color=[COLORS[a] for a in arms],zorder=3)
    ax.set_title('A  Shared interval loss after F32 storage',loc='left',pad=14)
    ax.set_ylabel(r'$J\;(\times 10^{-6})$  |  lower is better')
    ax.set_xticks(x,[LABELS[a] for a in arms]);ax.set_ylim(0,48);ax.grid(axis='y',zorder=0)
    for bar,v in zip(bars,values):ax.text(bar.get_x()+bar.get_width()/2,v+.9,f'{v:.3f}',ha='center',fontweight='bold')
    ax.text(.02,.91,'Same 2,271 rows, target, constraints and storage rule',transform=ax.transAxes,fontsize=9.4,color='#526478')
    ax.text(.02,-.22,'Protection failures: baseline 4 / direct 55 / BP 50.\nBoth edited endpoints were rejected.',transform=ax.transAxes,fontsize=10)

    ax=axs[0,1];laws=['independent','learned'];x=np.arange(2);w=.31
    rows={(v['law'],v['pair']):v for v in d['all177']}
    for j,arm in enumerate(['direct','bp']):
        y=[rows[(law,arm+'_minus_baseline')]['root_mean']*1000 for law in laws]
        positions=x+(j-.5)*w;bars=ax.bar(positions,y,width=w,color=COLORS[arm],label=LABELS[arm],zorder=3)
        for bar,v in zip(bars,y):
            ax.text(bar.get_x()+bar.get_width()/2,v+(.15 if v>=0 else -.18),f'{v:+.3f}',ha='center',
                    va='bottom' if v>=0 else 'top',fontweight='bold')
    ax.set_title('B  Mean root value change vs baseline',loc='left',pad=14)
    ax.set_ylabel(r'$\Delta V_{root}\;(\times 10^{-3})$')
    ax.set_xticks(x,['Independent law','Learned law']);ax.axhline(0,color='#5c6773',lw=1)
    ax.set_ylim(-4.5,2.05);ax.grid(axis='y',zorder=0);ax.legend(frameon=False,loc='upper right',fontsize=9.5)
    ax.text(.02,-.22,'Equal world weights. Learned law is frozen historical input.\nNo new blind or OOS validation; no promotion.',transform=ax.transAxes,fontsize=10)

    ax=axs[1,0];x=np.arange(2)
    for j,arm in enumerate(['direct','bp']):
        y=[rows[(law,arm+'_minus_baseline')]['state_sign_counts']['negative'] for law in laws]
        roots=[rows[(law,arm+'_minus_baseline')]['root_sign_counts']['negative'] for law in laws]
        positions=x+(j-.5)*w;bars=ax.bar(positions,y,width=w,color=COLORS[arm],label=LABELS[arm],zorder=3)
        for bar,v,nroot in zip(bars,y,roots):
            ax.text(bar.get_x()+bar.get_width()/2,v+55,f'{v:,}',ha='center',fontweight='bold')
            ax.text(bar.get_x()+bar.get_width()/2,v*.52,f'{nroot} worse\nroots',ha='center',va='center',color='white',fontsize=10.5)
    ax.set_title('C  State regressions remain in both arms',loc='left',pad=14)
    ax.set_ylabel('States with exact negative value change')
    ax.set_xticks(x,['Independent law','Learned law']);ax.set_ylim(0,3100);ax.grid(axis='y',zorder=0)
    ax.text(.02,-.22,'Denominator: 76,984 states and 177 roots per law.\nSigns use exact stored Fraction values, without tolerance.',transform=ax.transAxes,fontsize=10)

    ax=axs[1,1];case=d['wait_example'];arms=['baseline','direct','bp'];y=np.arange(3)
    terminal=[case['selected_scores'][a]['SUBMIT_0'] for a in arms]
    wait=case['selected_scores']['baseline']['WAIT']
    ax.barh(y,terminal,height=.53,color=[COLORS[a] for a in arms],zorder=3)
    ax.axvline(wait,color='#263d4c',linestyle='--',lw=1.6,zorder=4)
    ax.set_yticks(y,[LABELS[a] for a in arms]);ax.invert_yaxis()
    ax.set_xlabel('Stored SUBMIT_0 score (WAIT score is fixed)')
    ax.set_xlim(0,.055);ax.set_xticks([0,.01,.02,.03,.04,.05]);ax.grid(axis='x',zorder=0)
    ax.set_title('D  OOD28 / state 79: BP crosses WAIT',loc='left',pad=14)
    for i,v in enumerate(terminal):ax.text(v+.0006,i,f'{v:.5f}',va='center',fontsize=9.3,fontweight='bold')
    ax.text(wait+.0007,.97,f'WAIT\n{wait:.5f}',transform=ax.get_xaxis_transform(),ha='left',va='top',fontsize=9.5,
            bbox={'facecolor':'white','edgecolor':'none','alpha':.9,'pad':2})
    ax.text(.02,-.27,'Reference WAIT value: 0.69704 (independent), 0.69975 (learned).\nBP submits early: value loss 0.84670 / 0.86639.\nPost hoc saved-case explanation; no new forward calls.',transform=ax.transAxes,fontsize=10)

    fig.text(.075,.035,'Sources: frozen matched-loss scalars; saved full-Actor / exact finite-graph values; independently reviewed four-case diagnostic.',fontsize=9.4,color='#526478')
    fig.text(.075,.016,'These are finite-task values, not market returns. Native correctness, proxy fit and strict value preservation remain separate criteria.',fontsize=9.4,color='#526478')
    stem='Hepta_B49_Fixed177_Value_Comparison_20261221_4f65'
    svg=ROOT/(stem+'.svg');png=ROOT/(stem+'.png')
    fig.savefig(svg,metadata={'Date':None,'Creator':'Hepta B49 report figure generator'},facecolor='white')
    fig.savefig(png,dpi=180,metadata={'Software':'Hepta B49 report figure generator'},facecolor='white')
    plt.close(fig)
    receipt={'schema':'hepta.b49-fixed177.figure-render.v1','input':pin(ROOT/'B49_VALUE_FIGURE_DATA.json'),
        'source':pin(Path(__file__)),'outputs':[pin(svg),pin(png)],'matplotlib_version':matplotlib.__version__,
        'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall,
        'new_Actor_calls':0,'new_DP_calls':0,'new_model_parses':0,'new_candidates':0,
        'only_saved_scalar_visualization':True}
    (ROOT/'FIGURE_RENDER_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps(receipt))

if __name__=='__main__':main()
