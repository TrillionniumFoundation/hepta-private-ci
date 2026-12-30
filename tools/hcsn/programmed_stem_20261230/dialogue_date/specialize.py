"""Calendar specialization from surface conversations plus their timestamps."""
import clock as C
from tags import *
import sys,json
from pathlib import Path
ROOT=C.ROOT
sys.path.insert(0,str(ROOT.parent/'dialogue_answer'))
import predict as old
guard(Path(old.__file__).resolve()==ROOT.parent/'dialogue_answer'/'predict.py')
from observe import Matrix,visible,encode,digest,words,lemma,PULSE,CALLS,ARMS,dot
from acquire import load
HEADS=('field','direct','unit','exp','author','bm25','static','zero','ungated','latest','consensus')
EXPECTED='4a73cbcaa4285a1beb4ce9f7f23ea6b3a28203ae75ab84f5ab4b36dc93bb1487'
def lock():
    files=['clock.py','ROWS.json','tags.py','specialize.py','grade.py','PROTOCOL_ZH.md']
    return digest(encode([old.lock()]+[digest((ROOT/k).read_bytes()) for k in files]))
def open_parent(p):
    a=json.loads(p.read_bytes())
    guard(a['profile']==old.lock() and digest(encode(a['batches']))==a['predictions']==EXPECTED)
    return a
class Daughter:
    def __init__(self,c):
        self.m=Matrix(*visible(c))
        self.stamps={i:C.stamp(c['session_'+str(i)+'_date_time']) for i in set(self.m.session)}
        self.tags=[list(cues([v.lower() for v in w],self.stamps[s])) for w,s in zip(self.m.tokens,self.m.session)]
    def write(self,q,parent):
        qw=words(q)
        if not ask(qw):return [False,{}]
        ranks,cov,lex=self.m.query(q)
        guard(all(r[0]==ranks[n] for n,r in zip(ARMS,parent,strict=True)))
        subjects={p for p,alias in self.m.names.items() if alias&set(map(lemma,qw))}
        def answer(head):
            name=head if head in ranks else 'field'
            mode=head if head in ('exp','unit') else 'flow'
            candidates=[]
            for rank,i in enumerate(ranks[name]):
                if not self.tags[i]:continue
                ls=[lemma(t.lower()) for t in self.m.tokens[i]]
                hit=[j for j,x in enumerate(ls) if x in lex and x not in NOISE]
                actor=len(subjects)==1 and self.m.actor[i] in subjects
                wrong=len(subjects)==1 and not actor
                for j,tag in enumerate(self.tags[i]):
                    pos,n,unit,form,certainty=tag
                    distance=min((abs(pos-k) for k in hit),default=100)
                    pulse=PULSE[mode][min(24,max(0,distance-1))] if distance<=25 else 0.
                    f=[1/(rank+1),cov[i],int(actor),certainty,pulse,self.m.ask[i],int(wrong)]
                    score=dot(W['score'],f)
                    candidates.append((score,-rank,-j,i,tag,distance))
            if not candidates:return None
            score,nr,nj,i,tag,distance=max(candidates)
            valid=cov[i]>=W['gate'][0] and score>=W['gate'][1] and distance<=25
            day=self.stamps[self.m.session[i]]
            if head=='latest':day=self.stamps[max(self.stamps)]
            method=head if head in ('direct','zero') else 'hia'
            value=emit(day,tag,qw,method)
            return [value,i,-nj,int(valid or head=='ungated')]
        replies={head:answer(head) for head in HEADS[:-1]}
        guard(replies['field']==replies['direct'])
        same=[replies[k] for k in ('field','author','static','unit','exp','bm25')]
        replies['consensus']=same[0] if same[0] and all(z==same[0] for z in same) else None
        return [True,replies]
def record(path,ranks):
    parent=open_parent(ranks)
    data,h=load(path)
    guard(parent['input']==h)
    rows=[]
    n_tags=0
    for e,batch in zip(data,parent['batches'],strict=True):
        d=Daughter(e['conversation'])
        n_tags+=sum(len(t) for t in d.tags)
        guard(d.m.signature==batch['weight_id'])
        rows.append([d.write(q['question'],b) for q,b in zip(e['qa'],batch['rows'],strict=True)])
    return dict(heads=HEADS,profile=lock(),source=h,rows=rows,tags=n_tags,
                decisions=digest(encode(rows)),parent=EXPECTED,clock_calls=C.CALLS,pulse_calls=CALLS,
                external_actions=0)
def smoke():
    s=(2024,3,1)
    for utterance,expected in [('I left yesterday','29 February, 2024'),('I moved two months ago','January 2024'),
                                ('I worked there last year','2023'),('I will leave tomorrow','2 March, 2024'),
                                ('I was there last Monday','26 February, 2024')]:
        tag,=list(cues(words(utterance),s))
        guard(emit(s,tag,['when'])==expected==emit(s,tag,['when'],'direct'))
    guard(not ask(words('Who asked what day it was?')))
    print(lock())
if __name__=='__main__':
    if sys.argv[1:]==['smoke']:smoke()
    else:
        src,ranks,out=map(Path,sys.argv[1:])
        r=record(src,ranks)
        with out.open('xb') as f:f.write(encode(r))
        print(r['profile'],r['decisions'],r['clock_calls'])
