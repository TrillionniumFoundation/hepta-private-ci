"""Offline cross-check using the public operation sequence, with no dataset or HIA."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from carrier import POINTS,PLAN,FULL,SOURCES,INPUTS,CERT,LEX,require,dig,sha,basis,scripts
from tools.hcsn.retain_20261228.protocol import operations,Dictionary
from tools.hcsn.retain_20261228.field import ENC,Q


def read(folder,name):
    return json.loads((folder/name).read_bytes())


def audit(args):
    mem=read(args.report,'MEMORY.json')
    phases=read(args.report,'PHASE.json')
    joint=next(r for r in map(json.loads,(args.joint/'results.jsonl').read_text().splitlines())
               if r['size']=='0.1B')
    joint_stages={r['at']:r for r in joint['checks']}
    previous=read(args.interior,'TRAJECTORY.json')
    require(sha(args.report/'PLAN.md')==mem['protocol']==PLAN and
            sources(args.joint)==mem['joint']==SOURCES,'source bindings')
    require(phases['memory']==sha(args.report/'MEMORY.json') and
            mem['program']==scripts('simulate','carrier','weights') and
            phases['scripts']==scripts('phase'),'scripts')
    require(mem['base']==previous['model'] and mem['inputs']==previous['inputs']==INPUTS and
            phases['parent']['scores']==previous['score_sha256']['full'] and
            phases['parent']['layers']==previous['details']['full']['trace'],'original 24 layers')
    require(mem['bound']==CERT and mem['measured_packet_error']<=CERT+1e-10 and
            mem['maximum_q24_residual']<=mem['residual_limit']<127,'input bars')
    require(mem['calls']==joint['operations']==968 and
            mem['hia']['core_sha256']==joint['hia_delta']['core_sha256'],'HIA')
    require(tuple(r['revision'] for r in mem['checks'])==POINTS,'revisions')
    table={r['revision']:r for r in mem['checks']}
    ref=Dictionary()
    keys=np.rint(.4*Q/32*basis(1024)[:,885:965].T).astype('<i8')
    stream=sha256()
    def point(rev):
        item=table[rev]
        query=item['observation']
        slots=np.asarray(ref.full(),dtype='<i8').reshape(3,80)
        require(len(slots)==3 and query['slots']==dig(slots.T)
                and joint_stages[rev]['symbols']==dig(slots.T.astype('u1')),'abstract symbols')
        fields=np.stack([ENC[a].T@keys for a in slots])
        require(dig(fields)==item['integers'] and item['bytes']==12*1024*8+2*48*1024*4,
                'reconstructed integer state')
        statuses=dict(Counter(ref.lookup(k)[0] for k in range(80)))
        require(query['statuses']==statuses and query['margin']>0 and query['lexical_margin']>0
                and query['lexicon']==LEX,'merge and lexicon')
        require(query['packets']==(3080 if rev in FULL else 733),'sample size')
    point(0)
    for rev,(_,who,key,op,value) in enumerate(operations(),1):
        fields=ref.put(who,key,op,value)
        values=np.asarray(ref.full()).reshape(3,80)[:,key]
        stream.update(np.asarray([rev,who,key,*fields,*values],dtype='<i8').tobytes())
        if rev in table:
            point(rev)
    require(mem['transitions']==joint['transitions']==stream.hexdigest() and
            mem['source_versions']==joint['source_revisions']==ref.revisions,'all transitions')
    require(len({r['time'] for r in table.values()})==1,'time stability')
    for a,b in [(0,720),(240,960),(960,964),(964,966)]:
        require(all(table[a][k]==table[b][k] for k in ['model','weight','integers','rows','sha256']),
                'checkpoint restoration')
    require(set(phases['checks'])==set(map(str,FULL)),'phase coverage')
    for rev in FULL:
        rec=phases['checks'][str(rev)]
        require(rec['model']==table[rev]['model'] and rec['decoded']==INPUTS and
                rec['events']['input']==phases['control']['input'] and
                rec['carrier']==table[rev]['observation']['carrier'] and
                len(rec['intent']['layers'])==24 and rec['intent']['distinct']==1740,'phase input')
        e=rec['delta']
        require(e['passed']==(e['choices']==0 and e['max_error']<=1.e-4) and
                (e['choices']==0)==(rec['intent']['selections']==phases['parent']['selections']),
                'semantic decision')
        v=rec['control_delta']
        require(v['passed']==(not v['changed'] and max(v['heads'].values())<=1.e-4) and
                (v['changed']==0)==(rec['events']['actions']==phases['control']['actions']),
                'control decision')
    p=phases['checks']['240']
    require(p['other_carrier']==table[240]['alternate']['carrier']!=p['carrier'] and
            p['other_intent']['scores']==p['intent']['scores'] and
            p['other_intent']['layers']==p['intent']['layers'],'other context')
    live=read(args.report,'LIVE.json')
    require(live['memory']==phases['memory'] and live['source']==scripts('session','carrier',
        'weights','simulate','phase') and live['updates']==968 and live['samples']==32 and
        live['final']==table[968]['model'] and live['resident_weight_bytes']==403296368,'resident')
    visits=(0,1,19,239,240,241,479,480,481,719,720,721,960,964,966,968)
    require(tuple(q['revision'] for q in live['steps'])==visits and
            all(q['drive']==table[q['revision']]['weight'] for q in live['steps']
                if q['revision'] in table) and live['transcript']==live['steps'][-1]['rolling'],
            'state chronology')
    require(live['stale_rejections']==['stale request']*2 and len(mem['negative']['writes'])==7 and
            len(mem['negative']['carriers'])==3 and mem['negative']['snapshot']=='snapshot','negative tests')
    require(live['semantic']['passed']==(live['semantic']['choices']==0 and
            live['semantic']['max_error']<=1.e-4) and live['control']['passed']==(
            live['control']['changed']==0 and max(live['control']['heads'].values())<=1.e-4),
            'resident decision')
    entries=[r['observation'] for r in table.values()]+[table[240]['alternate']]
    ops=sum(e['packets'] for e in entries)
    return dict(calls=mem['calls'],versions=mem['source_versions'],packets=ops,
         lexical_queries=ops,source_queries=3*ops,distinct_checkpoints=len(table),
         dynamic_bytes=12*1024*8,drive_bytes=48*1024*4,time_bytes=48*1024*4,
         snapshot_bytes=table[0]['bytes'],all_snapshots=sum(t['bytes'] for t in table.values()),
         min_lexical_margin=min(t['lexical_margin'] for t in entries),
         min_source_margin=min(t['margin'] for t in entries),
         max_first_projection=max(o['physical']['direct_projection'] for o in table.values()),
         intent={k:v['delta'] for k,v in phases['checks'].items()},
         control={k:v['control_delta'] for k,v in phases['checks'].items()},
         raw_semantic=p['raw_delta'],raw_memory=table[240]['observation']['undivided'],
         mixed_recheck=p['other_intent']['scores']==p['intent']['scores'],
         resident_bytes=live['resident_weight_bytes'],resident_rss_kib=live['max_rss_kib'],
         resident_control=live['control'],resident_semantic=live['semantic'],
         mean_two_inputs_ms=sum(live['request_ns'])/(len(live['request_ns'])*1e6),
         all_passed=live['semantic']['passed'] and live['control']['passed'] and all(v['delta']['passed'] and v['control_delta']['passed']
                        for v in phases['checks'].values()))


def sources(folder):
    return {k:sha(folder/(k+'.py')) for k in SOURCES}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('report','joint','interior'):
        p.add_argument(k,type=Path)
    print(json.dumps(audit(p.parse_args()),allow_nan=False,indent=2,sort_keys=True))
