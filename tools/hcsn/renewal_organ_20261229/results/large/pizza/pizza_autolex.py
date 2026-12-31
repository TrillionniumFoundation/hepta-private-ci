"""Unpaired role proposals. No train/test answer reader, hidden role index or order features."""
from collections import Counter,defaultdict
from dataclasses import dataclass,field
from pathlib import Path
import hashlib,json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_machine as m
import pizza_scope as s

ROLES=frozenset(m.CLASS)|{m.NEG}
ARMS=('base','majority','lexvote','evidence','protected','local','guard')
def norm(token):return token.lower().strip('.,?!;:')
def hashof(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def features(row,i):
    def atom(j):
        if j<0:return -1
        if j>=len(row)-1:return -2
        k,p=row[j]
        return k if k else ' '.join(map(norm,p))
    # Literal unrecognized context tokens remain opaque. The center is never used here.
    a,b,c,d=[atom(i+j)for j in (-2,-1,1,2)]
    return ((0,b,c),(1,a,b,c),(2,b,c,d))

def candidate(tok,lex):
    k,p=tok
    if not k and len(p)==1:
        v=norm(p[0])
        if v and (v,)not in lex:return v
    return None

def unique_vote(index,keys):
    # A context supports a role only when >=2 distinct anchor expressions are present.
    # The observed role set includes all competitors, even singleton or non-writable roles.
    voters=[];rich=[]
    for key in keys:
        d=index.get(key)
        if not d:continue
        if sum(map(len,d.values()))>=2:
            voters.append(set(d))
        for k,words in d.items():
            if len(words)>=2:rich.append((k,key))
    if not voters:return None
    possible=set.intersection(*voters)
    if len(possible)!=1:return None
    k=next(iter(possible))
    return k if k in ROLES and any(w==k for w,_ in rich)else None

def best(counter):
    if not counter:return None
    return max(counter,key=lambda k:(counter[k],-k))

def bits(k):return tuple(m.bits(k,4))
def verify(table):
    if any(type(x)is not str or not x or norm(x)!=x or x.split()!=[x] or
           type(k)is not int or k not in ROLES for x,k in table.items()):
        raise ValueError('sparse edit')

@dataclass
class Patch:
    lex:dict
    anchors:dict
    edits:dict
    reason:dict
    generation:int=0
    stack:list=field(default_factory=list)
    def ticket(self):return self.generation,self.fingerprint()
    def role(self,word):return self.edits.get(word)
    def fingerprint(self):
        rows=[(w,bits(k))for w,k in sorted(self.edits.items())]
        keys=[json.dumps(q,ensure_ascii=False)+':'+str(k)+':'+json.dumps(sorted(v),ensure_ascii=False)
              for q,roles in self.anchors.items()for k,v in roles.items()]
        return hashof([m.lex_digest(self.lex),sorted(keys),rows])
    def commit(self,old,delta):
        if self.ticket()!=old:raise ValueError('stale generation')
        if not delta or not(set(delta).isdisjoint(self.edits)):raise ValueError('duplicate or empty')
        verify(delta)
        if any((w,)in self.lex for w in delta):raise ValueError('frozen vocabulary')
        self.edits.update(delta)
        self.generation+=1
        rec=old,self.ticket(),dict(delta)
        self.stack.append(hashof(rec))
        return rec
    def undo(self,receipt):
        before,after,rows=receipt
        if not self.stack or self.stack[-1]!=hashof(receipt) or self.fingerprint()!=after[1] or any(self.edits.get(w)!=k for w,k in rows.items()):
            raise ValueError('wrong tip')
        trial=Patch(self.lex,self.anchors,{w:k for w,k in self.edits.items()if w not in rows},self.reason)
        if trial.fingerprint()!=before[1]:raise ValueError('incomplete reversal')
        self.edits=trial.edits
        self.stack.pop();self.generation+=1
    def encode(self,text,local):
        row=m.lex(text,self.lex)
        if row is None:return None
        # A lookup sees only the original tokenization, never previous proposals.
        edited=[]
        for i,tok in enumerate(row):
            e,p=tok
            word=candidate(tok,self.lex)
            if word in self.edits:
                k=self.edits[word]
                if not local or unique_vote(self.anchors,features(row,i))==k:
                    # Sparse ±1 F32 word head, fixed 4-bit role.
                    e=s.route(np.asarray(bits(k),dtype='<f4'))
            edited.append((e,p))
        return edited
    def rows(self,texts,local):return [self.encode(t,local)for t in texts]

def fit(texts,protected=(),lexical=None):
    """Use only unlabeled source strings, old input support and the original role table.
    Return frozen choice of proposed edits, not an authorization or confidence estimate.
    """
    lex=s.lexicon()if lexical is None else lexical
    if any(not isinstance(t,str) for t in texts):raise ValueError('pure text only')
    index=defaultdict(lambda:defaultdict(set))
    raw=defaultdict(Counter)
    views=defaultdict(list)
    old=set()
    for t in protected:
        row=m.lex(t,lex)
        if not row:raise ValueError('old text')
        old.update(candidate(tok,lex)for tok in row)
    for text in sorted(set(texts)):
        row=m.lex(text,lex)
        if not row:raise ValueError('adaptation text')
        for i,tok in enumerate(row[:-1]):
            role,sp=tok
            keys=features(row,i)
            key=candidate(tok,lex)
            if key is not None:
                views[key].append(keys)
            else:
                for q in keys:index[q][role].add(' '.join(map(norm,sp)))
                if role in ROLES:raw[keys[0]][role]+=1
    choices={arm:{} for arm in ARMS}
    reason={}
    for word,contexts in sorted(views.items()):
        weak=Counter()
        diverse=Counter()
        votes=[]
        for keys in contexts:
            weak.update(raw.get(keys[0],{}))
            diverse.update({k:len(v)for k,v in index.get(keys[0],{}).items()if k in ROLES})
            v=unique_vote(index,keys)
            if v is not None:votes.append((v,keys[0]))
        if weak:choices['majority'][word]=best(weak)
        if diverse:choices['lexvote'][word]=best(diverse)
        if len(contexts)<4:r='few'
        elif len({v for v,q in votes})>1:r='conflict'
        elif len(votes)*2<len(contexts)or len({q for v,q in votes})<2:r='insufficient'
        else:
            k=votes[0][0]
            choices['evidence'][word]=choices['local'][word]=k
            if word not in old:
                choices['protected'][word]=choices['guard'][word]=k
                r='write'
            else:r='old'
        reason[word]=r
    out={}
    for arm,edits in choices.items():
        verify(edits)
        out[arm]=Patch(lex,dict(index),edits,reason)
    return out

def predict(model,texts,arm='guard',port=None):
    rows=model[arm].rows(texts,arm in ('guard','local'))
    if port is None:
        W=s.weights()
        port=lambda ix:W[ix]
    return s.streams(rows,port)
