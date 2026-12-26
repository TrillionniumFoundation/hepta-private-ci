"""Plot every fixed D8 mask from one complete saved-output audit; no model calls."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser();p.add_argument('--audit',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    raw=Path(a.audit).read_bytes();r=json.loads(raw)
    assert r['schema']=='wsp-D8-original-cloud-independent-saved-output-audit-v1'
    assert r['complete'] is True and r['failure'] is None and r['new_target_calls']==0
    out=Path(a.output);out.mkdir(mode=0o700,exist_ok=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    masks=[f'{i:03b}' for i in range(8)];formats=['train','qa','arrow','word_answer']
    metrics=['correct','strict_firstline_exact','strict_fullgeneration_exact']
    titles=['Frozen author score','Strict first-line equality','Strict whole-generation equality']
    fig,axes=plt.subplots(2,2,figsize=(12.6,10.4),layout='constrained')
    plt.rcParams.update({'svg.fonttype':'none','font.family':'DejaVu Sans'})
    all_scores={}
    for ax,metric,title in zip(axes.flat,metrics,titles):
        source=r['primary_scores'] if metric=='correct' else r['strict_scores']
        values=np.array([[source[m+'/'+f][metric] for f in formats] for m in masks],dtype=int)
        assert values.shape==(8,4) and np.all((0<=values)&(values<=114))
        im=ax.imshow(values,vmin=0,vmax=114,cmap='cividis',aspect='auto')
        ax.set_xticks(range(4),['Train template','Q/A','Arrow','Word-answer'],rotation=15)
        ax.set_yticks(range(8),masks);ax.set_ylabel('Mask (gate / up / down)');ax.set_title(title)
        for i in range(8):
            for j in range(4):ax.text(j,i,str(values[i,j]),ha='center',va='center',color='white' if values[i,j]<58 else 'black',fontsize=11)
        fig.colorbar(im,ax=ax,shrink=.76,label='Correct of 114')
        all_scores[metric]=values.tolist()
    ax=axes.flat[3];ppl=[r['PPL'][m]['saved_perplexity'] for m in masks]
    assert all(x>0 and np.isfinite(x) for x in ppl)
    ax.barh(range(8),ppl,color='#507f91');ax.invert_yaxis();ax.set_yticks(range(8),masks)
    ax.axvline(ppl[0],color='#cf692e',linestyle='--',linewidth=1.4,label='000 parent baseline')
    ax.set_xlim(0,max(ppl)*1.18);ax.set_xlabel('WikiText perplexity (24 fixed windows; lower is better)')
    ax.set_ylabel('Mask (gate / up / down)');ax.set_title('All eight retained PPL measurements')
    for i,value in enumerate(ppl):ax.text(value+max(ppl)*.015,i,f'{value:.4f}',va='center',fontsize=10)
    ax.legend(loc='lower right',fontsize=8)
    fig.suptitle('One retained GPT candidate: all eight whole-slice diagnostics',fontsize=16)
    fig.supxlabel('Same 114 exposed countries in every format. Fixed order 000–111; no best-mask selection.\nSubset support and actual norm vary; the original full-candidate result is not replaced.',fontsize=10)
    for extension in ('png','svg'):fig.savefig(out/('D8_ALL_EIGHT_AUDITED.'+extension),dpi=200)
    plt.close(fig)
    provenance={'schema':'wsp-D8-audited-static-figure-v1','audit_bytes':len(raw),'audit_sha256':hashlib.sha256(raw).hexdigest(),
        'all_masks':masks,'all_formats':formats,'scores':all_scores,'perplexities':ppl,
        'new_model_calls':0,'candidate_or_mask_selected':None,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (out/'FIGURE_INPUTS.json').write_text(json.dumps(provenance,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'files':[x.name for x in sorted(out.iterdir())],'new_model_calls':0}))


if __name__=='__main__':main()
