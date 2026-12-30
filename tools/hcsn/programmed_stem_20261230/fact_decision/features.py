"""Answer-free features on the path selected by the agreed HIA reader."""
import sys,json,itertools,functools
from pathlib import Path
from collections import defaultdict,Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_world'))
from worlds import Dictionary,manual,words,sha,pack,put
from scope import clauses
from model import CUES
EXTRA={
    '17 27 495 1376':'country,nation,countries,which nation',
    '131 159 19 20 276 740 36':'city,town,metropolis',
    '131 159 17 19 20 276 740 36':'where',
    '19 20 131 159 276 740':'place',
    '282':'writing system,alphabet',
    '22 25':'parent',
    '19':'birthplace,place of birth',
    '20':'death place,place of death',
    '101 106 641':'discipline',
    '118':'league,division',
    '641':'sporting,athletics',
    '127':'owner,owned,owns,ownership',
    '449':'television channel',
    '175 86':'recorded,sang',
    '54 118':'team,club',
    '57':'directed,director',
    '178 176 170 112':'maker,created,created by',
    '1303':'instrument',
    '103':'native language,mother tongue',
    '86':'composer,composed',
    '17 131 159 276 740':'where is,where was,located,situated',
    '6 35 1037 1308':'leader,head of,headed by',
    '27 17 495':'country of',
    '19 27 495 17':'comes from,from which country',
}
LEAVES={k:set(v) for k,v in clauses().items()}
for rel,ts in EXTRA.items():
    for s in ts.split(','):LEAVES[words(s)]=set(map(int,rel.split()))
WIDTH=max(map(len,LEAVES))
def coverage(choices):
    # Maximal bipartite matching, one slot per edge and one unit per noun phrase.
    seen={0}
    for bits in choices:
        seen=seen|{x|b for x in seen for b in bits if not x&b}
    return max(x.bit_count() for x in seen)
def lexical(tokens,start,end,rels):
    n=len(tokens)
    def match(j,seq):
        h=j+len(seq)
        return not(j<end and h>start) and tokens[j:h]==seq
    required=[]
    j=0
    while j<n:
        for k in range(min(WIDTH,n-j),0,-1):
            s=tokens[j:j+k]
            if s in LEAVES and match(j,s):
                required.append(LEAVES[s])
                j+=k
                break
        else:j+=1
    hits=coverage([[1<<i for i,r in enumerate(rels) if r in ids] for ids in required])
    # Non-overlapping lexical spans for distinct edge positions. Repeated relations are not collapsed.
    at=defaultdict(list)
    strong=False
    for i,r in enumerate(rels):
        for phrase,w in CUES.get(r,()):
            for pos in range(n-len(phrase)+1):
                if match(pos,phrase):
                    at[pos].append((pos+len(phrase),1<<i))
                    strong|=w>=3 and i==len(rels)-1
    masks=[set() for _ in range(n+1)]
    masks[0].add(0)
    for j in range(n):
        masks[j+1].update(masks[j])
        for h,b in at[j]:masks[h].update(x|b for x in masks[j] if not x&b)
    support=max(x.bit_count() for x in masks[n])
    return [hits==len(required),hits+1>=len(required),support==len(rels),support+1>=len(rels),
        bool(required and rels[-1] in required[0]),strong]

class Basis:
    def __init__(self,groups,*,prior=None):
        edges=sorted({tuple(t) for g in groups for t in g})
        base=list(manual() if prior is None else prior)
        self.lex=Dictionary([*base,*edges])
        self.parent,_=self.lex.encode(base)
        self.all=set()
        for g in groups:
            d,skip=self.lex.encode(g)
            if not skip and d and all(len(v)==1 for v in d.values()):
                self.all.add(frozenset((*k,v[0]) for k,v in d.items()))
    @functools.lru_cache(None)
    def witness(self,path):
        # Enumerate the <=15 nonempty subsets; unused writes would violate this requirement.
        possible=[]
        for size in range(1,len(path)+1):
            for group in itertools.combinations(path,size):
                if frozenset(group) not in self.all:continue
                if all((a,r,b) in group or self.parent.get((a,r))==(b,) for a,r,b in path):
                    possible.append(size)
        return max(possible,default=0)
    def encode(self,q,p,d):
        if not p['agree']:
            assert d['winner'] is None
            return None
        path=tuple(map(tuple,d['winner']))
        assert 2<=len(path)<=4 and self.lex.labels[path[-1][2]]==p['agree']
        m=self.witness(path)
        tokens=words(q)
        anchors=self.lex.locate(tokens)
        ids=[(j,h) for j,h,k in anchors if k==path[0][0]]
        variants=[lexical(tokens,j,h,tuple(r for a,r,b in path)) for j,h in ids]
        assert variants
        left=[m>0,m>1,m==len(path),d['terminals']==1]
        right=[all(v[i] for v in variants) for i in range(6)]+[len(anchors)==1]
        assert len(left)==4 and len(right)==7
        vec=lambda flags:sum(int(b)<<i for i,b in enumerate(flags))
        return [vec(left),vec(right)]
def build(questions,groups,pred):
    b=Basis(groups)
    assert len(questions)==len(pred)
    return [b.encode(q,*sample['bound']) for q,sample in zip(questions,pred,strict=True)]
def make(src,out,dst):
    dst.mkdir(exist_ok=True)
    for tag in ['dev','new']:
        read=lambda name:json.loads((src/(tag+'_'+name+'.json')).read_bytes())
        q,g=read('questions'),read('batch')
        a=(out/(tag+'_answers.json')).read_bytes()
        receipt=json.loads((D.parent/'fact_world'/(tag.upper()+'_SEAL.json')).read_bytes())
        assert (sha(pack(q)),sha(pack(g)),sha(a))==(receipt['questions'],receipt['requests'],receipt['predictions'])
        x=build(q,g,json.loads(a))
        buf=pack(x)+b'\n'
        print(tag,len(x),len({tuple(t) for t in x if t}),sha(buf))
        put(dst/(tag+'_input.json'),buf)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    make(*map(Path,sys.argv[1:]))
