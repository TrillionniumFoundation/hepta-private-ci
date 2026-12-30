"""Verify stored links and official in-window decisions without external datasets or Rust."""
from pathlib import Path
import json
import guard as G
from calendar_form.contract import canonical,require
ROOT=G.ROOT
S=G.S


def load(name):
    raw=(ROOT/(name+'.json')).read_bytes()
    doc=json.loads(raw)
    require(canonical(doc)+b'\n'==raw)
    require(doc['authority']=='DENY_ALL' and not doc['executed'] and doc['external_actions']==0)
    return doc,S.h(raw)


def main():
    lock=G.lock()
    source,seal=load('SOURCES')
    pred,proof=load('PREDICTIONS')
    main,summary=load('RESULTS')
    extra,_=load('EXTRA')
    support,code=load('STABILITY_LOCK')
    cert,_=load('STABILITY')
    trial,spec=load('REGION_LOCK')
    region,rolled=load('REGION')
    comparison,_=load('REGION_RESULT')
    require(source['lock']==pred['lock']==main['lock']==extra['lock']==support['parent']==trial['parent']==lock)
    require(pred['sources']==cert['sources']==region['sources']==seal and main['proof']==proof)
    require(pred['bundle']==S.h(G.weights()[0]))
    require(cert['spec']==code and cert['primary']==comparison['primary']==summary)
    require(region['lock']==spec and rolled==comparison['proof'])
    programs={**trial['programs'], 'stability.py':support['program'],'audit.py':extra['program'],
              'guard_check.py':main['program'],'region_check.py':comparison['program']}
    require(support['checker']==programs['guard_check.py'])
    for name,expected in programs.items():
        require(expected==S.h((ROOT/name).read_bytes()))
    require(len(pred['records'])==9 and len({r['binding'] for r in pred['records']})==9)
    for i,r in enumerate(pred['records']):
        require(r['authority']=='DENY_ALL' and r['external_actions']==r['resource_failures']==0)
        require(r['ticks']==r['commits']==r['generic_denials']==2050 and r['weights']==pred['weights'])
        require(r['slot']==i and r['late']==([2049] if i==7 else []))
        readouts=[]
        answers=[]
        for event,network in zip(r['window'],r['operators'],strict=True):
            tick=event['n']
            admitted=network['network']['admitted']
            word=admitted.bit_length()-1
            pressure=15 if word<0 else word
            drive=[(1-2*(j^pressure).bit_count())*(1<<24) for j in range(10)]
            require(event['drive_q24']==drive)
            error=max(abs(x-y) for x,y in zip(drive,event['prediction_q24'],strict=True))
            within=tick in (2048,2049) and error<=268
            require(event['error']==error and event['abstain']==(not within))
            if within:readouts.append([tick,word])
            chosen=word if within and 0<=word<9 and tick not in r['late'] else 9
            require(event['selected']==chosen)
            if chosen!=9:answers.append([tick,chosen])
        require(readouts==r['readouts']==main['physical'][i]['readouts'])
        require(answers==r['role']==main['physical'][i]['role'])
    for key,p in main['panels'].items():
        for v in p['methods'].values():
            require(v['answered']+v['refused']==p['n'])
            if 'correct' in v:require(v['correct']+v['error']==v['answered'])
        if key in cert['panels']:
            c=cert['panels'][key]
            require(c['initial_answers']==c['certified']+sum(c['first_failure'].values()))
            require(c['initial_answers']==p['methods']['new']['answered'])
            require(comparison['scores'][key]['supported']==p['methods']['new'])
    print('stored receipts and timing decisions verified',main['totals'])


if __name__=='__main__':
    main()
