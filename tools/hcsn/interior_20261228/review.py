"""Verify stored evidence offline without model files, requests or labels."""
import argparse
import json
from pathlib import Path

from field import BLOCKS,SITES,PARENT,rows,D,L,file_hash,require
from route import reg,EXPERIMENTS,KEYS,BUILD


def read(folder,name):
    return json.loads((folder/name).read_bytes())


def verify(args):
    r=args.report
    build=reg(args)
    require(build['parent']==build['restored']==PARENT and PARENT!=build['edited'],'identity')
    ledger=build['patches']
    for key,entry in ledger.items():
        i,k=entry['block'],entry['site']
        require(i in BLOCKS and k in SITES and entry['indices']==rows(i).tolist() and
                entry['axis']==int(k=='out') and entry['words']==D*len(rows(i)) and
                0<entry['changed']<=entry['words'] and entry['before']!=entry['after'],'block schema')
    require(sum(v['words'] for v in ledger.values())*4==build['patch_bytes'] and
            sum(v['changed'] for v in ledger.values())==build['total_changed'],'write count')
    traj=read(r,'TRAJECTORY.json')
    scores=read(r,'SCORES.json')
    ret=read(r,'RETENTION.json')
    for filename,record,key in [('probe.py',traj,'probe'),('route.py',traj,'script'),
                                ('score.py',scores,'script'),('retain.py',ret,'script')]:
        require(record[key]==file_hash(Path(__file__).with_name(filename)),'program')
    require(traj['model']==build['edited'] and traj['build']==BUILD and
            scores['trajectory']==file_hash(r/'TRAJECTORY.json') and
            traj['inputs']==scores['features'],'identity')
    consumer=read(r,'CONSUMER.json')
    tests=read(r,'TESTS.json')
    require(consumer['program']==file_hash(Path(__file__).with_name('consume.py')) and
            consumer['scores']==traj['score_sha256']['full'] and consumer['inputs']==traj['inputs']
            and consumer['layers']==L and consumer['positions']==traj['positions'],'pure physical replay')
    require(tests['script']==file_hash(Path(__file__).with_name('test_install.py')) and
            tests['rejected']==48 and set(tests['details'])==KEYS,'negative coverage')
    for key,result in tests['details'].items():
        require(result==dict(changed=ledger[key]['changed'],wrong_parent='parent digest',
                    short='patch size',corrupt='patch digest',wrong_axis='after digest'),'negative case')
    source=read(args.repo/'research/hcsn_intent77_20261228','scored.json')
    require(source['features']==traj['inputs'] and source['unique_features']==traj['groups']
            and traj['positions']==3080,'frozen task')
    traces=traj['details']
    require(set(traces)==set(EXPERIMENTS) and
            set(scores['scores'])==set(traj['score_sha256'])==set(EXPERIMENTS)|{'first','compact'},
            'experiment coverage')
    require(scores['scores']['first']==source['summary']['0.1B'] and
            scores['scores']['compact']==source['summary']['compact'],'controls')
    for name,(start,skip) in EXPERIMENTS.items():
        rec=traces[name]
        expected_keys={k for k in KEYS-skip if int(k.split('.')[1])>=start}
        require(rec['skipped']==sorted(skip) and set(rec['applied_suffix'])==expected_keys and
                rec['cut']==(name=='cut_code') and rec['reused_blocks']==start and
                len(rec['trace'])==L-start and rec['trace'][-1]==rec['final'],'ablation')
    peak=0.
    for snap,i in zip(traces['full']['snapshots'],BLOCKS,strict=True):
        require(snap['block']==i and snap['input']==traces['full']['trace'][i-1]
                and snap['output']==traces['full']['trace'][i],'layer identity')
        peak=max(peak,max(snap['max_error'].values()))
    require(peak<1e-4 and traj['non_readout_tensors']==192,'independent equations')
    main=scores['scores']['full']
    for k,item in scores['scores'].items():
        require(item['n']==3080 and item['count']==[40]*77 and
                sum(item['hits'])==item['correct'] and item['correct']/3080==item['top1']
                and abs(item['macro']-item['top1'])<1e-12,'score counts')
        if k!='full':
            d=scores['full_vs'][k]
            require(main['correct']-item['correct']==d['gained']-d['lost'] and
                    d['gained']+d['lost']<=d['changed']<=d['different_vectors']<=3080,'paired counts')
    a,b,c=[ret['details'][k] for k in ('parent','edited','restored')]
    require(a['checkpoint']==PARENT and b['checkpoint']==build['edited'] and
            all(a[k]==c[k] for k in ('checkpoint','lexical','main','extra')),'rollback')
    require(a['lexical']==b['lexical'] and ret['phrases_identical'] and
            (ret['main']['n'],ret['extra']['n'],ret['action_count'])==(590,197,1024),'old scope')
    largest=max(*ret['max_error'].values(),*ret['extra_max_error'].values())
    stable=(ret['changes']==ret['main']['threshold_flips']==ret['extra']['threshold_flips']==0)
    require(ret['passed']==(stable and largest<=1e-4),'retention decision')
    return dict(model=build['edited'],bytes=build['patch_bytes'],changed=build['total_changed'],
             reverse_subtract_misses=sum(v['subtraction_mismatch'] for v in ledger.values()),
             reverse_subtract_peak=max(v['subtraction_peak'] for v in ledger.values()),
             worst_affine_or_transfer_error=peak,retention_peak=largest,retention_passed=ret['passed'],
             choices_unchanged=stable,primary_correct=main['correct'],
             full_vs_compact=scores['full_vs']['compact'],scores={k:v['correct']
                           for k,v in scores['scores'].items()})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('repo','report'):
        p.add_argument(k,type=Path)
    print(json.dumps(verify(p.parse_args()),indent=2,allow_nan=False))
