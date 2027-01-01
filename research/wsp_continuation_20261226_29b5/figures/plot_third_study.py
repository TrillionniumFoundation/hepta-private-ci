"""Plot same-sample empirical contrasts; no confidence bars are implied."""
from pathlib import Path
import csv, hashlib, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent/'model_fosd/audit/INDEPENDENT_FOSD_AUDIT.public.json'
OUT = ROOT
OUT.mkdir(exist_ok=True)
data = json.loads(SRC.read_text())
rows = {(r['law'],r['candidate'],r['parent']):{k:(v[0]+v[1])/2 for k,v in r['candidate_minus_parent'].items()}
        for r in data['differences'] if r['cohort']=='pooled'}
labels = ['Direct','Adam','Clock + Direct','Clock + Adam','FOSD + Direct','FOSD + Adam']
names = ['direct','adam','gated_direct','gated_adam','fosd_direct','fosd_adam']
derived = {}
for law in ('learned','independent'):
    for n in ('fosd_direct','fosd_adam'):
        derived[law,n] = rows[law,n,'e6']
    for n,guard in [('direct','fosd_direct'),('adam','fosd_adam'),('gated_direct','fosd_direct'),('gated_adam','fosd_adam')]:
        derived[law,n] = {k:rows[law,guard,'e6'][k]-rows[law,guard,n][k] for k in ('mean','risk','calls','J')}
csvpath=OUT/'Hepta_WSP_Third_Study_Pooled_20261226.csv'
with csvpath.open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['law','method','delta_mean','risk_improvement','task_calls_saved','delta_J','estimate_kind'])
    for law in ('learned','independent'):
        for n in names:
            r=derived[law,n]
            w.writerow([law,n,r['mean'],-r['risk'],-r['calls'],r['J'],'same-sample empirical point estimate; no population pass'])
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                     'axes.titleweight':'bold','svg.fonttype':'none','figure.facecolor':'white'})
fig,axes=plt.subplots(2,2,figsize=(13.6,8.8))
specs=[('mean',1e3,'Mean reward improvement (×10⁻³)'),('risk',-1e3,'CVaR₉₅ reduction (×10⁻³)'),
       ('calls',-1,'Task decisions saved'),('J',1e3,'Composite objective improvement (×10⁻³)')]
x=np.arange(len(names));width=.35
colors={'learned':'#3853A4','independent':'#14998C'}
for ax,(metric,factor,title) in zip(axes.ravel(),specs):
    ax.axhline(0,color='#363E4B',linewidth=.8,zorder=2)
    for side,law in enumerate(('learned','independent')):
        vals=[derived[law,n][metric]*factor for n in names]
        ax.bar(x+(side-.5)*width,vals,width,color=colors[law],label='Model law' if law=='learned' else 'Independent law',zorder=3)
    ax.set_title(title,loc='left',pad=12)
    ax.set_xticks(x,labels,rotation=22,ha='right');ax.grid(axis='y',color='#E5E8EE',linewidth=.65,zorder=0)
    ax.margins(y=.17);ax.ticklabel_format(axis='y',style='plain',useOffset=False)
axes[0,0].legend(frameon=False,loc='lower left',ncol=2)
fig.suptitle('E6: frozen weight edits and analytic control on the same fresh worlds',x=.08,y=.975,ha='left',fontsize=17,fontweight='bold')
fig.text(.08,.933,'512 paired IID/OOD blocks · 1,024 worlds · 7 policies · 14,336 complete payoff distributions',fontsize=11,color='#475064')
fig.text(.08,.026,'All panels: improvement over the unchanged E6. Higher is better. These are empirical estimates, not confidence bounds.',fontsize=10,color='#475064')
fig.text(.08,.006,'0 of 42 preregistered joint population gates passed. FOSD guarantees use the model law. Auxiliary guard compute is excluded from J.',fontsize=10,color='#475064')
fig.subplots_adjust(left=.08,right=.985,bottom=.16,top=.865,hspace=.48,wspace=.22)
for ext in ('png','svg'):
    fig.savefig(OUT/f'Hepta_WSP_Third_Study_Pooled_20261226.{ext}',dpi=180,bbox_inches='tight',facecolor='white')
manifest={'schema':'hepta.wsp.same-sample-figure.v1','source_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),
          'source':'INDEPENDENT_FOSD_AUDIT.public.json','same_fresh_study_only':True,
          'contrasts_for_plain_and_clock_arms':'derived by subtraction of saved empirical differences against the same guard',
          'confidence_intervals_plotted':False,'gate_passes':0,'gate_rows':42,
          'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}for p in OUT.glob('Hepta_WSP_Third_Study_Pooled_20261226.*')}}
(OUT/'FIGURE_SOURCE.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
print(json.dumps({'files':manifest['files'],'source_sha256':manifest['source_sha256']}))
