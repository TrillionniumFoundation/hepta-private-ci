from pathlib import Path
from fractions import Fraction
import json
HERE=Path(__file__).resolve().parent
s=json.loads((HERE/'SUMMARY.json').read_text())
old=json.loads((HERE/'UNCONSTRAINED_REFERENCE.json').read_text())
lines=['| 法则 | 风险系数 | 每次调用成本 | 原始收益 | 平均调用数 | 完成率 | pooled loss CVaR | NDU | 精确上下界间隙 |',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for r in sorted(s['rows'],key=lambda r:(r['job']['law'],Fraction(r['job']['kappa']),Fraction(r['job']['call_cost']))):
    m={k:v['display'] for k,v in r['best_metrics'].items()};j=r['job']
    lines.append(f"| {j['law']} | {j['kappa']} | {j['call_cost']} | {m['mean']:.9f} | {m['calls']:g} | {m['completion']:.0%} | {m['pooled_loss_CVaR']:.5f} | {m['NDU']:.9f} | {r['gap']['display']:.3g} |")
(HERE/'RESULT_TABLE.md').write_text('\n'.join(lines)+'\n')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(3,2,figsize=(10,8.3),sharex=True)
for col,law in enumerate(('learned','independent')):
    new=sorted([r for r in s['rows'] if r['job']['law']==law and r['job']['call_cost']=='1/100'],key=lambda r:Fraction(r['job']['kappa']))
    prev={r['job']['kappa']:r for r in old['rows'] if r['job']['law']==law and r['job']['call_cost']=='1/100'}
    x=[float(Fraction(r['job']['kappa'])) for r in new]
    for row,(key,label) in enumerate((('mean','Expected task return'),('calls','Expected decisions'),('pooled_loss_CVaR','Loss CVaR (5% tail)'))):
        ax=axes[row,col]
        ax.plot(x,[prev[r['job']['kappa']]['metrics']['e6'][key] for r in new],'--',color='#6b7280',label='E6 parent',lw=1.8)
        ax.plot(x,[prev[r['job']['kappa']]['optimal'][key] for r in new],'o-',color='#cc6b39',label='Unconstrained NDU',lw=2)
        ax.plot(x,[r['best_metrics'][key]['display'] for r in new],'s-',color='#167b76',label='NDU + task floors',lw=2)
        ax.grid(alpha=.2);ax.set_ylabel(label);ax.set_xticks([0,.25,1])
        if row==0:ax.set_title(law.capitalize()+' transition law',fontweight='bold')
        if row==2:ax.set_xlabel('Risk coefficient κ')
handles,labels=axes[0,0].get_legend_handles_labels()
fig.legend(handles,labels,loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.5,.005))
fig.suptitle('Task floors prevent the stop-only NDU solution',fontsize=15,fontweight='bold')
fig.text(.5,.937,'Two fixed development worlds • call cost 0.01 • no neural weight edits',ha='center',color='#4b5563')
fig.tight_layout(rect=(0,.05,1,.92));fig.savefig(HERE/'task_floor_components.svg',bbox_inches='tight')
fig.savefig(HERE/'task_floor_components.png',dpi=160,bbox_inches='tight');plt.close(fig)
print(json.dumps({'rows':len(s['rows']),'all_closed':all(r['closed'] for r in s['rows']),
                  'maximum_gap':max(r['gap']['display'] for r in s['rows'])}))
