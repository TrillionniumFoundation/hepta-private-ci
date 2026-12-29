"""Does a close numerical mirror determine the same journal? Independent offline reconstruction."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import struct
import zlib

from archive import read, physical, features
from oracle import channels, project, raw_digest, transition, forecast, configuration, header, require


def heads_after(parent, successes):
    before=8*1025*4
    bias=before+4*1024*4
    old=struct.unpack_from('<1024f',parent,before)
    weight=struct.pack('<1024f',*(x/2 for x in old))
    offset=struct.pack('<f',(4+successes)/12)
    return parent[:before]+weight+parent[before+4096:bias]+offset+parent[bias+4:],weight+offset


def identify(rows):
    return raw_digest(*(struct.pack('<%dq'%len(r),*r) for r in rows)).hex()


def reconstruct(table, q, origin, active, take, expected=None):
    step=None
    chain=[]
    entries=[]
    signals=[]
    for index,(features,h) in enumerate(zip(q,table,strict=True)):
        g=1+int(index>=8)
        head=active if g==2 and take else origin
        if index%8==0:
            lag=forecast(signals[-1]) if index else [0]*8
            step=None
            chain.append(header(configuration(head[0],g)))
        scores=project(head[1],h)
        if expected:
            verify=expected[index]
            require(verify['logits']==scores and verify['generation']==g, 'recorded output')
            require(verify['previous']==(forecast(signals[-1]) if index else [0]*8),'forecast lag')
        signals.append(scores)
        step=transition(head[0],1+index%8,features,scores,step,g,lag if step is None else None)
        entries.append(step)
        chain[-1]+=step['frame']
    return entries,signals,[raw_digest(j).hex() for j in chain]


def scoped_pair(task, pair):
    # Offline only. A trusted caller supplies the expected stream, never the recovered log.
    stream=json.dumps([task['repo'],task['workflow']],separators=(',',':')).encode()
    scope=raw_digest(b'owner-workflow-v1',stream)
    first=raw_digest(b'owner-transition-v1',scope,bytes([1]),bytes.fromhex(pair[0]))
    return first,raw_digest(b'owner-transition-v1',scope,bytes([2]),first,bytes.fromhex(pair[1]))


def assess(repo, models):
    root=repo/'research'
    def source(folder,file,pin):
        return read(root/f'hcsn_owner_{folder}_20261228'/file,pin)
    panel=json.loads(source('tick','panel.json','949923c50c96d23fbca57347405a540e350f7c66589a70d3e0b6508e3604e67b'))
    tasks=[v for v in panel if not v.get('missing')]
    target=json.loads(source('tick','native.json','8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'))['results'][0]
    owners=[json.loads(line) for line in source('tick','successors.jsonl',
        '3140e5bb08bd55c760af1e3e68d69a111d90aec100941929bbaf7f168a14e230').splitlines()]
    traces=[json.loads(line) for line in source('hia','TRAJECTORY.jsonl',
        'f00fb4c561149f841af7bb8ab740e085be35860b27184e0ea50ebd2af8a53528').splitlines()]
    mirrors=json.loads(source('hia','MIRROR.json',
        '93e0d80696d73363773e9e2862f0b76899d0db53792aaa1f0d1734c378e5d2e5'))['references']['reduced']['by_input']
    heads=physical(models)
    origin=(raw_digest(heads),channels(heads,1024))
    require(len(traces)==16*len(owners)==16*len(tasks),'panel size')
    counters=Counter()
    sample_max=0
    ids=[]
    for index,(owner,task) in enumerate(zip(owners,tasks,strict=True)):
        seq=traces[16*index:16*(index+1)]
        q=list(features(task['y']))
        require(identify(q)==owner['inputs'] and q==[r['q'] for r in seq],'visible features')
        require(all(r['repo']==owner['repo']==task['repo'] and r['input_number']==n+1
                    for n,r in enumerate(seq)), 'stream order')
        successes=sum(task['y'][:4])
        child,patch=heads_after(heads,successes)
        native=target['rows'][successes]
        require(raw_digest(patch).hex()==native['patch'] and owner['candidate']==native['weight_sha256'],'HIA patch')
        active=(raw_digest(child),channels(child,1024))
        take=owner['take']
        require(owner['active']==(owner['candidate'] if take else target['base']),'chosen child')
        for row in seq:
            require(row['active']==(target['base'] if row['generation']==1 else owner['active']), 'owner identity')
        h=[r['h'] for r in seq]
        delta=mirrors[owner['inputs']]
        raw=zlib.decompress(base64.b64decode(delta['delta_i32le'],validate=True))
        restored=[[a+b for a,b in zip(x,y,strict=True)] for x,y in zip(h,struct.iter_unpack('<1024i',raw),strict=True)]
        require(identify(restored)==delta['sha256']==owner['hidden'],'confirmed hidden bytes')
        one,scores,journal=reconstruct(restored,q,origin,active,take)
        require(identify(scores)==owner['logits'],'confirmed 28-way output')
        two,other,alternate=reconstruct(h,q,origin,active,take,seq)
        ids.append(tuple(journal))
        for i,(left,right) in enumerate(zip(one,two,strict=True)):
            gap=max(abs(a-b) for a,b in zip(scores[i],other[i]))
            sample_max=max(sample_max,gap)
            counters['positions']+=1
            for name in ['activation','after','frame','token','error']:
                counters[name+'_equal']+=int(left[name]==right[name])
        counters['segment_equal']+=sum(a==b for a,b in zip(journal,alternate))
        counters['segments']+=2
    context=[scoped_pair(task,pair) for task,pair in zip(tasks,ids,strict=True)]
    for i in range(len(ids)):
        for j in range(len(ids)):
            if i!=j:
                counters['wrong_stream_attempts']+=1
                counters['bare_pair_same']+=int(ids[i]==ids[j])
                counters['scoped_pair_same']+=int(context[i]==context[j])
    return dict(**counters,largest_readout_gap_q24=sample_max,physical_journals_read=False,
                model='0.1B',streams=len(ids),distinct_journal_pairs=len(set(ids)),
                repeated_pair_multiplicities=sorted(Counter(ids).values()),generated_journal_digests=ids)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('models',type=Path)
    args=parser.parse_args()
    print(json.dumps(assess(args.repo,args.models),indent=2))
