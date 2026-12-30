"""Two-pass evaluation interface. Only short-span indices and order leave this pass."""
from answer import *
from acquire import load,BLOB
def lock():
    paths=('acquire.py','observe.py','answer.py','WEIGHTS.json','PROTOCOL_ZH.md','predict.py','score.py','../long_read/FIELD.json','../long_read/field.py','../hia_theta.py')
    return digest(encode({p:digest((D/p).read_bytes()) for p in paths}))
def predict(path):
    fixed=lock()
    data,raw=load(path)
    batches=[]
    for episode in data:
        m=Matrix(*visible(episode['conversation']))
        rows=[outputs(m,q['question']) for q in episode['qa']]
        batches.append(dict(rows=rows,events=m.slots,words=len(m.addr),turns=m.n,weight_id=m.signature))
    return dict(profile=fixed,blob=BLOB,input=raw,arms=ARMS,predictions=digest(encode(batches)),batches=batches,
                hia_calls=CALLS,external_actions=0)
def smoke():
    rows=[(1,'Alex','I play chess at the club.'),(1,'Bo','I love playing football.'),
          (2,'Bo','I visited Oslo last week.'),(2,'Alex','I visited Dublin for a day.')]
    m=Matrix(['Alex','Bo'],rows)
    for q in ['What sport does Alex play?','Where did Bo visit?','What did Alex play at the club?','Who saw the bird?']:
        r=outputs(m,q)
        check(len(r)==len(ARMS))
        check(r==outputs(m,q))
        o,i,a,b,yes=r[0]
        print(q,i,' '.join(m.tokens[i][a:b]),yes)
    check(m.tokens[2]==['I','visited','Oslo','last','week'])
    check(outputs(m,'Who saw the bird?')[0][-1]==0)
    print(lock(),m.signature,CALLS)
if __name__=='__main__':
    if sys.argv[1:]==['smoke']:smoke()
    else:
        src,target=map(Path,sys.argv[1:])
        r=predict(src)
        with target.open('xb') as f:f.write(encode(r))
        print(r['profile'],r['predictions'],sum(len(x['rows']) for x in r['batches']))
