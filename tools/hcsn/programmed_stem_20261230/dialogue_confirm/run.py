"""Commit visible-prefix decisions for each cohort before scoring any of them."""
from pathlib import Path
import sys,json,argparse
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_transfer.model import need
from dialogue_ground import old as O,transfer as U
from dialogue_confirm import overlap as H,trace as L,probes as P,score as Q,test

PRE='a3255ae133838abd2379dea7c0935e6ecd96286117f46d18d769a4a9dd3ca0b4'
FILES=('PRELOCK.json','OVERLAP.json','run.py','state.py','model.py','WEIGHTS.json','PROTOCOL_ZH.md',
       'trace.py','probes.py','score.py','test.py')


def verify(pin):
    H.verify(PRE)
    h=H.save('LOCK',pin is None,pre=PRE,sha256={n:H.digest(n) for n in FILES})
    need(pin is None or h==pin)
    return h


def replay(records,state,pin,collect=False):
    verify(pin)
    need(state['receipt']==H.digest('OVERLAP.json'))
    H.save('TEST',collect,lock=pin,checks=test.run())
    inventory={}
    proofs={}
    kept={}
    proofs['old'],kept['old']=L.old_panel(records)
    previous=state['sgd_terms']
    for part in ('test','dev','train'):
        exclude=state['prior'] if part=='train' else previous
        counts,markers,trial,terms=L.panel(state,part,exclude)
        inventory[part]=counts
        proofs[part]=markers
        kept[part]=trial
        if part=='test':
            previous=previous|terms
        print('predicted',part,counts['totals']['user_prefixes'],flush=True)
    verify(pin)
    roster=H.save('SPLIT',collect,lock=pin,parts=inventory)
    receipt=H.save('DECISIONS',collect,lock=pin,split=roster,parts=proofs)
    reports={}
    timing={}
    stress={}
    for part,(panels,paths,trials) in kept.items():
        for name,rows in panels.items():
            reports[part+'.'+name]=Q.measure(rows)
        if part!='old':
            timing[part]=Q.timing(paths)
        stress[part]=P.summarize(trials)
    verify(pin)
    H.save('RESULTS',collect,lock=pin,decisions=receipt,panels=reports)
    H.save('TIMING',collect,lock=pin,decisions=receipt,parts=timing)
    H.save('PRESSURE',collect,lock=pin,decisions=receipt,parts=stress)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('data',type=Path)
    parser.add_argument('--lock',required=True)
    a=parser.parse_args()
    verify(a.lock)
    records,bank=O.load(a.data)
    s=H.overlap(bank,PRE,False)
    del bank
    replay(records,s,a.lock)
