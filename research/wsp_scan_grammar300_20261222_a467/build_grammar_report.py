from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
ROOT=HERE/'rulegen_cpu_epoch_v1'
runs=[json.loads((ROOT/'runs'/name/'result.json').read_bytes()) for name in ['rulegen_grad_full_lr0','rulegen_grad_full_lr1']]
epoch=json.loads((ROOT/'EPOCH_RESULT.json').read_bytes())
checks=[dict(patch_id=None,score=0,n_changed=0,query_index=-1)]
for r in runs:
    for check in r['selection']['checks']:
        x=dict(check);x['patch_id']='lr'+str(r['selection']['lr_index'])+'/'+x['patch_id'];x['query_index']=r['selection']['lr_index']*4+x['query_index'];checks.append(x)
selected=min(checks,key=lambda x:(-x['score'],x['n_changed'],x['query_index']))
assert selected['patch_id']=='lr0/step300' and selected['score']==2528
summary={'completed':True,'updates':600,'dev_queries':8,'fit_rows':2065,'extra_grammar_labels':2000,
 'global_selection':{k:selected[k] for k in ('patch_id','score','n_changed','query_index')},
 'selected_historical_score':runs[0]['scores']['selected'],'epoch':epoch,'fresh_blind_test':False,
 'fit_test_input_overlap':684,'test_rows_not_in_fit':1884,'unseen_in_fit_new_correct':1872,
 'reference_WSP':{'changed':257,'new_correct':2563,'old_correct':996,'original_LLM_discovery_reproduced':False}}
(HERE/'GRAMMAR300_SUMMARY.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
lines=['| LR | Step | Development S | Changed F32 coordinates | Training CE |','|---:|---:|---:|---:|---:|']
for r in runs:
    for c,d in zip(r['candidates'],r['selection']['checks']):lines.append(f"| {r['lr']} | {c['steps']} | {d['score']} | {c['changed_bitwise']} | {c['training_ce']:.9g} |")
(HERE/'GRAMMAR300_TABLE.md').write_text('\n'.join(lines)+'\n')
fig,axes=plt.subplots(1,3,figsize=(16,5.8))
for r in runs:axes[0].plot([c['steps'] for c in r['candidates']],[x['score'] for x in r['selection']['checks']],marker='o',label='LR '+str(r['lr']))
axes[0].axhline(0,color='#64748b',linestyle='--',label='Parent');axes[0].set_xscale('log');axes[0].set_xlabel('Completed Adam updates');axes[0].set_ylabel('Development fixed minus broken');axes[0].legend(frameon=False)
names=['Parent / 65-label selection','Grammar BP, selected','Published WSP replay'];new=[0,2556/2568,2563/2568];old=[.996,.952,.996]
for i,data in enumerate([new,old],1):
    axes[i].bar(range(3),data,color=['#64748b','#ea580c','#2563eb']);axes[i].set_xticks(range(3),names,rotation=18,ha='right');axes[i].set_ylim(0,1.08)
    axes[i].set_ylabel(['New composition exact match','Old-task exact match'][i-1])
    for j,v in enumerate(data):axes[i].text(j,v+.02,f'{v:.2%}',ha='center')
for ax in axes:ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
fig.suptitle('Grammar information recovers composition; full-network training damages retention',fontweight='bold',fontsize=15)
fig.text(.015,.015,'Historical, exposed SCAN test. Grammar BP includes 684 of 2,568 new test inputs in its fit set.\nOn the other 1,884 inputs: 1,872 correct. WSP is a fixed published edit; discovery costs and information differ.',fontsize=10)
fig.tight_layout(rect=[0,.12,1,.91]);fig.savefig(HERE/'grammar300_quality_and_selection.svg',bbox_inches='tight');fig.savefig(HERE/'grammar300_quality_and_selection.png',dpi=160,bbox_inches='tight')
print(json.dumps({'selected':summary['global_selection'],'CPU':epoch['aggregate_child_CPU_seconds'],'wall':epoch['wall_seconds']}))
