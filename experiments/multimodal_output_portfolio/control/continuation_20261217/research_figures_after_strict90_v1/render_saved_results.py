"""Plot only previously saved, accepted results; no model or solver calls."""
from pathlib import Path
from fractions import Fraction
import csv
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

P = Path(__file__).resolve().parent
ROOT = P.parent
INPUTS = {
    'strict': ('continuous_policy_shared90_strict_real_v1/actual_one/RESULT.json', '6ad69ebb490b26580f4371c2dfe88fd3a0c146b4a6a387e5e5070485fb237464'),
    'upper': ('continuous_policy_exact_root_variance_v1/actual_one/RESULT.json', 'c253c1f6f0567befa0845d8fafd3ccd7c3b111408fc31737178945b7a8e093d5'),
    'candidates': ('continuous_policy_shared90_proposal_v2/actual_one/CANDIDATES.json', None),
    'time': ('continuous_time_ndu_scaling_v2/actual_one/COMPARISONS.json', None),
}
data, pins = {}, []
for key,(rel,digest) in INPUTS.items():
    path = ROOT/rel
    b = path.read_bytes()
    actual = hashlib.sha256(b).hexdigest()
    if digest:
        assert actual == digest
    else:
        parent = json.loads((path.parent/'MANIFEST.json').read_bytes())['files']
        row = next(x for x in parent if x['name'] == path.name)
        assert row['bytes'] == len(b) and row['sha256'] == actual
    data[key] = json.loads(b)
    pins.append({'path':rel,'bytes':len(b),'sha256':actual})

def rat(x):
    return Fraction(int(x[0]),int(x[1]))
def number(x):
    return float(rat(x))
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
                     'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,
                     'grid.alpha':0.18,'svg.fonttype':'none','savefig.dpi':190})
blue, orange, green, gray = '#2367a3','#bd5d2b','#21826b','#606b78'
def save(fig,name):
    fig.savefig(P/(name+'.png'),bbox_inches='tight',facecolor='white')
    fig.savefig(P/(name+'.svg'),bbox_inches='tight',facecolor='white')
    plt.close(fig)

strict = next(x for x in data['strict']['profile_bounds'] if x['profile']=='implicit_cubic_q8over9')
previous = next(x for x in data['upper']['profile_gaps'] if x['profile']=='implicit_cubic_q8over9')
lower = rat(strict['new_strongest_rigorous_lower'])
upper = rat(strict['previous_global_upper_unchanged'])
# The prior bound is read from its actual saved profile, not the display decimal.
old_keys = [k for k in previous if 'lower' in k]
old_candidates = [(k,v) for k,v in previous.items() if 'lower' in k and isinstance(v,list) and len(v)==2 and all(isinstance(t,str) for t in v)]
assert old_candidates
matching = [(k,rat(v)) for k,v in old_candidates if abs(float(rat(v))-0.6269311477944751)<1e-13]
assert matching
old_lower = matching[0][1]
assert lower > old_lower and upper > lower
gap_old, gap_new = upper-old_lower, upper-lower
fig,ax = plt.subplots(figsize=(9,4.3))
for y,lo,label,color in [(1,old_lower,'Previous accepted lower',gray),(0,lower,'Shared-90 strict lower',blue)]:
    ax.plot([float(lo),float(upper)],[y,y],color=color,lw=6,solid_capstyle='butt')
    ax.scatter([float(lo),float(upper)],[y,y],s=80,c=color,marker='|',linewidths=2)
    ax.text(float(lo),y+0.13,f'{float(lo):.10f}',ha='left',color=color)
    ax.text(float(upper),y+0.13,f'{float(upper):.10f}',ha='right',color=color)
    ax.text((float(lo)+float(upper))/2,y-0.18,f'gap upper = {float(upper-lo):.10f}',ha='center',color=color)
ax.set_yticks([1,0],['Previous','New shared head'])
ax.set_ylim(-0.52,1.6)
ax.set_xlim(float(old_lower)-0.001,float(upper)+0.001)
ax.set_xlabel('NDU value of the original fixed-catalogue shared policy class')
ax.set_title('Strict optimal-value enclosures: a higher feasible lower bound')
fig.text(0.13,0.01,'Intervals bound the optimum; they are not statistical confidence intervals. Upper bound unchanged.',fontsize=9,color=gray)
fig.subplots_adjust(bottom=0.25)
save(fig,'strict_optimality_bounds')

candidates = data['candidates']['result']['all27_exported_heads']
assert len(candidates)==27
rows=[]
for item in candidates:
    scores=item['numeric_scores']
    rows.append({'head_index':item['head_index'],'objective':item['training_profile'] or 'seed',
                 'lambda':str(rat(item['lambda'])) if item['lambda'] else '',
                 'ndu_numeric':scores['profiles']['implicit_cubic_q8over9']['global_mean'],
                 'min_guard_margin':min(v for row in scores['all24_guard_margins'] for v in row),
                 'all32_numeric_pass':scores['numeric_all32_pass'],
                 'all24_numeric_pass':scores['numeric_all24_guard_pass'],
                 'strict_role':{2:'A/B',15:'C'}.get(item['head_index'],'')})
with (P/'all27_saved_candidates.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
fig,(a,b)=plt.subplots(2,1,figsize=(10,7),sharex=True,gridspec_kw={'height_ratios':[1,1]})
for objective,label,color in [('mean','Mean-trained',blue),('implicit_cubic_q8over9','NDU-trained',orange)]:
    subset=[x for x in rows if x['objective']==objective]
    xpos=[Fraction(x['lambda']).denominator.bit_length()-1 for x in subset]
    a.scatter(xpos,[x['ndu_numeric'] for x in subset],s=40,c=color,label=label)
    b.scatter(xpos,[x['min_guard_margin'] for x in subset],s=40,c=color,label=label)
    rejected=[(k,x) for k,x in zip(xpos,subset) if not x['all24_numeric_pass'] or not x['all32_numeric_pass']]
    a.scatter([k for k,x in rejected],[x['ndu_numeric'] for k,x in rejected],marker='x',s=110,c='#a71930',linewidths=1.5)
    b.scatter([k for k,x in rejected],[x['min_guard_margin'] for k,x in rejected],marker='x',s=110,c='#a71930',linewidths=1.5)
a.set_title('All saved parameter-ray endpoints: value and feasibility are separate')
a.set_ylabel('Stored numeric NDU score')
a.legend(frameon=False,loc='lower left')
a.scatter([1,1],[rows[2]['ndu_numeric'],rows[15]['ndu_numeric']],s=145,facecolors='none',edgecolors=green,linewidths=1.5)
a.annotate('Strictly checked roles A/B and C',xy=(1,rows[15]['ndu_numeric']),xytext=(3,0.6315),arrowprops={'arrowstyle':'-','color':green},color=green)
b.axhline(0,color=gray,lw=1)
b.set_yscale('symlog',linthresh=1e-7)
b.set_ylim(-0.003,0.006)
b.set_ylabel('Smallest of 24 guard margins')
b.set_xlabel('Parameter interpolation weight from seed (saved endpoints only)')
b.set_xticks([0,1,2,4,6,8,10,12],['1','1/2','1/4','1/16','1/64','1/256','1/1024','1/4096'])
b.annotate('Mean path fails again at 1/32',xy=(5,rows[6]['min_guard_margin']),xytext=(6,-0.0012),arrowprops={'arrowstyle':'-','color':'#a71930'},color='#a71930')
fig.text(0.13,0.01,'Red crosses fail numeric screening. No intermediate points were evaluated; no whole-ray feasibility is claimed.',fontsize=9,color=gray)
fig.subplots_adjust(hspace=0.16,bottom=0.12)
save(fig,'saved_candidate_feasibility')

cases=data['time']['result']['all10_cases']
assert len(cases)==10
N=[x['N'] for x in cases]
scaled=[sum(number(v) for v in x['scaled_grid_interval'])/2 for x in cases]
fixed_hi=[number(x['fixed_combined_interval'][1]) for x in cases]
errors=[number(x['scaled_minus_reference_interval'][1]) for x in cases]
bounds=[number(x['analytic_Euler_error_upper']) for x in cases]
reference=sum(number(v) for v in cases[0]['reference_interval'])/2
fig,(a,b)=plt.subplots(1,2,figsize=(11,4.6))
a.semilogx(N,scaled,'o-',color=blue,label='Time-scaled recursion',base=2)
a.semilogx(N,fixed_hi,'v--',color=orange,label='Fixed per-step recursion: upper bound',base=2)
a.axhline(reference,color=green,ls=':',label='Continuous-time reference')
a.set_xlabel('Number of steps, fixed horizon T=2')
a.set_ylabel('Initial utility')
a.set_title('Time refinement requires preference scaling')
a.legend(frameon=False,fontsize=8,loc='center right')
b.loglog(N,errors,'o-',color=blue,label='Enclosed error: upper endpoint',base=2)
b.loglog(N,bounds,'--',color=gray,label='Proved analytic error bound',base=2)
b.set_xlabel('Number of steps N')
b.set_ylabel('Time-scaled value minus reference')
b.set_title('Deterministic grid error decreases')
b.legend(frameon=False,fontsize=8)
fig.text(0.13,0.01,'Saved exact-rational enclosures only. The fixed-per-step finite-N value remains positive; no stochastic PDE claim.',fontsize=9,color=gray)
fig.tight_layout(rect=(0,0.05,1,1))
save(fig,'time_scaling_saved_enclosures')

report={'schema':'hepta.saved-result-figures.v1','inputs':pins,'new_model_solver_or_candidate_evaluations':0,
        'all27_candidates_in_csv':True,'all10_time_cases_plotted':True,
        'bounds':{'previous_lower':[str(old_lower.numerator),str(old_lower.denominator)],
                  'new_lower':[str(lower.numerator),str(lower.denominator)],
                  'upper':[str(upper.numerator),str(upper.denominator)],
                  'gap_upper_relative_reduction':float((gap_old-gap_new)/gap_old)},
        'outputs':[]}
for path in sorted(P.iterdir()):
    if path.suffix in ('.png','.svg','.csv'):
        raw=path.read_bytes();report['outputs'].append({'name':path.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
(P/'FIGURE_MANIFEST.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
