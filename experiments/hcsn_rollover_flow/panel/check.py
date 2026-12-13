"""Recompute development fold summaries and repeated-training sensitivity."""
import argparse
from pathlib import Path
import numpy as np
from joint.check import read
from sparse.check import close
from .study import FOLDS,HERE,SPLIT_SEED,load_dev,channel_weights,PREFIX
from sparse.channel import settings
from sparse.packet import D


def check(root,data_root):
    actor_fold=np.random.default_rng(SPLIT_SEED).permutation(64)%4
    actors=read(root/'actors.csv')
    summary=read(root/'summary.csv')
    blocks=read(root/'folds.csv')
    choices=read(root/'decisions.csv')
    assert len(actors)==64*13 and len(summary)==13 and len(blocks)==4*13
    assert len(choices)==4*13
    bank={}
    for r in actors:
        i=int(r['actor'])
        assert actor_fold[i]==int(r['fold'])
        z=bank.setdefault(r['model'],np.full((64,3),np.nan))
        assert np.isnan(z[i]).all()
        z[i]=float(r['accuracy']),float(r['risk']),int(r['clips'])
    for r in summary:
        z=bank[r['model']]
        close(z[:,:2].mean(0),[float(r['accuracy']),float(r['risk'])])
        close(z[:,2].sum(),767)
        assert int(r['actors'])==64 and int(r['n'])==767
    for f in FOLDS:
        lock=read(root/f'lock{f}.csv')
        assert len(lock)==12
        held=actor_fold==f
        assert held.sum()==16
        n=int(bank['raw'][held,2].sum())
        assert all(int(r['n'])==767-n and int(r['fold'])==f for r in lock)
        for r in blocks:
            if int(r['split'])!=f:
                continue
            z=bank[r['model']][held]
            assert int(r['n'])==n and int(r['actors'])==16
            close(z[:,:2].mean(0),[float(r['accuracy']),float(r['risk'])])
            d=next(t for t in choices if int(t['fold'])==f and t['model']==r['model'])
            close(int(d['correct']),np.sum(z[:,0]*z[:,2]))
            raw=bank['raw'][held]
            close(int(d['correct'])-int(d['fixed'])+int(d['lost']),np.sum(raw[:,0]*raw[:,2]))
        if data_root:
            x,y,who,fold=load_dev(data_root)
            fit=fold!=f
            assert set(who[fit]).isdisjoint(set(who[~fit]))
            k=.16/np.maximum(np.diff(x[fit],axis=1).std((0,1)),1.)
            omega=channel_weights(x[fit],y[fit],fold[fit])
            for r in lock:
                close([float(r[f'k{j:02}'])for j in range(D)],k)
                close([float(r[f'omega{j:02}'])for j in range(D)],omega)
                base=settings(x[fit],r['mode'],int(r['limit']),k)
                close([float(r[f'base{j:02}'])for j in range(D)],base)
    for r in read(root/'differences.csv'):
        d=bank[r['model']]-bank[r['reference']]
        v=d[:,0]*100 if r['outcome']=='accuracy_pp' else -d[:,1]
        close(v.mean(),float(r['delta']))
        for f in FOLDS:
            close(v[actor_fold==f].mean(),float(r[f'fold{f}']))
    transfer=read(root/'transfer.csv')
    individual=read(root/'transfer_actors.csv')
    assert len(transfer)==4*13*3 and len(individual)==27*13
    for r in read(root/'transfer_summary.csv'):
        records=[t for t in transfer if t['model']==r['model']]
        for metric in ('accuracy','risk','variance','center_error','discordance'):
            close(float(r[metric]),np.mean([float(t[metric]) for t in individual if t['model']==r['model']]))
        close(float(r['risk']),float(r['variance'])+float(r['center_error']))
        for metric in ('accuracy','risk'):
            all_splits=[]
            for f in FOLDS:
                obs={t['split']:float(t[metric])for t in records if int(t['fold'])==f}
                close(obs['all'],.6*obs['familiar']+.4*obs['new'])
                all_splits.append(obs['all'])
            close(np.mean(all_splits),float(r[metric]))
    cells=read(root/'factor_cells.csv')
    factors=read(root/'factor.csv')
    by_person=read(root/'factor_actors.csv')
    assert len(factors)==13 and len(by_person)==13*27 and len(cells)==13*16
    for r in factors:
        group=[t for t in cells if t['model']==r['model']]
        assert len(group)==16
        close(float(r['risk']),np.mean([float(t['risk'])for t in group]))
        close(float(r['risk']),sum(float(r[k])for k in ('center','encoder','readout','coupled')))
        for k in ('risk','center','encoder','readout','coupled'):
            close(float(r[k]),np.mean([float(t[k])for t in by_person if t['model']==r['model']]))
        for u in group:
            if u['encoder']==u['readout']:
                match=next(t for t in transfer if t['model']==r['model'] and
                           t['fold']==u['encoder'] and t['split']=='all')
                for key in ('accuracy','risk'):
                    close(float(u[key]),float(match[key]))
    print('Verified 4 actor folds, 13 methods, 767 nested rows and 540 repeated queries.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--inputs',type=Path)
    args=p.parse_args()
    check(args.output,args.inputs)
