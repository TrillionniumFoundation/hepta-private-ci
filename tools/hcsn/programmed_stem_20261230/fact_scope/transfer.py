"""Time-ordered reuse declaration, removal by ID or any normalized prompt. No target-dependent split."""
from pathlib import Path
import sys,json,hashlib,urllib.request
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'fact_path')]
from data import COMMIT,checked,NAME,inputs,put
from evaluate import measure,normalize
from native import sha,pack
EXT='MQuAKE-CF.json'
URL=f'https://raw.githubusercontent.com/princeton-nlp/MQuAKE/{COMMIT}/datasets/{EXT}'
SIZE=44662559
OID='86f8c0d357f55173fc80a1d040e3eb480e2e76a7'
def parse(b):
    assert len(b)==SIZE and hashlib.sha1(b'blob '+str(SIZE).encode()+b'\0'+b).hexdigest()==OID
    rows=json.loads(b)
    assert len(rows)==9218
    return rows
def split(old,new):
    prior=checked((old/NAME).read_bytes())
    b=(new/EXT).read_bytes()
    rows=parse(b)
    prev={str(x['case_id']) for x in prior}
    pq={normalize(q) for row in prior for q in row['questions']}
    used,newq=set(),set()
    keep=[]
    info=dict(raw_sha=sha(b),raw_count=len(rows),old_id=0,old_q=0,both=0,seen_in_new=0)
    for row in rows:
        k=str(row['case_id'])
        prompts={normalize(q) for q in row['questions']}
        a=k in prev
        c=not prompts.isdisjoint(pq)
        info['old_id']+=int(a)
        info['old_q']+=int(c)
        info['both']+=int(a and c)
        if a or c:continue
        if k in used or newq&prompts:
            info['seen_in_new']+=1
            continue
        used.add(k)
        newq.update(prompts)
        keep.append(row)
    assert len(keep)>0 and all(len(row['questions'])==3 for row in keep)
    edits,questions=inputs(keep)
    old_edits=set(inputs(prior)[0])
    info.update(retained=len(keep),questions=len(questions),unique_prompts=len(newq),
        ids=sha(pack(sorted(used))),edits=len(edits),same_edit=sum(e in old_edits for e in edits),
        same_case_edit=sum(any((v['subject'],v['relation_id'],v['target_new']['str']) in old_edits
                                for v in row['requested_rewrite']) for row in keep))
    return keep,info
def prep(old,new):
    new.mkdir(exist_ok=True)
    path=new/EXT
    if not path.exists():
        with urllib.request.urlopen(URL,timeout=160) as f:b=f.read(SIZE+1)
        parse(b)
        put(path,b)
    rows,info=split(old,new)
    edits,questions=inputs(rows)
    for key,x in [('requests',edits),('questions',questions),('split',info)]:put(new/(key+'.json'),pack(x)+b'\n')
    print(json.dumps(info,sort_keys=True))
def assess(old,new,out):
    rows,info=split(old,new)
    assert (new/'split.json').read_bytes()==pack(info)+b'\n'
    assert (out/'receipt.json').read_bytes()==(D/'FIRST_SEAL.json').read_bytes()
    z=measure(rows,out)
    stats=z['arms']
    f=stats['base_agree']
    other=[stats[k] for k in ['base_plain','base_flat']]
    z['gates']=dict(value=f['utility']>0 and all(f['utility']>v['utility'] for v in other),
        coverage=10*f['correct']>=9*stats['base_plain']['correct'],
        errors=2*f['wrong']<=stats['base_plain']['wrong'],
        temporal=f['utility']>stats['base_quiet']['utility'] and f['correct']>=stats['base_quiet']['correct'])
    z['split']=info
    print(json.dumps(z,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    {'prepare':prep,'score':assess}[sys.argv[1]](*map(Path,sys.argv[2:]))
