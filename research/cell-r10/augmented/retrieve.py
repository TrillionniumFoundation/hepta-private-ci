from pathlib import Path
import hashlib,json,sys
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'retention'))
import feed
repo=Path(sys.argv[1]);dest=Path(sys.argv[2])
pairs=[(v,k)for v,k in feed.read(repo,'train',True)if k!='oos']
q=[v for i,v,_ in feed.queue(repo)]
assert len(q)==549 and not set(q).intersection(v for v,k in pairs)
vals=[]
for a,b in [('word',(1,2)),('char_wb',(3,5))]:
    voc=TfidfVectorizer(sublinear_tf=True,analyzer=a,ngram_range=b)
    m=voc.fit_transform(v for v,k in pairs)
    vals.append((voc.transform(q)@m.T).toarray())
with (dest/'review.jsonl').open('w')as f:
    for i,row in enumerate(vals[0]+vals[1]):
        hits={}
        for j in np.argsort(-row,kind='stable'):
            v,k=pairs[j]
            if k not in hits:hits[k]=v
            if len(hits)==2:break
        f.write(json.dumps([i+1,q[i],hits],ensure_ascii=False)+'\n')
print(len(pairs),hashlib.sha256((dest/'review.jsonl').read_bytes()).hexdigest())
