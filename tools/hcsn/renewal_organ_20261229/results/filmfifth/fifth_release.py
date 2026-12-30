"""Owner-only finite-population calibration for one sealed candidate.
No labels for the complement are parsed. Never return per-case outcomes.
Two release files only, indexed by projected row and by frozen stratum.
"""
import os,sys,json,mmap,re
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import fifth_frame as frame
from fifth_draw import need,encode,once,calibration,FULL,SIZE
from observer_audit import sha,pin,PINS,DICTIONARY
from pilot_relation import path as official_route
SIZES=[768,384,192,192]
KIND=('segments','subjects','relations','answers')
def nodup(pairs):
    d=dict(pairs);need(len(d)==len(pairs));return d
def read_submission(folder,seal,program,test):
    spec=json.loads(pin(folder/'seal.json',seal),object_pairs_hook=nodup)
    need(spec['test']==test and spec['program']==program and re.fullmatch('[0-9a-f]{64}',program))
    need(set(spec['files'])==set(KIND))
    arrays={}
    for k in KIND:
        record=spec['files'][k];need(record['name']==k+'.jsonl')
        raw=pin(folder/record['name'],record['sha256'])
        arr=[json.loads(b.decode('utf8'))for b in raw.splitlines()]
        need(len(arr)==FULL);arrays[k]=arr
    need(all(type(x)is int for x in arrays['segments']))
    need(Counter(arrays['segments'])==Counter(dict(enumerate(SIZES))))
    need(all(type(x)is int and -1<=x<43234 for x in arrays['subjects']))
    need(all(type(p)is str and re.fullmatch('[ADWGYLTRVadwgyltrv]{0,3}',p)for p in arrays['relations']))
    need(all(type(a)is list and len(set(a))==len(a)and all(type(v)is str and v for v in a)for a in arrays['answers']))
    return arrays
def licensed_rows(root,pins,key,ids,parse):
    # File integrity and row offsets are verified for a monolithic source.
    # Extract only the selected row prefix. Never decode or split answers.
    p=root/key
    need(p.is_file()and not p.is_symlink())
    size,identity=pins[key]
    out={}
    with p.open('rb')as file,mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ)as buf:
        need(len(buf)==size and sha(buf)==identity)
        i=0;off=0
        while off<len(buf):
            stop=buf.find(b'\n',off)
            if stop<0:stop=len(buf)
            if i in ids:out[i]=parse(buf,off,stop)
            i+=1;off=stop+1
    need(out.keys()==ids)
    return out
def prefix_subject(buf,start,stop):
    tab=buf.find(b'\t',start,stop);need(tab>start)
    left=buf.find(b'[',start,tab);right=buf.find(b']',start,tab)
    need(left>=start and right>left+1)
    return buf[left+1:right].decode('utf8')
def aggregate(arrays,truth,picked,names):
    counts={str(i):{'n':0,'e':0}for i in range(len(SIZES))}
    need(len(set(picked))==len(picked)==SIZE and set(picked)==truth.keys())
    for i in picked:
        who,path=truth[i]
        group=counts[str(arrays['segments'][i])]
        correct=names.get(arrays['subjects'][i])==who and arrays['relations'][i]==path
        group['n']+=1;group['e']+=int(not correct)
    need(sum(x['n']for x in counts.values())==SIZE)
    return counts
def compute(root,pinfile,dictionary,owner,proposals,projection,order,release,seal,program,commit):
    # The surrounding sampler verifies all source members and reconstructs
    # the complete roster before entering. The projection here is read only.
    need(re.fullmatch('[0-9a-f]{40}',commit)and len(set(order))==len(order)==FULL)
    meta=json.loads((owner/'projection.json').read_bytes())
    need(sha(encode(order))==meta['order'])
    pin(projection/'test.npz',meta['test'])
    trial=read_submission(proposals,seal,program,meta['test'])
    names={int(k):v for k,v in (x.split('\t')for x in pin(dictionary,DICTIONARY).decode().splitlines())}
    need(len(names)==len(set(names.values()))==43234)
    pins=json.loads(pin(pinfile,PINS))
    binding=dict(seal=seal,commit=commit,program=program,projection=meta['test'],order=meta['order'],
                 protocol=meta['protocol'],code=sha(Path(__file__).read_bytes()))
    ids=calibration(owner,binding)
    need(ids==sorted(set(ids))and len(ids)==SIZE)
    truth={}
    for h in (1,2,3):
        selected={order[i][1]:i for i in ids if order[i][0]==h}
        if not selected:continue
        src=licensed_rows(root,pins,f'{h}-hop/vanilla/qa_test.txt',selected.keys(),prefix_subject)
        refs=licensed_rows(root,pins,f'{h}-hop/qa_test_qtype.txt',selected.keys(),
              lambda b,a,z:official_route(b[a:z].decode('utf8').rstrip('\r'),h))
        for j,i in selected.items():truth[i]=(src[j],refs[j])
    counts=aggregate(trial,truth,ids,names)
    release.mkdir(mode=0o700,exist_ok=True)
    for filename,value in [('calibration.json',ids),('counts.json',counts)]:
        b=encode(value);need(once(release/filename,lambda:b)==b)
    return counts
def synthetic():
    # Artificial counterexample: the first two cells agree in subject but
    # differ in direction; the final two cells refuse or use wrong subject.
    strata=[k for k,z in enumerate(SIZES)for _ in range(z)]
    subjects=[0 if g<2 else -1 if g==2 else 1 for g in strata]
    paths=['A'if g!=1 else'a'for g in strata]
    fields=dict(segments=strata,subjects=subjects,relations=paths)
    ids=list(range(0,FULL,2))
    out=aggregate(fields,{i:('x','A')for i in ids},ids,{0:'x',1:'y'})
    need([x['n']for x in out.values()]==[384,192,96,96])
    need([x['e']for x in out.values()]==[0,192,96,96])
    return dict(synthetic_only=True,refusals_counted=True,direction_sensitive=True,
                program=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    need(sys.argv[1:]==['--synthetic-only'])
    print(json.dumps(synthetic(),sort_keys=True))
