from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

HERE=Path(__file__).resolve().parent
rows=json.loads((HERE/'AGGREGATE_READONLY.v1.json').read_text())['rows']
epoch=json.loads((HERE/'cpu_epoch_v2/EPOCH_RESULT.json').read_text())
names={'f1_full':'Full, conservative LR','same257':'Same 257 coordinates',
       'seq_grad_emb_head':'Embedding + head','seq_grad_full':'Full, official LR',
       'seq_grad_new_row':'New token row'}
fig,(ax,bx)=plt.subplots(2,1,figsize=(12.4,11.2),gridspec_kw={'height_ratios':[1.35,1]})
scores=np.array([[x['score'] for x in row['selection']['checks']] for row in rows])
cmap=LinearSegmentedColormap.from_list('regression',['#ac1d37','#f9e6e8','#ffffff'])
ax.imshow(scores,aspect='auto',cmap=cmap,vmin=-1000,vmax=0)
labels=[names[row['selection']['method']]+' / '+str(row['selection']['lr']) for row in rows]
ax.set_yticks(range(len(rows)),labels);ax.set_xticks(range(4),['10','30','100','300'])
ax.set_xlabel('Completed Adam updates');ax.set_title('Every frozen development score is zero or negative',loc='left',fontweight='bold')
for i in range(len(rows)):
 for j in range(4):ax.text(j,i,str(scores[i,j]),ha='center',va='center',color='white' if scores[i,j]<-650 else '#202833',fontsize=10)
ax.set_xticks(np.arange(-.5,4,1),minor=True);ax.set_yticks(np.arange(-.5,10,1),minor=True)
ax.grid(which='minor',color='#dddddd',lw=.5);ax.tick_params(which='minor',bottom=False,left=False)
palette=plt.cm.tab10(np.linspace(0,1,5));methods=list(names)
for row in rows:
 s=row['selection'];color=palette[methods.index(s['method'])]
 bx.loglog([x['steps'] for x in row['candidates']],[x['training_ce'] for x in row['candidates']],
           marker='o',lw=1.7,ms=4,color=color,ls='-' if s['lr_index']==0 else '--',
           label=names[s['method']]+' / '+str(s['lr']))
bx.set_xlabel('Completed Adam updates');bx.set_ylabel('Original 65-row training cross-entropy')
bx.set_title('Training loss alone does not measure missing compositional skill',loc='left',fontweight='bold')
bx.grid(alpha=.2);bx.legend(fontsize=7.3,ncol=2,loc='upper right')
fig.suptitle('SCAN: 3,000 real updates, 40 saved checkpoints, five parent-model selections',fontsize=14,fontweight='bold')
fig.text(.01,.012,'Development S = fixed new + fixed old - broken new - broken old. Historical test: parent 0/2568 new, 996/1000 old.\nCPU epoch; fixed published WSP replay and grammar-supervised training have distinct information and discovery costs.',fontsize=8,color='#39485a')
fig.tight_layout(rect=(0,.055,1,.965))
for ext in ['png','svg']:fig.savefig(HERE/('strong300_development_and_loss.'+ext),dpi=170)
table=['| Method | LR | S at 10 / 30 / 100 / 300 | Changed words at 300 | Training wall s |','|---|---:|---|---:|---:|']
for row in rows:
 s=row['selection'];table.append('| '+s['method']+' | '+str(s['lr'])+' | '+' / '.join(str(x['score']) for x in s['checks'])+' | '+str(row['candidates'][-1]['changed_bitwise'])+' | '+f"{row['training_seconds']:.3f}"+' |')
(HERE/'STRONG300_TABLE.md').write_text('\n'.join(table)+'\n')
summary={'completed':True,'protocol_sha256':epoch['protocol_sha256'],'updates':3000,'checkpoints':40,
 'development_queries':40,'families':5,'query_budget_per_family':8,'local_winners':10,
 'all_local_and_global_winners_parent':True,'historical_selected_new':[0,2568],
 'historical_selected_old':[996,1000],'child_CPU_seconds':epoch['aggregate_child_CPU_seconds'],
 'coordinator_CPU_seconds':epoch['coordinator_CPU_seconds'],'wall_seconds':epoch['wall_seconds'],
 'training_wall_seconds_sum':sum(x['training_seconds'] for x in rows),
 'replay_not_discovery_WSP_new':[2563,2568],'replay_not_discovery_WSP_old':[996,1000],
 'WSP_changed_coordinates':257,'WSP_prior_test_input_exposure':{'new':299,'old':1000,'test_labels_used':False},
 'not_fresh_blind_test':True,'rulegen_two_300_update_trajectories':'separate epoch; not included in these 3000 updates'}
(HERE/'STRONG300_SUMMARY.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
print(json.dumps({'figure':'strong300_development_and_loss.png','summary':summary},sort_keys=True))
