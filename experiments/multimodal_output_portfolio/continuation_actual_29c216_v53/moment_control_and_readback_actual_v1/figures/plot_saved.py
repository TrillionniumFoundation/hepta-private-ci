"""Plot saved Colab values only; no new policy/backup/model evaluations."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
P=Path(__file__).resolve().parent
r=json.loads((P.parent/'FINITE_COMMIT_ACTUAL.original.json').read_bytes())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
fig,ax=plt.subplots(2,2,figsize=(11.2,7.4),layout='constrained')
colors=['#176B87','#765A9D','#BB4B3E','#9A6E12']
for c,col in zip(r['cases'],colors):
 name=c['parameters']['name'].replace('_',' ')
 x=[t['flow_depth'] for t in c['finite_expansion']]
 y=[t['difference_from_infinite'] for t in c['finite_expansion']]
 bound=[t['contraction_tail_bound'] for t in c['finite_expansion']]
 nz=[i for i,v in enumerate(y) if v>0]
 if nz:ax[0,0].semilogy([x[i] for i in nz],[y[i] for i in nz],'-o',color=col,label=name,markersize=4)
 ax[0,0].semilogy(x,bound,'--',color=col,alpha=.45,linewidth=1.1)
 for state in range(2):
  ax[0,1].plot(range(3),[v[state] for v in c['optimal_values']],'-o' if state==0 else '--s',color=col,alpha=1 if state==0 else .65,markersize=4,label=name if state==0 else None)
 amp=[t['perturbation'] for t in c['residual_study']]
 losses=[max(t['greedy_policy_loss']) for t in c['residual_study']]
 limits=[max(t['value_plus_policy_bounds']) for t in c['residual_study']]
 ax[1,0].plot(amp,losses,'-o',color=col,label=name,markersize=4)
 ax[1,1].plot(amp,limits,'--o',color=col,label=name,markersize=4)
 ax[1,1].plot(amp,losses,':',color=col,linewidth=2)
ax[0,0].set(title='Finite flow-depth expansion',xlabel='Maximum flow depth',ylabel='Saved absolute value difference')
ax[0,0].text(.03,.04,'Dashed: theoretical tail bound\nZero saved differences omitted on log axis',transform=ax[0,0].transAxes,fontsize=8,color='#444444')
ax[0,0].legend(fontsize=8,loc='upper right')
ax[0,1].set(title='Optimal values with finite reset ranks',xlabel='Remaining reset rank k',ylabel='Saved Bellman value')
ax[0,1].xaxis.set_major_locator(MaxNLocator(integer=True));ax[0,1].legend(fontsize=8,loc='lower right')
ax[0,1].text(.03,.04,'Solid / dashed: state 0 / state 1',transform=ax[0,1].transAxes,fontsize=8,color='#444444')
ax[1,0].set(title='Actual fixed greedy policy can lose value',xlabel='Candidate perturbation amplitude',ylabel='Maximum saved policy loss')
ax[1,0].set_xscale('log');ax[1,0].legend(fontsize=8,loc='upper left')
ax[1,1].set(title='Residual bound retains the observed losses',xlabel='Candidate perturbation amplitude',ylabel='Maximum across ranks')
ax[1,1].set_xscale('log');ax[1,1].text(.03,.93,'Dashed: B + P bound\nDotted: saved policy loss',va='top',transform=ax[1,1].transAxes,fontsize=8,color='#444444')
for a in ax.flat:a.grid(alpha=.2,linewidth=.6)
fig.suptitle('Finite-rank NDU control: four frozen models, 9,828 policy prefixes',fontsize=14,fontweight='bold')
fig.supxlabel('Saved binary64 diagnostics; numerical enclosure error is not proved. Original source e4e547ba / result 97115508.',fontsize=8,color='#444444')
for ext in ['png','pdf']:fig.savefig(P/('finite_rank_saved_results.'+ext),dpi=180,bbox_inches='tight')
plt.close(fig)
print(json.dumps({'source_result_sha256':'971155081251fe3c7f0937b66d30934749063666b0531960e8d9c27fdb7649c6','new_model_or_backup_evaluations':0,'files':['finite_rank_saved_results.png','finite_rank_saved_results.pdf']}))
