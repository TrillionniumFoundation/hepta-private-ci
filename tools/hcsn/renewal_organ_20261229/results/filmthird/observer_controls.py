"""384 synthetic events only. Two independent formula implementations.
No real prediction, official label, audio feature or question file is read.
"""
from pathlib import Path
import json,sys,os,tempfile,random,copy
from collections import defaultdict,Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import observer_third as trial
from score384 import grade,finish
from pilot_condition import follow
from verify_seven import walk
from owner_overlaps import sha,need
def compare():
    seed=470931
    rng=random.Random(seed)
    vocab=[str(i)for i in range(11)]
    db=defaultdict(set)
    for x in vocab:
        for p in ('A','a'):
            db[x,p].update(rng.sample(vocab,4))
    inverse={(p,x):rows for (x,p),rows in db.items()}
    rows=[]
    for j in range(384):
        h=j%3+1
        root=rng.choice(vocab);p='AaA'[:h]
        answers=frozenset(follow(inverse,root,p))
        need(answers and answers==set(walk(db,root,p)))
        g=['all',f'{h}-hop','old' if j%2 else 'additional']
        if j%11:g.append('not_prior')
        rows.append((g,root,p,answers,(False,False)))
    names=('parent','open1','open2','open3','open4','guard1','guard2','guard3','guard4','raw4',
           'rawopen','free','typeonly','jointonly','fullpath')
    program='0'*64
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        path=Path(tmp)
        manifest=dict(test=trial.PROJECTION,program=program,files={})
        expected={}
        for name in names:
            seen=defaultdict(lambda:defaultdict(Counter))
            sample=defaultdict(list)
            for gs,root,ref,gold,_ in rows:
                top=rng.sample(range(len(vocab)),rng.randrange(0,11))
                if top and rng.random()<0.5:
                    wanted=vocab.index(root)
                    top=[wanted]+[i for i in top if i!=wanted][:9]
                i=top[0]if top else -1
                index=vocab[i]if i>=0 else None
                p=rng.choice((ref,ref,ref,'','a','A'))
                ans=list(follow(inverse,index,p))if index else []
                if rng.random()<.28:rng.shuffle(ans)
                if ans and rng.random()<.19:ans.pop()
                sample['top10'].append(top);sample['subjects'].append(i)
                sample['answers'].append(ans);sample['relations'].append(p)
                for k in gs:
                    group='independent' if k=='not_prior'else k
                    grade(seen[group],index,p,ans,group,(root,ref,gold),vocab,follow(inverse,root,ref),
                          inverse,[vocab[j]for j in top])
            expected[name]={g:{k:(dict(v)if k=='direct'else finish(v))for k,v in d.items()}for g,d in seen.items()}
            fs={}
            for k,v in sample.items():
                b=b''.join((json.dumps(x)+'\n').encode('utf8')for x in v)
                fn=f'{name}_{k}.jsonl';(path/fn).write_bytes(b)
                fs[k]=dict(name=fn,sha256=sha(b))
            manifest['files'][name]=fs
        def read(m):
            b=json.dumps(m).encode('utf8');(path/'seal.json').write_bytes(b)
            return trial.submissions(path,sha(b),program)
        arms=read(manifest)
        totals,pairs=trial.score_arms(rows,arms,db,vocab)
        checks=trial.cross_check(dict(arms=expected),totals)
        need(checks==len(names)*5)
        failures=0
        for i in range(5):
            wrong=copy.deepcopy(manifest)
            if i==0:wrong['test']='1'*64
            if i==1:wrong['program']='1'*64
            if i==2:wrong['files']['#']=wrong['files'].pop('parent')
            if i==3:wrong['files']['parent'].pop('subjects')
            if i==4:wrong['files']['parent']['answers']['sha256']='4'*64
            try:read(wrong)
            except ValueError:failures+=1
        need(failures==5)
    return dict(seed=seed,arms=len(names),n=len(rows),paired=len(pairs),
                crosschecked_groups=checks,invalid_manifests_rejected=failures,
                program=sha(Path(__file__).read_bytes()),observer=sha(Path(trial.__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(compare(),sort_keys=True))
