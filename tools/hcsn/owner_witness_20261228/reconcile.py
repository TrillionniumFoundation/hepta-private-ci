"""Verify cross-process evidence consistency and exact source identities offline."""
import argparse
from hashlib import sha1
import json
from pathlib import Path
from build import TREE, adapt, wdigest, verify
from run import HERE, sources
from tie import tie
from trial import weight_bytes, events

DATA=HERE.parents[2]/'research/hcsn_owner_witness_20261228'


def record(path):
    raw=path.read_bytes()
    if not raw.lstrip().startswith(b'{'):
        rows=[x[7:] for x in raw.splitlines() if x.startswith(b'RESULT ')]
        verify(len(rows)==1,'result lines')
        raw=rows[0]
    return json.loads(raw)


def validate_report(w):
    verify(w['tree']==TREE and w['generation']==1 and not w['authority'],'scope')
    verify(w['duplicate_recovery_inference']==0 and len(w['steps'])==5,'length')
    verify(w['model_bytes']==len(weight_bytes())==41712,'weight length')
    baseline='new'
    before=wdigest(b'')
    observation=[]
    count=0
    kills=0
    for seq,entry in enumerate(w['steps'],1):
        preview, actual=entry['preflight'],entry['actual']
        seal=json.dumps(preview,sort_keys=True,separators=(',',':')).encode()
        verify(wdigest(seal)==entry['seal'],'independent intent')
        verify(preview['seq']==entry['seq']==seq and preview['calls']==seq,'prefix length')
        verify(preview['events']==wdigest(events(seq)) and preview['model']==wdigest(weight_bytes()),'input')
        verify(preview['old']==baseline and preview['before']==before,'independent floor')
        verify(entry['bytes']==dict(state=176+4*2*32*2+32,journal=8+4*32+432*seq),'stored size')
        why=set()
        if seq in (1,3,4):
            why.update(['legacy','wrong-generation','wrong-input','wrong-pending-pin','resealed-pending',
                        'missing-pending','alternate-valid','damaged','torn','extra-byte','rolled-back'])
            if seq>1:
                why.update(['stale-floor','different-next'])
            if seq in (1,3):
                why.add('bad-existing-frame')
            verify(entry['refusals_isolated'] and entry['journal_unchanged'],'fault isolation')
            verify(entry['crashes']==[-9]*(2 if seq in (1,3) else 1),'SIGKILL')
            verify(actual['calls']==0,'recovery forward')
        else:
            verify(not entry['crashes'] and actual['calls']==1,'uninterrupted tick')
        verify(set(entry['refusals'])==why and len(why)==len(entry['refusals']),'rejections')
        count+=len(why)
        kills+=len(entry['crashes'])
        for field in ['journal','frame','checkpoint','identity']:
            value=actual[field]
            verify(value==preview[field] and len(bytes.fromhex(value))==32 and int(value,16)!=0,field)
        verify(actual['identity']==w['clean']['identity'],'identity')
        baseline=actual['frame']
        before=actual['journal']
        observation.append(actual['checkpoint'])
    verify(len(set(observation))==5 and w['clean']['calls']==5,'progress')
    for key in ['journal','frame','checkpoint']:
        verify(w['clean'][key]==w['steps'][-1]['actual'][key],key)
    return dict(sigkill=kills,refused=count,preflight_calls=sum(range(1,6)),resumed=3,
                additional_forwards_on_recovery=0,uninterrupted=2,matching_frames=5,
                frame_bytes=720,final_journal_bytes=2296,activation=False)


def audit_sources(repo, agent, current, w):
    pins=json.loads((repo/'research/hcsn_rust_consume_20261228/tree.json').read_bytes())
    verify(len(pins)==165 and wdigest(json.dumps(pins,sort_keys=True).encode())==TREE,'tree')
    original=sources(repo,agent)
    example=adapt(original,(HERE/'guard.rs').read_text())
    verify(w['example']=={k:wdigest(raw.encode()) for k,raw in example.items()},'example sources')
    entries='inference_control journal neuron_feature neuron_feature_tests runtime runtime_binding runtime_output runtime_prepared runtime_tests runtime_types sparse'.split()
    for stem in entries:
        suffix='hepta-infer-core' if stem.startswith('neuron_feature') else 'hepta-neuron'
        file=stem+'.rs'
        path=current/file if (current/file).exists() else current/suffix/'src'/file
        data=path.read_bytes()
        verify(sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==pins[f'{suffix}/src/{file}'],file)
    return dict(pinned_tree=len(pins),source_cross_checks=len(entries),example_files=len(example))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('codex_rs',type=Path)
    p.add_argument('--repo',type=Path,default=HERE.parents[2])
    p.add_argument('--agent',type=Path)
    p.add_argument('--run',type=Path,default=DATA/'RUST.json')
    args=p.parse_args()
    facts=record(args.run)
    verify(tie(args.repo)==record(DATA/'TIE.json'),'tie')
    print(json.dumps(dict(**validate_report(facts),**audit_sources(args.repo,args.agent or
        args.codex_rs/'hepta-agentd/src',args.codex_rs,facts),q24_cases=3),indent=2))
