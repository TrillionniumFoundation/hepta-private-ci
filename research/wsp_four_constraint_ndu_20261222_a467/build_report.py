from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
s=json.loads((HERE/'SUMMARY.json').read_bytes())
old=json.loads((HERE.parent/'wsp_ndu_constrained_oracle_20261222_a467/SUMMARY.json').read_bytes())
def val(x):return x['display'] if isinstance(x,dict) and 'display' in x else x
rows=[]
for r in s['cases']:
    m=r['metrics'];p=r['parent']
    rows.append({'id':r['id'],'law':r['job']['law'],'kappa':r['job']['kappa'],'call_cost':r['job']['call_cost'],
        **{k:val(v) for k,v in m.items()},'parent_mean':val(p['mean']),'parent_calls':val(p['calls']),
        'mean_gain':val(m['mean'])-val(p['mean']),'calls_change':val(m['calls'])-val(p['calls']),
        'gap':val(r['gap']),'support':len(r['mixture_coefficients'])})
table=['| Law | κ | c | Mean return | Completion | Calls | Pooled loss CVaR | NDU | Support |',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for r in rows:table.append('| '+ ' | '.join([r['law'],str(r['kappa']),str(r['call_cost']),f"{r['mean']:.9f}",f"{r['completion']:.0%}",f"{r['calls']:.9f}",f"{r['pooled_loss_CVaR']:.9f}",f"{r['NDU']:.9f}",str(r['support'])])+' |')
(HERE/'RESULT_TABLE.md').write_text('\n'.join(table)+'\n')
cost={'maximum_exact_bound_gap':max(r['gap'] for r in rows),'DP_count':sum(r['complete_DPs'] for r in s['cases']),
      'exact_basis_systems':sum(r['exact_basis_systems'] for r in s['cases']),
      'excluded_eta_count':sum(r['excluded_thresholds'] for r in s['cases']),
      'open_phase_thresholds':sum(r['open_phase_thresholds'] for r in s['cases']),
      'CPU_seconds':s['epoch']['aggregate_child_CPU_seconds'],'wall_seconds':s['epoch']['wall_seconds']}
(HERE/'REPORT_SUMMARY.json').write_text(json.dumps({'cases':rows,'cost':cost},sort_keys=True,indent=2)+'\n')
fig,axes=plt.subplots(1,3,figsize=(15,5.4));colors=['#64748b','#f59e0b','#2563eb','#059669']
labels=['Parent','Three task floors','Four constraints','Immediate submit']
oldrows=old['rows']
plot_data={'mean':[],'calls':[],'pooled_loss_CVaR':[]}
for j,law in enumerate(['learned','independent']):
    record=next(r for r in oldrows if r['job']['id']==law+'_k0_c0')
    four=next(r for r in s['cases'] if r['id']==law+'_k0_c0')
    submit=next(r for r in s['cases'] if r['id']==law+'_k2_c0')
    for metric in plot_data:
        parent=four['metrics']['parent_risk_cap'] if metric=='pooled_loss_CVaR' else four['parent'][metric]
        plot_data[metric].append([val(parent),val(record['best_metrics'][metric]),val(four['metrics'][metric]),val(submit['metrics'][metric])])
for i,(title,data) in enumerate([('Mean return',plot_data['mean']),('Expected inclusive decisions',plot_data['calls']),('Pooled loss CVaR at 95%',plot_data['pooled_loss_CVaR'])]):
    ax=axes[i]
    for j in range(4):ax.bar([k+(j-1.5)*.18 for k in range(2)],[data[k][j] for k in range(2)],.17,label=labels[j],color=colors[j])
    ax.set_xticks([0,1],['Learned law','Independent law']);ax.set_title(title,fontweight='bold');ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
fig.suptitle('A pooled tail-risk ceiling trades some mean gain for preserved risk',fontweight='bold',fontsize=16)
handles,legend=axes[0].get_legend_handles_labels();fig.legend(handles,legend,loc='lower center',bbox_to_anchor=(.5,.075),ncol=4,frameon=False)
fig.text(.02,.015,'Same two exposed development worlds, fixed 50:50 mixture. κ=0, c=0 for optimized comparisons.\nFinite policy-domain optima; neither shared neural-weight realization nor a fresh confirmation.',fontsize=10)
fig.tight_layout(rect=[0,.2,1,.92])
fig.savefig(HERE/'four_constraint_tradeoff.svg',bbox_inches='tight');fig.savefig(HERE/'four_constraint_tradeoff.png',dpi=160,bbox_inches='tight')
print(json.dumps(cost,sort_keys=True))
