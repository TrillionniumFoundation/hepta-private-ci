"""Plot the two retrieval directions and the cost in caption generalization."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
root=Path(__file__).resolve().parent
r=json.loads((root/'bilateral_results.json').read_text())['seeds']
arms=('parent','image_only','bilateral')
colors=('#707b83','#b65740','#16766a')
labels=('Parent', 'Image-only edit', 'Paired edit')
fig,axes=plt.subplots(1,4,figsize=(11.7,3.5),gridspec_kw={'wspace':.54})
titles=['Requested caption\nstrict top-1','Old image queries\nchanged top caption','Old caption queries\nchanged top image','Other true captions\nimage-to-text R@5']
for i,(ax,title) in enumerate(zip(axes,titles)):
    for j,method in enumerate(arms):
        a=[z['rows'][method] for z in r.values()]
        if i==0:values=[z['views']['native']['strict']/128 for z in a]
        elif i==1:values=[z['old_image_flips']/z['old_images'] for z in a]
        elif i==2:values=[z['old_caption_flips']/z['old_captions'] for z in a]
        else:values=[z['other_same_image_caption_r5'] for z in a]
        y=100*np.array(values)
        ax.bar(j,y.mean(),width=.6,color=colors[j])
        ax.scatter(np.array([j-.08,j,j+.08]),y,s=10,color='#1a2d32',zorder=3)
        ax.text(j,y.max()+[2.5,.037,2.5,.45][i],f'{y.mean():.2f}',ha='center',fontsize=9)
    ax.set_title(title,loc='left',fontsize=11,weight='semibold')
    ax.set_ylim(0,[114,.8,115,15][i]);ax.set_xticks([])
    ax.spines[['top','right','bottom']].set_visible(False)
    ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.tick_params(labelsize=8)
axes[0].set_ylabel('Percent')
handles=[plt.Rectangle((0,0),1,1,color=c) for c in colors]
fig.legend(handles,labels,loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.5,.00))
fig.subplots_adjust(bottom=.18,top=.78)
fig.suptitle('128 requested COCO image–caption edits on three frozen towers',x=.064,ha='left',weight='bold',fontsize=14)
fig.savefig(root/'retrieval.svg',bbox_inches='tight')
