"""Separate question/headers and optional visible-cell evidence. No query construction."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re,sys,tempfile,unicodedata
import numpy as np

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE))
tempfile.tempdir=str(HERE)
PINS={'table_cell/model.py':'6bcd3706d1fc1986a95f3a3594fa7d08dc4f82e75be9498bc3d3d93f13ac6d29',
      'table_cell/WEIGHTS.json':'d923362b93cc8e9793d582003d8b519fabd125fdcbcea6fbcb544110ce7deaec',
      'stem.py':'ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25',
      'hia_theta.py':'f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7'}
for n,pin in PINS.items():
    if sha256((ENGINE/n).read_bytes()).hexdigest()!=pin:
        raise ValueError('unexpected upstream artifact')

from table_cell.model import Table,lemma
from stem import recurrent

WORD=re.compile(r'[^\W_]+')
NUMBER=re.compile(r'(?<!\w)[+\-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\w)')
QUOTED=re.compile(r"""["“][^"”]{1,100}["”]|(?<!\w)'[^']{1,100}'(?!\w)""")
MODES=('hia48','f64','no_theta','static')


def normalize(s):
    return unicodedata.normalize('NFKC',str(s))


def terms(s):
    return tuple(WORD.findall(normalize(s).lower()))


class Visible:
    """Transient index only. No questions or targets enter the constructor."""
    def __init__(self,headers,types,rows):
        self.schema=tuple(headers),tuple(types)
        self.keys=defaultdict(dict)
        self.lens=defaultdict(set)
        for row in rows:
            if len(row)!=len(headers):
                raise ValueError('column width')
            for j,x in enumerate(row):
                literal=normalize(x).strip()
                v=terms(literal)
                if 1<=len(v)<=24:
                    self.keys[v].setdefault(j,literal)
                    self.lens[v[0]].add(len(v))

    def spans(self,q):
        for i,t in enumerate(q):
            for n in sorted(self.lens.get(t,()),reverse=True):
                if i+n<=len(q):
                    matches=self.keys.get(q[i:i+n])
                    if matches:
                        yield i,i+n,matches


class Reader:
    def __init__(self,weights=None):
        self.w=json.loads((HERE/'WEIGHTS.json').read_bytes()) if weights is None else weights
        self.lex={k:set(v.split()) for k,v in self.w.items() if type(v) is str}
        self.u=self.w['condition']
        self.base=Table()
        self.calls=0
        self.kernels={}

    def curve(self,mode):
        if mode not in MODES:
            raise ValueError('unknown field mode')
        if mode not in self.kernels:
            if mode=='static':
                field=[1.,1.,1.,1.,0.,0.,0.,0.,0.]
            else:
                a,dt=self.w['drive']
                x=np.zeros((1,9,2))
                x[0,0]=[a,-a]
                h,n=recurrent(x,backend='hia48' if mode=='hia48' else 'f64',dt=dt,
                              use_theta=mode!='no_theta')
                self.calls+=int(n)
                delta=h[0,:,::2]-h[0,:,1::2]
                s=delta@self.w['read'][:delta.shape[1]]
                field=list(map(float,s/s[0]))
            self.kernels[mode]=field
        return self.kernels[mode]

    def headers(self,q,columns):
        stems=tuple(map(lemma,q))
        positions=defaultdict(list)
        for i,t in enumerate(stems):
            positions[t].append(i)
        features=[]
        anchors=set()
        for j,header in enumerate(columns):
            words=tuple(lemma(t) for t in terms(header))
            main=tuple(x for x in words if x not in self.lex['omit']) or words
            hits={}
            for w,level in ((words,1.0),(main,.94)):
                if not w: continue
                for a in positions.get(w[0],()):
                    if stems[a:a+len(w)]==w:
                        k=(a,a+len(w))
                        hits[k]=max(hits.get(k,0.),level)
                        anchors.add(k)
            for w in main:
                for v in [w,*sorted(self.base.syn.get(w,set())-{w})]:
                    score=(.66 if v==w else .47)/(1+.1*(len(main)-1))
                    for a in positions.get(v,()):
                        hits[a,a+1]=max(hits.get((a,a+1),0),score)
            features.append([(a,b,p) for (a,b),p in sorted(hits.items())])
        return features,anchors

    def spans(self,q,tokens,text,anchors):
        size=len(q)
        lex=self.lex
        candidates=defaultdict(set)
        for pattern,name in [(NUMBER,'number'),(QUOTED,'quoted')]:
            for n in pattern.finditer(text):
                seq=[i for i,m in enumerate(tokens) if m.start()>=n.start() and m.end()<=n.end()]
                if seq:
                    candidates[seq[0],seq[-1]+1].add(name)
        stop=lex['filler']|lex['ignore']|lex['positive']|lex['negative']|lex['boundary']
        cuts={a for a,b in anchors}
        after={b for a,b in anchors}
        break_after=lex['predicate']|lex['boundary']
        lead=lex['predicate']|lex['filler']
        for i,t in enumerate(q):
            if t in stop:
                continue
            if tokens[i].group()[0].isupper():
                j=i+1
                while j<size and j not in cuts and tokens[j].group()[0].isupper() and q[j] not in stop:
                    j+=1
                candidates[i,j].add('capital')
            if i>0 and q[i-1] not in lead and i not in after:
                continue
            j=i+1
            while j<size and j-i<12 and j not in cuts and q[j] not in break_after:
                j+=1
            while j>i and q[j-1] in stop:
                j-=1
            if j>i:
                candidates[i,j].add('span')
        return candidates

    def direction(self,q,start,field):
        votes=[.40,0.,0.]
        for k in range(start-1,max(-1,start-5),-1):
            x=q[k]
            if x in self.lex['boundary']: break
            direction=1 if x in self.lex['positive'] else 2 if x in self.lex['negative'] else 0
            if direction:
                votes[direction]+=field[start-k-1]
        return votes.index(max(votes))

    def topic(self,q,mentions,agg,prior,types,field):
        w=self.w['topic']
        scores=[]
        for j,row in enumerate(mentions):
            best=0.
            for a,b,p in row:
                context=q[max(0,a-5):a][::-1]
                ask=max([field[k] for k,t in enumerate(context) if t in self.lex['prefix'] or t in self.lex['high']]+[0.])
                guard=max([field[k] for k,t in enumerate(context) if t in self.lex['strong']]+[0.])
                best=max(best,w['strength']*p+w['front']*(a<=3)+w['cue']*ask-w['drag']*guard)
            scores.append(best+w['previous']*(prior==j)+w['numeric']*(types[j]=='real' and agg in (1,2,4,5)))
        return scores

    def local(self,q,a,b,header,field):
        best=0.
        for s,t,p in header:
            if t<=a:
                gap=a-t
                if gap>6:continue
                bridge=q[t:a]
                if any(c in self.lex['boundary'] for c in bridge):continue
                strength=p*(.4+.6*field[max(0,gap-1)])
                if gap and any(c in self.lex['predicate'] for c in bridge):
                    strength*=1.25
                if any(c not in self.lex['filler']|self.lex['negative']|self.lex['positive'] for c in bridge):
                    strength*=.5
            elif s>=b:
                gap=s-b
                if gap>4 or any(c in self.lex['boundary'] for c in q[b:s]):continue
                strength=p*(.3+.7*field[max(0,gap-1)])
                if 'as' in q[b:s]:strength*=1.25
            else:continue
            best=max(best,strength)
        return best

    def extract(self,question,headers,types,agg,prior,visible=None,mode='hia48'):
        text=normalize(question)
        tokens=list(WORD.finditer(text))
        q=tuple(m.group().lower() for m in tokens)
        if not 1<=len(q)<=self.w['limits']['words'] or not 1<=len(headers)==len(types)<=128:
            return (-1,-1,())
        if visible is not None and (not isinstance(visible,Visible) or visible.schema!=(tuple(headers),tuple(types))):
            raise ValueError('wrong visible schema')
        field=self.curve(mode)
        features,anchors=self.headers(q,headers)
        topics=self.topic(q,features,agg,prior,types,field)
        spans=self.spans(q,tokens,text,anchors)
        cell={} if visible is None else {(i,j):match for i,j,match in visible.spans(q)}
        u=self.u
        lex=self.lex
        stop=lex['filler']|lex['ignore']|lex['boundary']|lex['positive']|lex['negative']
        boundaries=lex['boundary']|lex['predicate']
        found=[]
        for a,b in sorted(set(spans)|set(cell)):
            suffix=b==len(q) or q[b] in boundaries
            prefix=a>0 and q[a-1] in lex['predicate']
            cats=spans.get((a,b),set())
            begin=tokens[a].start()
            end=tokens[b-1].end()
            if begin>0 and text[begin-1] in '+-' and (begin==1 or not text[begin-2].isalnum()):
                begin-=1
            lit=text[begin:end]
            numeric=bool(NUMBER.fullmatch(lit))
            at=cell.get((a,b),{})
            if b-a==1 and q[a] in stop and not (at and prefix and suffix):
                continue
            op=self.direction(q,a,field) if numeric else 0
            weight=(u['anchor']*prefix+u['end']*suffix+u['coverage']*min(b-a,6)+u['number']*numeric+
                u['capital']*('capital' in cats)+u['quoted']*('quoted' in cats)+u['compare']*(op!=0))
            if (a,b) in anchors:weight-=8
            if b-a==1 and q[a] in stop:weight-=9
            if a==0:weight-=5
            if any(t in lex['boundary'] for t in q[a:b]):weight-=3
            if visible is not None and not at:weight-=8
            for j in (at if at else range(len(headers))):
                if not at and not features[j] and not numeric:continue
                local=self.local(q,a,b,features[j],field)
                score=weight+u['match']*local
                if numeric:
                    score+=u['type']*(types[j]=='real')
                elif types[j]=='real':score-=6
                if at:
                    score+=u['cell']-u['ambiguous']*(len(at)-1)
                elif not local and not op:
                    continue
                gain=score-u['threshold']
                if gain>0:
                    found.append((gain,a,b,j,op,at[j] if at else lit))
        candidates=sorted(found,key=lambda row:(-row[0],row[1],row[3]))[:self.w['limits']['beam']]
        best=None
        for selected in sorted(range(len(headers)),key=lambda c:-topics[c])[:8]:
            total=topics[selected]
            picked=[]
            occupied={selected}
            for score,a,b,c,op,value in candidates:
                if c in occupied or any(x<b and a<y for x,y,*_ in picked):
                    continue
                occupied.add(c)
                total+=score
                picked.append((a,b,c,op,value))
                if len(picked)>=self.w['limits']['conditions']:break
            if best is None or total>best[0]:
                best=(total,selected,tuple((c,o,v) for a,b,c,o,v in sorted(picked)))
        return agg,best[1],best[2]

    def propose(self,question,headers,types,rows=None,mode='hia48'):
        op,prior=self.base.propose(question,headers,types,mode)
        visible=rows if rows is None or isinstance(rows,Visible) else Visible(headers,types,rows)
        return self.extract(question,headers,types,op,prior,visible,mode)
