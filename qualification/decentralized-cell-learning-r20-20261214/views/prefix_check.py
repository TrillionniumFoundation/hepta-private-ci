"""Replay observable inputs only. Verify the encoder consumes no future event or reply content."""
from prefix import Corpus,Path,meta,observe,tokenize,counts,Counter,sha,HERE,json,np,sys

def check(tau):
    corpus=Corpus(tau)
    j=0;final=0
    for _,v in sorted(meta['archives'].items()):
        for sim in json.loads((tau/v['path']).read_bytes())['simulations']:
            # Only users have a content key. Raise if the encoder reads beyond the authorized prefix.
            allowed=-1
            consumed=-1
            def stream():
                nonlocal consumed
                for k,m in enumerate(sim['messages']):
                    assert k<=allowed
                    consumed=k
                    yield dict(role='user',content=m['content'])if m['role']=='user'else dict(role='other')
            steps=observe(stream())
            users=[(k,m['content'])for k,m in enumerate(sim['messages'])if m['role']=='user']
            prior=[];bag=Counter()
            for k,text in users[:-1]:
                allowed=k
                c,p,x,z=next(steps)
                assert consumed==allowed and c==tokenize(text) and p==tuple(prior)
                assert x==counts(c)==corpus.now[j] and z==bag==corpus.past[j]
                prior.append(c)
                bag.update(x)
                j+=1
            final+=1
    assert j==15607 and final==2624
    # Adding never-trained words may renumber temporary vocabulary ids but cannot alter any training row.
    mode,f,tr,te=next(corpus.splits())
    assert mode=='reference' and f==0
    before=corpus.lexical(tr)
    from collections import Counter as Multiset
    for k in te:
        corpus.now[k]=Multiset({'!unused':983,'!rare phrase':701})
        corpus.past[k]=Multiset()
    corpus.lexical_setup()
    after=corpus.lexical(tr)
    assert np.array_equal(before[tr],after[tr]) and np.count_nonzero(after[te])==0
    return dict(prefix_checks=j,final_utterances_ignored=final,teacher_text_fields_read_by_encoder=0,
                train_matrix_unchanged_after_test_only_vocabulary_replacement_fold=0,
                pins={p:sha((HERE/p).read_bytes())for p in ('prefix_check.py','prefix.py')})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    record=check(Path(sys.argv[1]))
    raw=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode()
    file=HERE/'prefix_check.json'
    if sys.argv[2:]==['--write']:file.write_bytes(raw)
    assert file.read_bytes()==raw
    print(json.dumps(record,sort_keys=True))
