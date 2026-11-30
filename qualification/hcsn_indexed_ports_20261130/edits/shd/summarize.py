"""Aggregate complete held speakers separately from familiar-voice official recordings."""
import argparse
import json
from pathlib import Path
import numpy as np
from shd import ARMS,HEADS,filehash


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);root=ap.parse_args().root
    official=json.loads((root/'res_official.json').read_text())
    internal=[json.loads(p.read_text()) for p in sorted(root.glob('res_*.json')) if p.name!='res_official.json']
    assert len(internal)==10
    prep=json.loads((root/'preparation.json').read_text())
    for r in [official,*internal]:
        assert filehash(root/f"pred_{r['id']}.npz")==r['held_prediction_sha256']
    agg={}
    for kind in ARMS:
        for head in HEADS:
            label=kind+'_'+head
            regs=[r['result']['time']['rows'][label]['leftout']['accuracy'] for r in internal]
            item={'internal_speaker_ids':[r['id'] for r in internal],'auxiliary_accuracy_by_speaker':regs,
                  'auxiliary_subject_average':float(np.mean(regs))}
            for order in ('time','shuffle'):
                d=official['result'][order]['rows'][label]
                item[order]={'speaker4':d['per_speaker']['4'],'speaker5':d['per_speaker']['5'],
                              'unseen':d['unseen']['accuracy'],'familiar':d['familiar']['accuracy'],
                              'official_all':d['full_official']['accuracy'],'head_fit_seconds':d['head_fit']}
            agg[label]=item
    comp={}
    for arm in ('hard_lif','raw','moments','residual_lif','static'):
        control=agg[arm+'_ridge'];financial=agg['prices_ridge']
        c={k:financial['time'][k]-control['time'][k] for k in ('speaker4','speaker5','unseen')}
        a=np.array(financial['auxiliary_accuracy_by_speaker'])-np.array(control['auxiliary_accuracy_by_speaker'])
        c['auxiliary_subject_mean_delta']=float(a.mean())
        ix=np.random.default_rng(81306).integers(0,10,(10000,10))
        c['auxiliary_subject_bootstrap']=np.quantile(a[ix].mean(1),[.025,.975]).tolist()
        comp[arm]=c
    passed=all(min(comp[k]['speaker4'],comp[k]['speaker5'])>=.02 and comp[k]['auxiliary_subject_mean_delta']>0 for k in ('hard_lif','raw'))
    summary={'dataset':prep,'primary_pass':passed,'arms':agg,'price_minus_controls_ridge':comp,
             'chronological_held_encoders':official['result']['time']['held_encoding']}
    (root/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
