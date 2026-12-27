"""Plot recovered saved endpoints; no new model calls or scoring."""
from pathlib import Path
import csv, hashlib, json, os
os.environ['MPLCONFIGDIR']='/tmp/wsp601614_comparison_mpl'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parent
source=root/'RECOVERED_ORIGINAL_RESULT.json'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='caa42cd2f97e07ee25f2f40a2101b9cf39cd2a823c9872c22e0624ac33ffdb9b'
d=json.loads(source.read_bytes())
formats=('train','qa','arrow','word_answer')
labels=('Original template','Q&A','Arrow','Word answer')
metrics=('correct','strict_firstline_exact','strict_fullgeneration_exact')
titles=('Frozen author score','Exact first line','Exact full generation')
arms=(('baseline_direct','Parent','#a4abb5'),('direct','New GPT edit','#117e89'),('training','Adam32','#b96e2b'))
plt.rcParams.update({'font.size':12,'svg.fonttype':'none','svg.hashsalt':'wsp-601614-v88-endpoints','axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,3,figsize=(17.2,6.3),sharey=True)
for ax,metric,title in zip(axes,metrics,titles):
 for j,(key,label,color) in enumerate(arms):
  values=[d['scores'][t][metric][key] for t in formats]
  positions=[i+(j-1)*.23 for i in range(4)]
  ax.barh(positions,values,height=.21,color=color,label=label)
  for y,v in zip(positions,values):ax.text(v+1,y,str(v),va='center',fontsize=10)
 ax.set_title(title,fontweight='bold',pad=14)
 ax.set_xlim(0,119);ax.set_xticks([0,28,57,85,114]);ax.set_xlabel('Correct out of 114')
 ax.grid(axis='x',color='#e1e1e1');ax.set_axisbelow(True);ax.spines['left'].set_visible(False)
axes[0].set_yticks(range(4),labels);axes[0].invert_yaxis()
fig.suptitle('New GPT weight edit and fixed Adam32 endpoint',fontsize=19,fontweight='bold',y=.985)
fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.55,.92),ncol=3,frameon=False)
fig.text(.54,.035,'Same parent, inputs and final parameter domain; known support; 114 previously exposed examples.\nFrozen all-format gate: GPT FAIL (Arrow 4 to 2); Adam32 PASS. Recovered saved endpoints; no new model calls.',ha='center',fontsize=10,color='#444444')
fig.subplots_adjust(left=.125,right=.99,top=.76,bottom=.20,wspace=.15)
files=[]
for ext in ('png','svg'):
 p=root/('comparison_scores.'+ext);assert not p.exists()
 fig.savefig(p,dpi=180,metadata={'Date':None} if ext=='svg' else None);files.append(p)
plt.close(fig)
p=root/'all_scores.csv'
with p.open('x',newline='') as f:
 writer=csv.writer(f);writer.writerow(['format','metric','parent','new_GPT','Adam32','n'])
 for t in formats:
  for metric in metrics:
   row=d['scores'][t][metric];writer.writerow([t,metric,row['baseline_direct'],row['direct'],row['training'],row['n']])
files.append(p)
m={'schema':'wsp-recovered-comparison-figure-v1','input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'matplotlib_version':matplotlib.__version__,'new_model_calls':0,'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
(root/'FIGURE_MANIFEST.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m))
