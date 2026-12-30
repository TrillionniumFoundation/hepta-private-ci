"""Offline regression only. No GUI, action dispatch, external service or downloads."""
from collections import Counter
from hashlib import sha1,sha256
import argparse
import json
from pathlib import Path
import controlled_checked as fixed
import controlled_slots as broken
import controlled_reader as strict
import second_reader as original
import second_reader_test as dev

PINS={'seq.in':'2ab04b8803900b6d9f8a92fd3ebb8a5803d2a78d',
      'label':'b86c4e060ff09fc8a44441a7895194bef577b415'}
CODE={'second_reader.py':'38076653e60a215a09ce5b4868be8f5434d724deb61452e7ea449214ac5f6edc',
      'controlled_reader.py':'a42c7bc1bd8db3e8698977000476d8a1fca9ef34aedfe524ae9fd290f2f05eb4',
      'controlled_slots.py':'0a5b8c01b76d8e999194176690d46e8ef5f2cabb415e02743c163bbecb6a4567',
      'controlled_checked.py':'4064e6ced6e65f705072a9358c97b63864a4e5f6fa5fd1589bcdc3016f3da044'}
COUNTEREXAMPLES=[
    ('Add no songs to my playlist',0), ('Play no more music',3),
    ('Play anything but jazz music',3), ('Find a movie instead of a painting',5),
    ('Reserve a table or book a restaurant',1), ('Play music then shuffle my playlist',3),
    ('Find a movie then show me a painting',5), ('Add this song only if approved to my playlist',0),
    ('Find a movie or a book',5), ('Find a movie show me a painting',5),
    ('Play jazz shuffle my playlist',3), ('Find a movie search for another painting',5),
]
AMBIGUOUS=['Book a pool table','Book a billiard table','Find a good case for my textbook',
           'Find the app that identifies a song','Play chess to music']
CLAUSES=['Append this track to my running playlist','Book a table for three at an Italian restaurant tomorrow',
         'Will it be dry in Leeds tonight','Put on classical music from Spotify',
         'Rate this audiobook four and a half stars','Locate a photograph by Monet',
         'When is Dune showing in Toronto tonight']
VERSIONS=dict(v1=original,closed=strict,broken=broken,corrected=fixed)


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def data(root,k):
    raw=(root/k).read_bytes()
    require(sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==PINS[k],'fixture identity')
    return raw.decode().splitlines()


def vote(mod,t):
    a=[k for k in range(7) if mod.support(t,k)]
    require(len(a)<=1,'multiple classes')
    return a[0] if a else None


def tests():
    paths=[Path(v.__file__) for v in (*VERSIONS.values(),dev)]+[Path(__file__)]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths}
    require(all(hashes[k]==v for k,v in CODE.items()),'unexpected version')
    a,b=[Path(v.__file__).read_text().splitlines() for v in (broken,fixed)]
    diffs=[(x,y) for x,y in zip(a,b) if x!=y]
    require(len(a)==len(b) and len(diffs)==2 and
            all(y.strip()=='r'+x.strip() for x,y in diffs),'unexpected semantic change')
    for attr,words in [('STOP',('no','never','wait','if','and','or','then')),
                       ('EXTRA',('play','reserve','show me','find','post'))]:
        old,new=getattr(broken,attr),getattr(fixed,attr)
        require(old.pattern.endswith(chr(8)) and new.pattern.endswith(r'\b'),'word boundary')
        for word in words:
            require(not old.search(word) and new.fullmatch(word) and new.search('x '+word+' y')
                    and not new.search('x'+word+'y'),'boundary check')
    for text,k in COUNTEREXAMPLES:
        require(vote(broken,text)==k and vote(fixed,text) is None,'regression')
    return hashes


def summarize(rows):
    def metrics(name):
        a=[(v[name],g) for v,g in rows]
        hits=sum(p==g for p,g in a)
        yes=sum(p is not None for p,_ in a)
        kept=sum(v[name]==g==v['v1'] for v,g in rows)
        return dict(accepted=yes,correct=hits,incorrect=yes-hits,abstentions=len(rows)-yes,
                    coverage=yes/len(rows),correct_retention=hits/len(rows),
                    accuracy_given_accept=hits/yes if yes else None,
                    retained_original_correct=kept,gained_correct=hits-kept)
    return dict(n=len(rows),**{key:metrics(key) for key in VERSIONS})


def ask(text):
    x={k:vote(m,text) for k,m in VERSIONS.items()}
    require(x['corrected'] in (None,x['broken']),'correction widened acceptance')
    return x


def main(root):
    hashes=tests()
    texts=data(root,'seq.in')
    labels=data(root,'label')
    require(len(texts)==len(labels)==700 and all(m.NAMES==original.NAMES for m in VERSIONS.values()),
            'coverage')
    rows=[(ask(s),original.NAMES.index(y)) for s,y in zip(texts,labels)]
    split=[sha256(('draft-v3:'+s.casefold()).encode()).digest()[0]<128 for s in texts]
    summary={name:summarize([r for r,d in zip(rows,split) if d==flag])
             for name,flag in [('development',True),('remaining',False)]}
    summary['all']=summarize(rows)
    summary['classwise']={name:summarize([r for r in rows if r[1]==k])
                          for k,name in enumerate(original.NAMES)}
    failed={k:[] for k in VERSIONS}
    tested=0
    for first in CLAUSES:
        for second in CLAUSES:
            for sep in (' and ',' or ',' then ',' '):
                text=first+sep+second
                tested+=1
                for k,y in ask(text).items():
                    if y is not None:
                        failed[k].append([text,y])
    ambiguous=[dict(text=t,votes=ask(t)) for t in AMBIGUOUS]
    development={name:{k:sum(vote(mod,t)==g for t,g in pairs) for k,mod in VERSIONS.items()}
                 for name,pairs in dev.CASES.items()}
    return dict(source_sha256=hashes,fixture_git_blob=PINS,external_data_output='aggregates only',
                version_delta='two raw-string prefixes',fixture=summary,
                prior_development_correct=development,
                synthetic_repaired=[dict(text=s,broken=k,corrected=None) for s,k in COUNTEREXAMPLES],
                deliberate_ambiguity=ambiguous,compound_count=tested,compound_errors=failed)


if __name__=='__main__':
    cmd=argparse.ArgumentParser()
    cmd.add_argument('snips',type=Path)
    print(json.dumps(main(cmd.parse_args().snips),indent=2,sort_keys=True))
