"""Extract only factual scheduling measurements from the sealed four-way run. No command execution."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import zlib

HERE=Path(__file__).resolve().parent
PACK='cdfc0b61be733a7c436857fc0b4a88de4aca3c47560110679a387f5362d49069'
RAW='1b7b758e42be61a7d839c1380ec050dc4fc2033a3fdbd4f577a9db6c9f8a7790'
PREFIX='cell::version_retention::tests::shard_plan::capacity::process41::'
ORDER=['ABDC','BCAD','CDBA','DACB']
ROLES=['case-floor','case-source_only','case-groups','case-joint']
TAGS='ABCD'
H=lambda b:sha256(b).hexdigest()


def need(cond,msg):
    if not cond:
        raise ValueError(msg)


def decode(path):
    data=Path(path).read_bytes()
    need(H(data)==PACK,'frozen replay only')
    raw=zlib.decompress(base64.b64decode(data,validate=True))
    need(H(raw)==RAW,'decoded pin')
    return json.loads(raw)


def project(x):
    plan=x['plan']
    need(x['mount']=='ext4' and x['check']=='read-only logical equality','run type')
    need(plan['deadline_s']==10 and x['order']==plan['order']==ORDER,'protocol')
    need(x['layouts']==plan['layouts'] and [r[0] for r in x['layouts']]==list(TAGS) and
         [r[2] for r in x['layouts']]==ROLES,'cases')
    binaries={a:r[4] for a,r in zip(TAGS,x['layouts'])}
    need(len(set(binaries.values()))==4,'distinct binaries')
    need(len(x['calls'])==32 and len(x['bounds'])==16,'complete scheduled set required')
    need(set(x['schemas'])=={str(i) for i in range(16)} and
         all(v==x['schemas']['0'] for v in x['schemas'].values()),'final logical comparisons')
    schema=x['schemas']['0']
    need(schema['plan']==[1440802,'19762e61dc440ee151362120fc770d40a52e9e9118b8c2661b42e53ee2fbe832']
         and schema['manifest'][:2]==[770,237076] and schema['payload'][:2]==[896,5292847],'reference')
    participants=set()
    seeds=set()
    pairs=[]
    entries=[]
    previous=-1
    for i,writer in enumerate(''.join(ORDER)):
        start,stop=x['bounds'][i]
        need(previous<=start['ns']<stop['ns'],'serial collection')
        previous=stop['ns']
        for offset,phase,reader in [(0,'cold',writer),(16,'readback',TAGS[i//4])]:
            c=x['calls'][offset+i]
            log=c['log']
            case=PREFIX+phase
            flags=[case,'--exact','--ignored','--test-threads=1','--nocapture']
            need((c['index'],c['writer'],c['reader'],c['file'])==(i,writer,reader,f'{i}-{writer}-{reader}-{phase}.log')
                 and c['call']==flags and c['program']==binaries[reader],'scheduled call')
            need(c['pid'] not in participants and H(log.encode())==c['sha256'],'identity')
            participants.add(c['pid'])
            filtered={'A':991,'B':993,'C':992,'D':994}[reader]
            need(c['rc']==0 and log.count('test '+case+' ... ')==1 and log.count('test result:')==1
                 and f'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out;' in log,
                 'non-success cannot be discarded')
            seen=[(k,json.loads(v)) for k,v in re.findall(r'R41_([A-Z]+) (\{[^\n]+\})',log)]
            need([k for k,v in seen]==(['INPUT','COLD'] if phase=='cold' else ['READBACK'])
                 and dict(seen)==c['events'] and all(v['pid']==c['pid'] for k,v in seen),'clock source')
            if phase=='cold':
                fields=c['events']['INPUT']
                seeds.add(H(b''.join(bytes(fields[k]) for k in ('version','request','anchor'))))
                cold=c['events']['COLD']
                span=stop['ns']-start['ns']
                elapsed=cold['elapsed_ns']
                need(type(elapsed) is int and 0<elapsed<10**10 and elapsed<=span
                     and cold['ok'] is True and cold['output'] is True and cold['expired'] is False
                     and cold['error'] is None,'successful creation')
            else:
                result=c['events']['READBACK']
                need((result['logical'],result['bytes'],result['funding'],bytes(result['pin']).hex())==
                     (5529923,1440802,768,'ce5c0fd53ff122fa7fad6a684012ee3c024e85b4d00bf5393e2a9bc44d3fdde0'),
                     'completed readback')
                pairs.append(writer+reader)
        entries.append(dict(index=i,writer=writer,reader=TAGS[i//4],elapsed_ns=elapsed,
                            runner_span_ns=span))
    need(len(seeds)==1 and len(set(pairs))==16,'one fixture and all reader pairs')
    return dict(pack_sha256=PACK,raw_sha256=RAW,order=ORDER,fixture_identity=seeds.pop(),mount=x['mount'],
                roles=dict(zip(TAGS,ROLES)),calls=entries,readback_pairs=pairs,valid_new_processes=len(participants),
                tree_by_case={r[0]:r[3] for r in x['layouts']},binary_by_case=binaries,
                initial_cold_calls=16,successful_readbacks=16,nominal_deadline_ns=10**10)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('archive',type=Path,nargs='?',default=HERE.parent/'four141/factorial.zb64')
    print(json.dumps(project(decode(cli.parse_args().archive)),sort_keys=True,indent=2))
