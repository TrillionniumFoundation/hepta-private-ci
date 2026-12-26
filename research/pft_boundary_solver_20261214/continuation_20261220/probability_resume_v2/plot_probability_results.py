"""Plot saved, reviewed actual-model probability and observation results."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-prefix', required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    review = json.loads((source/'ACTUAL_ORIGINAL_COORDINATE_REVIEW.json').read_text())
    assert review['passed'] and len(review['records']) == 8
    records = review['records']
    methods = ['exact_logodds_minimum_energy','quarter_energy_logodds_least_squares']
    names = ['Exact log-odds boundary','Quarter-energy residual fit']
    colors = ['#cf6b32','#355f7d']
    groups = [[r for r in records if r['method']==m] for m in methods]
    lengths = [r['target_length'] for r in groups[0]]
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':13,'axes.spines.top':False,
                         'axes.spines.right':False,'svg.fonttype':'none'})
    fig, axes = plt.subplots(1,2,figsize=(15,6.4),dpi=180)
    fig.set_facecolor('#fafbf8')
    fig.subplots_adjust(left=.075,right=.98,bottom=.23,top=.73,wspace=.32)
    fig.text(.075,.94,'A probability boundary can be solved; quality still has a cost',
             fontsize=23,weight='bold',color='#183b4b')
    fig.text(.075,.87,'Pythia-14M  |  fixed parent and readout  |  all target lengths include EOS',
             fontsize=14,color='#496674')
    for ax in axes:
        ax.set_facecolor('#fafbf8');ax.grid(axis='y',alpha=.19);ax.set_axisbelow(True)
        ax.set_xticks(range(4),[f'{n} tokens' for n in lengths]);ax.tick_params(axis='x',pad=10)
    axes[0].set_title('Actual target-path probability',loc='left',weight='bold',pad=15)
    axes[0].axhline(.95,color='#777777',ls='--',lw=1.2,zorder=1)
    for rows,name,color in zip(groups,names,colors):
        axes[0].plot(range(4),[r['path_probability'] for r in rows],marker='o',lw=2.2,
                     color=color,label=name,markersize=7)
    axes[0].scatter([2],[groups[0][2]['path_probability']],marker='x',s=110,
                    linewidth=2.3,color='#a32032',zorder=5)
    axes[0].set_yscale('log');axes[0].set_ylim(.002,1.6)
    axes[0].set_ylabel('Probability of the complete target sequence')
    axes[0].legend(loc='lower right',frameon=False,fontsize=11)
    axes[1].set_title('NLL change on 64 separate contexts',loc='left',weight='bold',pad=15)
    x=np.arange(4);width=.31
    for i,(rows,name,color) in enumerate(zip(groups,names,colors)):
        axes[1].bar(x+(i-.5)*width,[r['retention_nll_change'] for r in rows],width,
                    color=color,label=name,alpha=.9)
    axes[1].set_ylim(0,1.05);axes[1].set_ylabel('Mean change vs parent (nats/token)')
    fig.text(.075,.12,'All four exact constructions pass registered probability agreement, greedy and protection gates.',
             fontsize=11.8,color='#496674')
    fig.text(.075,.075,'Red x: the strict 0.95 bound fails at 17 tokens (0.9499999474). Positive NLL change is worse.',
             fontsize=11.8,color='#496674')
    fig.text(.075,.03,'All fixed-budget probability boundaries fail. Evaluation contexts were excluded from fitting and selection.',
             fontsize=11.8,color='#496674')
    args.output_prefix.parent.mkdir(parents=True,exist_ok=True)
    for extension in ['png','svg']:
        fig.savefig(args.output_prefix.with_suffix('.'+extension),facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == '__main__':
    main()
