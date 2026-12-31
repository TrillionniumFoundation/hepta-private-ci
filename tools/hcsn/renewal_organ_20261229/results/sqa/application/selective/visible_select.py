"""Deterministic presentation policy. Reads only the training input and frozen predictions."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,json,math,re,sys

INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
ARMS={"seed":"b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc","g1":"297971443a24ed0c82518f8dc160853e87c6dfb149d957ce1420cc2721247563","g2":"7bbc2e2c79c5aaff5912667274d23bd71fe95e30f51b7dd2e3aca5c465caa256","g3":"88ee9e7efdd05fcf005ade8766950cf0b745819f290bd3374a611034a6622689","g4":"5ce7fe68fd63d25a2788bf288c80d7296925a036a7e0d76dc5c5efd661f1b8df","g5":"38bb3ac27d700a92e28614ea32ae0278958f04ce4f43a66378ae3f5dd004025b","g6":"650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e","static":"3d1b915b29ec6e832045996d216f57a2a877528ffcfe37347ff5ac825d53f75a","previous":"0ce4628a28f2e09a5c7db8c084671745ae4ea5ff0695ad32822eaa8e1a0ded2b","rows":"92facff698670c6baa4b21e69907b0a21143e50167b805aa53e3ab06822a136e","columns":"1d11c001fab4b5595e962b2b8691b5f3e3cbbeefa1da4127368fed3b4c64f52f","strict":"6613375db6f8ab05c22b5b06194812e1bf178d68c08a96ff5f80b1a97eb4cc19"}
SALT=b'sqa-visible-select-v1\0'
FAMILIES=('order','shape','language','memory','generations','static','previous','axes')
STOP=frozenset('a an the and or of on in at this these those one ones this their it was were is are do does did have has many how list all what who which show give me by from with'.split())
RESTRICT=frozenset('biggest smallest latest earliest highest lowest older younger largest most least more less fewer than after before from where whose never not last first only maximum minimum among between without except during under over above below started ended since if'.split())
ALL=frozenset('all each every list listed names different various who which what show give'.split())
ANAPHORA=frozenset('these those their they them ones previous same there such this that its their whose'.split())
def need(x):
    if not x:raise ValueError('input contract')
def encode(value):return json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()+b'\n'
def corpus(path,expected):
    b=Path(path).read_bytes();need(hashlib.sha256(b).hexdigest()==expected and b.endswith(b'\n'))
    return [json.loads(line)for line in b[:-1].split(b'\n')]
def tokens(text):
    return re.findall(r"[a-z]+|[0-9]+",text.lower())
def words(text):
    def base(w):
        if len(w)>=5 and w.endswith('ies'):return w[:-3]+'y'
        if len(w)>=4 and w.endswith('s')and not w.endswith('ss'):return w[:-1]
        return w
    return {base(w)for w in tokens(text)if w not in STOP}
def rows(x):return frozenset(i for i,j in x)
def cols(x):return frozenset(j for i,j in x)
def checked(cells,table):
    need(type(cells)is list)
    out=set()
    for v in cells:
        need(type(v)is list and len(v)==2)
        i,j=v
        need(type(i)is int and type(j)is int and 0<=i<len(table)-1 and 0<=j<len(table[0]))
        out.add((i,j))
    return frozenset(out)
def weight(table,prefix,prior,arms):
    first=not prefix[:-1]
    q=prefix[-1]
    seq=tokens(q);terms=set(seq);cur=arms['g6']
    rr,cc=rows(cur),cols(cur)
    ar,ac=rows(prior),cols(prior)
    common=rr&ar
    n=len(table)-1
    whole=len(rr)==n and len(cc)==1
    overlap=words(q)
    header_count=sum(bool(overlap&words(head))for head in table[0])
    matched=any(overlap&words(table[0][j])for j in cc)
    all_cue=bool(ALL&terms)
    number=any(w.isdigit()for w in terms)
    constrained=bool(RESTRICT&terms)or number
    anaphora=bool(ANAPHORA&terms)
    self_copy=any(words(table[i+1][j]) and words(table[i+1][j])<=overlap for i,j in cur)
    blank_cell=any(not table[i+1][j].strip()for i,j in cur)
    parts={}
    # Manual integer register. No parameters are fitted from correctness labels.
    parts['order']=5 if first else -int(len(prefix)>=4)
    parts['shape']=(5*whole+int(len(cc)==1)-7*int(len(cc)>1)-4*blank_cell
          -3*int(not whole and len(rr)*5>4*n))
    parts['language']=(5*matched+int(matched and header_count==1)
          +2*int(whole and all_cue and not constrained)
          -3*int(len(seq)>12)-int(len(seq)>8)-2*constrained
          -6*int(whole and constrained)-3*self_copy)
    parts['memory']=0 if first else (
         3*int(bool(ar)and rr==ar and ac!=cc)
        +2*int(bool(rr)and rr<ar)-4*int(anaphora and not common)
        -4*int(cur==prior)-2*int(whole and not all_cue)-2*int(not prior))
    matches={k:v==cur for k,v in arms.items()}
    stable=sum(matches['g'+str(i)]for i in range(1,6))
    parts['generations']=int(stable==5)+int(matches['seed'])-int(stable<3)
    parts['static']=int(matches['static'])-int(not matches['static']and not anaphora)
    parts['previous']=0 if first else 2*int(matches['previous'])-2*int(not matches['previous'])
    rowmode=rr==rows(arms['rows'])
    colmode=cc==cols(arms['columns'])
    parts['axes']=(2*int(rowmode)+int(colmode)+int(matches['strict'])
                  -2*int(not rowmode)-2*int(not colmode))
    need(set(parts)==set(FAMILIES))
    direct=any(cur)
    agree={k:direct and flag for k,flag in {
        'first':first,'first_full':first and whole,'six':stable==5,'all_versions':stable==5 and matches['seed'],
        'static_agree':matches['static'],'previous_agree':matches['previous'],'strict_agree':matches['strict'],
        'row_agree':matches['rows'],'column_agree':matches['columns'],
        'row_col_sets':rowmode and colmode,
        'all_controls':all(matches.values()),
        'cross':rowmode and colmode and stable==5 and matches['previous']and matches['static']
    }.items()}
    main=sum(parts.values())
    ranks={'main':main,'single':sum(parts[k]for k in FAMILIES[:4]),
        'votes':sum(matches.values()),'order':-len(prefix),
        'six':stable,'axes':parts['axes'],'static':int(matches['static']),'previous':int(matches['previous'])}
    for k in FAMILIES:ranks['minus_'+k]=main-parts[k]
    need(all(type(x)is int for x in ranks.values()))
    return agree,ranks
def iterate(table,q,ys):
    stamp=hashlib.sha256(SALT+encode(table)).digest()
    prior=frozenset()
    seen=[]
    for i,prompt in enumerate(q):
        seen.append(prompt)
        arms={k:checked(v[i],table)for k,v in ys.items()}
        agree,ranks=weight(table,seen,prior,arms)
        tie=hashlib.sha256(stamp+encode(seen)).digest()
        prior=arms['g6']
        yield stamp,arms,agree,ranks,tie
def prepare(inp,predictions):
    data=corpus(inp,INPUT)
    panel={k:corpus(Path(predictions)/(k+'.jsonl'),h)for k,h in ARMS.items()}
    need(len(data)==4257 and all(len(a)==len(data)for a in panel.values()))
    bystamp=defaultdict(list)
    for t,(table,q)in enumerate(data):
        ys={k:v[t]for k,v in panel.items()}
        need(all(len(a)==len(q)for a in ys.values()))
        replay=list(iterate(table,q,ys))
        need(len(replay)==len(q))
        bystamp[replay[0][0]].append((t,replay))
    need(len(bystamp)==692)
    order=sorted(bystamp)
    return [[e for k in keys for e in bystamp[k]]for keys in (order[:346],order[346:])]
def thresholds(A):
    values=defaultdict(list)
    n=0
    for _,episode in A:
        for stamp,arms,agree,ranks,tie in episode:
            n+=1
            if not arms['g6']:continue
            for k,v in ranks.items():values[k].append((v,tie))
    return {(k,q):sorted(p,reverse=True)[n*q//100-1]for q in [10,25,50]for k,p in values.items()}
def actions(episode,cut):
    alive={}
    for stamp,arms,agree,ranks,tie in episode:
        picks={'direct/'+k:v for k,v in arms.items()}
        picks.update({'agree/'+k:arms['g6']if flag else frozenset()for k,flag in agree.items()})
        for (k,q),low in cut.items():
            flag=(ranks[k],tie)>=low
            x=arms['g6']if flag else frozenset()
            picks['q'+str(q)+'/'+k]=x
            if k=='main':
                alive[q]=alive.get(q,True) and bool(x)
                picks['q'+str(q)+'/chain']=x if alive[q]else frozenset()
        yield picks
def main():
    z=prepare(*sys.argv[1:3]);c=thresholds(z[0])
    print(json.dumps(dict(scope='visible only, no keys',tables=[len(set(y[0][0]for _,y in group))for group in z],
         episodes=[len(g)for g in z],turns=[sum(len(y)for _,y in g)for g in z],
         visible_gate_count=len(c),main_cut_integer={str(q):v for (k,q),(v,t)in c.items()if k=='main'}),
         sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
