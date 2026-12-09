from pathlib import Path
import gzip,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
here=Path(__file__).resolve().parent
rows=json.loads(gzip.decompress((here/'tsp-confirmation.json.gz').read_bytes()))['rows']
review=json.loads((here/'INDEPENDENT_RESULT.json').read_text())
fig,(ax,bx)=plt.subplots(1,2,figsize=(10,4),constrained_layout=True,gridspec_kw={'width_ratios':[1,1.15]})
for k,role in enumerate(('ancestry_all','ordinary')):
    for r in rows:
        dx=(r['outputs']['rec_all']['L']-r['outputs'][role]['L'])/r['L0']*100
        if dx:ax.plot(dx,k+((r['i']*7%19)-9)/56,'o',ms=3,alpha=.58,color='#087e8b')
    z=review['primary'][role]
    ax.plot([z['mean']*100,z['upper_one_sided_bonferroni']*100],[k,k],color='#333',lw=3)
    ax.plot(z['mean']*100,k,'D',color='#333',ms=5)
    ax.annotate(str(z['paired_ties'])+' ties',(0,k),xytext=(4,10),textcoords='offset points',fontsize=8)
ax.axvline(0,ls=':',color='#4d5255');ax.axvline(-.2,ls='--',color='#a7482c')
ax.set(yticks=[0,1],yticklabels=['Fixed ancestry','Selected ordinary ILS'],ylim=(-.4,1.45),xlabel='Recursive minus control (% of initial length)',title='Matched candidate budget')
colors=('#ca6630','#127c81','#365880')
for name,c,role in zip(('Ordinary ILS','Recursive','OR-Tools GLS'),colors,('any_ordinary','any_rec','or_gls')):
    yy=[]
    for d in ('uniform','two','multi','jitter'):
        s=[r for r in rows if r['family']==d]
        yy.append(sum(r['outputs'][role]['L']/r['L0'] for r in s)/len(s))
    bx.plot(range(4),yy,'o-',label=name,color=c,lw=1.8,ms=5)
bx.set(xticks=range(4),xticklabels=['Uniform','2 clusters','5 clusters','Jittered grid'],ylabel='Mean route length / initial length',title='Identical 250 ms deadline')
bx.legend(frameon=False,fontsize=8);bx.grid(axis='y',alpha=.25)
for a in (ax,bx):a.spines[['top','right']].set_visible(False)
fig.savefig(here/'tsp_frontiers.png',dpi=160)
