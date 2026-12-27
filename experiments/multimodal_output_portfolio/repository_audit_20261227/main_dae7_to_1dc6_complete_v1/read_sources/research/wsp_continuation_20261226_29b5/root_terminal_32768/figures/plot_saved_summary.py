#!/usr/bin/env python3
"""Render saved aggregate statistics; no models or new inference."""
import argparse, csv, hashlib, json
from fractions import Fraction
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, FormatStrFormatter

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--statistics',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); data=a.statistics.read_bytes()
    expected='b48097b623cdc5a3d7cb9615b15623e15817dd926cd83b153435d7f1e907bda4'
    assert hashlib.sha256(data).hexdigest()==expected
    s=json.loads(data); assert s['complete'] and s['count']==32768
    quality={x['proposal']:x for x in s['quality']}
    order=['b17','ball_direct','ball_adam','full_mlp_adam']
    labels=['B17','BallDirect','BallAdam','FullMLP Adam']; words=[17,49,49,4324]
    laws=['learned','independent']; a.out.mkdir(parents=True,exist_ok=True)
    csv_path=a.out/'Hepta_WSP_Root_Terminal_32768_20261227.csv'
    with csv_path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['candidate','law','worlds','changed_parameter_words','empirical_OOD_mean_delta_exact','empirical_OOD_mean_delta','conditional_model_quality_pass','registered_OOD_J_lower','positive','negative','zero'])
        w.writeheader()
        for name,n in zip(order,words):
            q=quality[name]
            for law in laws:
                x=q['empirical_OOD_mean'][law]
                w.writerow({'candidate':name,'law':law,'worlds':32768,'changed_parameter_words':n,'empirical_OOD_mean_delta_exact':x,'empirical_OOD_mean_delta':format(float(Fraction(x)),'.17g'),'conditional_model_quality_pass':q['conditional_model_quality_pass'],'registered_OOD_J_lower':q['OOD_improvement_lower']['J'] if q['OOD_improvement_lower'] else '',**q['sign_counts'][law]})
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'svg.hashsalt':'hepta-root-terminal-32768-v1'})
    fig,ax=plt.subplots(figsize=(11.4,6.8)); fig.subplots_adjust(left=.19,right=.96,top=.78,bottom=.24)
    for law,color,offset in zip(laws,['#236F96','#AD6C2C'],[-.17,.17]):
        values=[float(Fraction(quality[n]['empirical_OOD_mean'][law])) for n in order]
        bars=ax.barh([i+offset for i in range(4)],values,height=.28,color=color,label=law.capitalize()+' evaluation law')
        for bar,v in zip(bars,values):
            ax.text(v+(.00022 if v>=0 else -.00022),bar.get_y()+bar.get_height()/2,f'{v:+.5f}',ha='left' if v>=0 else 'right',va='center',fontsize=10)
    ax.axvline(0,color='#484848',linewidth=1)
    ax.set_yticks(range(4),[f'{label}\n{n:,} edited words' for label,n in zip(labels,words)])
    ax.invert_yaxis(); ax.set_xlim(-.0132,.0138)
    ax.xaxis.set_major_locator(MultipleLocator(.004)); ax.xaxis.set_major_formatter(FormatStrFormatter('%+.3f'))
    ax.grid(axis='x',alpha=.15); ax.set_axisbelow(True)
    ax.set_xlabel('Empirical OOD mean-utility change (original utility units)',labelpad=12)
    ax.legend(loc='lower left',frameon=False,fontsize=10)
    fig.text(.055,.94,'Guarded terminal edits: 32,768 new OOD worlds',fontsize=19,weight='bold')
    fig.text(.055,.888,'Frozen candidates; edits apply only at the initial state when the parent already submits.',fontsize=11.5,color='#444444')
    fig.text(.055,.837,'Conditional quality gate: BallDirect, BallAdam and FullMLP pass; B17 fails.',fontsize=11.5,color='#174F49')
    fig.text(.055,.135,'Each passing graph has registered OOD J improvement lower bound 0.0001 and equal-mixture bound 0.00005.',fontsize=10)
    fig.text(.055,.101,'IID behavior is unchanged. Empirical risk and decision counts are unchanged, so these empirical mean changes equal J changes.',fontsize=9.5)
    fig.text(.055,.067,'Population risk: non-increase under frozen model and sampling premises. No pairwise Direct-versus-Adam claim.',fontsize=9.5)
    fig.text(.055,.033,'Source: frozen aggregate statistics and independently reviewed saved records; no new inference for this figure.',fontsize=9,color='#555555')
    png=a.out/'Hepta_WSP_Root_Terminal_32768_20261227.png'; svg=a.out/'Hepta_WSP_Root_Terminal_32768_20261227.svg'
    fig.savefig(png,dpi=190,facecolor='white',metadata={'Title':'Guarded terminal edits: 32768 OOD worlds','SourceSHA256':expected})
    fig.savefig(svg,facecolor='white',metadata={'Title':'Guarded terminal edits: 32768 OOD worlds','Date':None,'Description':'Source statistics SHA256: '+expected})
    plt.close(fig)
    m={'schema':'hepta.wsp.aggregate-figure.v1','source_statistics':{'bytes':len(data),'sha256':expected},'new_worlds':0,'new_model_calls':0,'confidence_intervals_plotted':False,'empirical_J_equality_requires_saved_tail_identity':True,'files':{}}
    for f in [Path(__file__),csv_path,png,svg]:
        b=f.read_bytes(); m['files'][f.name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    (a.out/'FIGURE_MANIFEST.public.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
    print(json.dumps(m))

if __name__=='__main__': main()
