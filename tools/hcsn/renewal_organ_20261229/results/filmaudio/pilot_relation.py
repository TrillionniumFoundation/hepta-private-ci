"""Independent relation-only scorer for the precommitted 288 audio questions.
Uses the author's private qtype rows. Never uses graph results or answers.
One JSON string per item (empty string means refusal)."""
from pathlib import Path
import sys,json,re,os
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from pilot_project import init,order,load_index,sha,need,verified,COUNT
from pilot_score import RECEIPT
from meta_project import TRAIN,TEST
CODES={'actor':'A','director':'D','writer':'W','genre':'G','year':'Y','language':'L',
       'tag':'T','tags':'T','imdbrating':'R','imdbvotes':'V'}
def path(text,h):
    roles=text.split('_to_')
    need(len(roles)==h+1)
    sequence=[]
    for a,b in zip(roles,roles[1:]):
        if a=='movie' and b in CODES:sequence.append(CODES[b])
        elif b=='movie' and a in CODES:sequence.append(CODES[a].lower())
        else:raise ValueError('unknown qtype role')
    return ''.join(sequence)
def classes(source,pins,split,h):
    raw=verified(source,f'{h}-hop/qa_{split}_qtype.txt',pins)
    n=(TRAIN if split=='train'else TEST)[h-1]
    labels=raw.decode('utf8').splitlines();need(len(labels)==n)
    return [path(x,h)for x in labels]
def training_control(source,pins):
    lookup=[set(classes(source,pins,'train',h))for h in (1,2,3)]
    return dict(unique_by_hop=list(map(len,lookup)),total=len(set.union(*lookup)),
                code=sha(Path(__file__).read_bytes()))
def classify(rows):
    metrics=defaultdict(Counter)
    for h,p,g in rows:
        need(type(p)is str and re.fullmatch('[ADWGYLTRVadwgyltrv]{0,3}',p)is not None)
        for k in [f'{h}-hop','all']:
            c=metrics[k]
            c['n']+=1;c['empty']+=not p
            c['exact_path']+=p==g
            c['nonempty_wrong']+=bool(p)and p!=g
            c['hop_count_correct']+=len(p)==len(g)
            c['first_relation']+=p[:1]==g[:1]
            c['last_relation']+=p[-1:]==g[-1:]
    return {k:dict(v)for k,v in sorted(metrics.items())}
def score(source,pinfile,seedfile,projection,owner,predictions,identity,program):
    need(not predictions.is_symlink()and re.fullmatch('[0-9a-f]{64}',program)is not None)
    raw=predictions.read_bytes();need(sha(raw)==identity)
    pred=[json.loads(b.decode('utf8'))for b in raw.splitlines()]
    need(len(pred)==3*COUNT)
    receipt=(owner/'receipt.json').read_bytes();need(sha(receipt)==RECEIPT)
    test_sha=json.loads(receipt)['files']['test.npz']
    need(sha((projection/'test.npz').read_bytes())==test_sha)
    seed=seedfile.read_bytes()
    pins=init(pinfile,seed)
    gold={}
    import io
    from zipfile import ZipFile
    from pilot_pair import files
    with ZipFile(projection/'test.npz')as z:
        for h in (1,2,3):
            labels=classes(source,pins,'test',h)
            for j,i in enumerate(load_index(h,'test')):gold[h,j]=labels[i]
        indices=order(seed,'test')
        for i,(h,j)in enumerate(indices):
            need(z.read(f'row_{i:06d}.npy')==(files(h,'test')/f'{j}.npy').read_bytes())
    result=classify((h,p,gold[h,j])for (h,j),p in zip(indices,pred,strict=True))
    need(result['all']['n']==288)
    return dict(test=test_sha,predictions=identity,implementation_as_declared=program,
                scores=result,scorer=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:2]==['--train-control']:
        need(len(sys.argv)==5)
        result=training_control(Path(sys.argv[2]),init(Path(sys.argv[3]),Path(sys.argv[4]).read_bytes()))
    elif sys.argv[1:]==['--synthetic-only']:
        z=classify([(1,'','D'),(2,'dA','dA'),(3,'AdA','AdW')])
        need(z['all']['exact_path']==1 and z['all']['hop_count_correct']==2)
        result=dict(controlled=True)
    else:
        need(len(sys.argv)==9)
        result=score(*map(Path,sys.argv[1:7]),*sys.argv[7:])
    print(json.dumps(result,sort_keys=True,indent=2))
