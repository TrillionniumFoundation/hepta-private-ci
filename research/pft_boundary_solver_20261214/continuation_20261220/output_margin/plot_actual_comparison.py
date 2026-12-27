"""Plot the registered fixed-task energy and separate evaluation NLL results."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    data = json.loads(args.results.read_text())
    if not data['complete'] or not data['final_parent_restored']:
        raise ValueError('the completed, restored run is required')
    cases = data['cases']
    methods = ['equalities', 'margin_qp']
    colors = ['#315779', '#D66C35']
    labels = ['Cross-prefix equalities', 'Minimum-energy margin QP']
    values = [{arm['method']: arm for arm in c['arms']} for c in cases]
    ticks = [f"{c['id'].removeprefix('case_')}\n{len(c['target_tokens'])} tokens" for c in cases]
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none'})
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), gridspec_kw={'width_ratios': [1, 1.12]})
    fig.patch.set_facecolor('#FAFAF7')
    x = np.arange(len(cases))
    for ax in axes:
        ax.set_facecolor('#FAFAF7')
        ax.set_xticks(x, ticks)
        ax.tick_params(axis='x', labelsize=8)
        ax.grid(axis='y', color='#DCE1E4', linewidth=.65, alpha=.8)
        ax.set_axisbelow(True)
    for i, method in enumerate(methods):
        offset = (i - .5) * .27
        energy = np.array([v[method]['solver']['energy'] for v in values])
        nll = np.array([v[method]['retention']['mean_nll_change'] for v in values])
        axes[0].scatter(x+offset, energy, color=colors[i], marker=['o','D'][i],
                        s=45, label=labels[i], zorder=4)
        axes[1].bar(x+offset, nll, width=.25, color=colors[i], alpha=.92,
                    label=labels[i], zorder=3)
        for j, v in enumerate(values):
            if not v[method]['joint_boundary_passed']:
                axes[0].scatter(j+offset, energy[j], marker='x', s=110, color='#A9202B',
                                linewidths=1.8, zorder=5)
    for j,v in enumerate(values):
        axes[0].plot([j-.135,j+.135],[v[m]['solver']['energy'] for m in methods],
                     color='#9DAAB2',linewidth=.8,zorder=2)
    axes[0].set_yscale('log')
    axes[0].set_ylabel('Proposal energy  ½ ||U||²  (log scale)')
    axes[0].set_title('The QP uses less parameter energy', loc='left', fontweight='bold')
    axes[1].set_ylabel('Mean NLL change vs parent (nats/token)')
    axes[1].set_title('Evaluation NLL still gets worse', loc='left', fontweight='bold')
    axes[1].axhline(0,color='#233C4A',linewidth=.8)
    axes[0].legend(frameon=False, fontsize=9, loc='upper left')
    fig.suptitle('Exact target generation does not imply preserved language quality',
                 x=.07,ha='left',fontsize=17,fontweight='bold',color='#183B4E',y=.98)
    fig.text(.07,.895,'Pythia-14M  •  10 fixed tasks  •  16 constrained contexts  •  64 separate evaluation contexts',
              fontsize=10,color='#425C68')
    fig.text(.07,.075,'All 20 target sequences including EOS were generated correctly. Joint generation/preservation passed 18/20.',fontsize=9,color='#425C68')
    fig.text(.07,.035,'Red ×: original preservation-logit threshold failed. Positive NLL change is worse. The evaluation panel was excluded from editing.',fontsize=9,color='#425C68')
    fig.subplots_adjust(left=.07,right=.985,top=.81,bottom=.20,wspace=.25)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output,dpi=220,facecolor=fig.get_facecolor())
    fig.savefig(args.output.with_suffix('.svg'),facecolor=fig.get_facecolor())
    plt.close(fig)
    print(json.dumps({'png':str(args.output),'svg':str(args.output.with_suffix('.svg'))}))


if __name__ == '__main__':
    main()
