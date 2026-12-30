"""Causal candidate graph. Only advance(sentence) can supply text to the cells."""
from pathlib import Path
import sys,re,itertools
from collections import namedtuple,Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from openpi_grid import WORD,norm,spans
from openpi_param import code
def lex(s):return frozenset(s.split())
ART=lex('a an the your my our its their any some several more few these those this that enough all remaining each other another both one two three four half five six cup cups teaspoon tablespoon teaspoons tablespoons pieces ounce ounces pinch drops amount')
PRO=lex('it them they he she i you me yourself we us there here mine him her themselves someone something himself herself yourself itself')
PRE=lex('in into inside on onto to from of under over above below around by near outside at between against off through beside behind across')
JOIN=lex('as and or until once before after then without within with because if when while for but so until which where than along by when plus like about during')
MOVE=lex('add put place pour transfer bring take insert move set push return remove fill cover apply spread top lay leave keep serve gather get attach drop sprinkle mix stir combine blend whisk shake toss add divide fold cut open close prepare make roll dip arrange store wrap turn use hang tie stick tuck lower slide drain squeeze scoop drop press position stack fit find carry empty grab hold pop pack lay collect spread bake heat cook rinse mix clean dip draw seal turn flip attach throw discard put place pick')
AUX=lex('are is does do did be can will want should would has have need needs may now not must was were been very just only also how as too slowly gently still down up out away back firmly evenly well carefully tightly completely together aside again until finally next then first last ready done finished start continue allow let using making working cool down warm hot cold new other such much same little small large medium sized long few good big dry wet tight clean thoroughly')
STOP=ART|PRE|JOIN|PRO|MOVE|AUX
VESSEL=lex('bowl bowls blender pan dish cup cups glass glasses mug pot saucepan skillet container containers bag jar bottle box bucket tray tin shaker basket mixer can teapot pitcher bowl plate oven kettle tub freezer fridge refrigerator room house home garage drawer closet cabinet shelf shelves book pocket pouch bowl basket blender vase folder sink water')
SURFACE=lex('surface top lid edge bottom table counter board paper tray pan plate rack stove floor ground wall ceiling workbench desk cloth towel sheet mat side bread pizza shelf door outside finger fabric tile wood top floor surface top pad cardboard dish grill screen back front ends end chair base bed middle surface')
ATTR=lex('fresh chopped melted sliced powdered grated heavy regular heat medium size large sized small sharp fine white black brown red sweet cooked hot cold crushed thin thick warm clean empty unused glass wooden plastic flat top right left dry little large soft extra new mixing serving sauce high low good separate enough clean dry damp cool wet dry second first small available remaining prepared same wide baking nonstick airtight greased greased cutting other wooden')
FLOW=lex('add mix stir combine blend whisk shake toss fold pour place put drop transfer insert return')
BAN=lex('minutes minute second seconds hour hours bit time way times more enough each together aside step next number degree degrees point top part end desired example pieces side middle front rest pinch tablespoon tablespoons cupful gallon cups tablespoons teaspoons taste direction')
MANY=lex('add combine mix place pour fill set sprinkle arrange put take')
PHRASE={'cutting board','ice cream','baking sheet','baking dish','serving dish','hot dog','hot dogs','work surface','mixing bowl','plastic bag','food processor','sauce pan','frying pan','dining table','paper towel','ice cube','ice cubes'}
def clean(x):return x not in STOP and not x.isdigit()and len(x)>1
def base(x):
    if x.endswith('ies')and len(x)>4:return x[:-3]+'y'
    if len(x)>3 and x.endswith('s')and not x.endswith(('ss','us','is')):return x[:-1]
    return x
def typed(a):return a in VESSEL or a in SURFACE or base(a)in VESSEL or base(a)in SURFACE
def form(x,pre=''):
    w=x.split()[-1]
    if pre in ('on','onto','over','against'):p='on'
    elif pre in ('under','below','near','outside','behind','around','between'):p=pre
    elif pre in ('into','in','inside'):p='in'
    elif x=='home':p='at'
    else:p='on' if w in SURFACE and w not in ('pan','dish')else'in'
    return p+' '+x
Loc=namedtuple('Loc','value core i j kind prep typed mod')
def candidates(w,verb,morph,fill):
    # Span features never see the names of any reference entities.
    out=[];N=len(w)
    def push(v,i,j,k,p='',mod=False):
        if not v or v in ('-','?')or v.split()[-1]in STOP:return
        if v in ('removed','outside','together'):text=v
        else:text=form(v,p)
        out.append(Loc(text,v,i,j,k,p,typed(v.split()[-1]),mod))
    for k,p in enumerate(w):
        if p not in PRE or p in ('by','of','off'):continue
        i=k+1
        while i<N and (w[i]in ART or w[i].isdigit()):i+=1
        j=i
        while j<N and j-i<4 and (clean(w[j])or w[j]in ATTR):j+=1
        if j<=i:continue
        edge=w[j-1]
        if edge in BAN or edge in AUX and edge not in VESSEL:continue
        phrase=' '.join(w[i:j])
        push(phrase,i,j,1,p,len(w[i:j])>1 and phrase not in PHRASE)
        if morph and j-i>1:
            push(edge,j-1,j,1,p)
            if j-i>=3:push(' '.join(w[j-2:j]),j-2,j,1,p,True)
    for i,s in enumerate(w):
        if typed(s)and s not in BAN:
            push(s,i,i+1,2)
    if fill:
        defaults=[]
        if verb in FLOW:defaults+=['bowl']
        if verb in ('get','take','grab','hold','pick','collect'):defaults+=['hand']
        if verb in ('remove','discard','throw'):defaults+=['removed']
        if verb in ('cook','heat','bake'):defaults+=['oven' if verb=='bake'else'pan']
        if verb in ('serve','arrange'):defaults+=['plate']
        for y in defaults:push(y,-1,-1,3)
        for y in ('bowl','table','counter','hand','pan'):push(y,-1,-1,4)
    return tuple(dict.fromkeys(out))
def mark(s):
    return tuple(re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)*|[,.:;!?()]",norm(s)))
def occurrence(ws,visible):
    by={}
    for i,v in enumerate(ws):
        if not WORD.fullmatch(v):continue
        for n in range(1,4):
            if i+n>len(ws)or not WORD.fullmatch(ws[i+n-1]):break
            a=' '.join(ws[i:i+n])
            if a in visible:by.setdefault(a,[]).append((i,i+n))
    return by
def useful(a):
    u=a.split()
    return all(clean(x)or x in ATTR for x in u)and clean(u[-1])and u[-1]not in BAN
def same(a,b,morph):
    return a==b or (morph and base(a)==base(b))
def validplace(y):
    return bool(y)and y not in ('?','-')
class Model:
    def __init__(self,banks,arm='field',bar=0,limit=3):
        self.bank=banks;self.arm=arm;self.bar=bar;self.limit=limit;self.clock=0
        self.mem={};self.out={};self.focus=[];self.last='';self.when=-100;self.trace=[];self.names={};self.count=Counter()
        self.morph=arm!='literal';self.history=arm!='sentence';self.scenes=self.history and arm!='private'
    def voltage(self,k,*bits):
        m=code(*bits);self.count[k,m]+=1
        return self.bank[k][m] if self.arm!='erased'else 0
    def advance(self,s):
        self.clock+=1
        for a in spans([s]):self.names.setdefault(a,len(self.names))
        w=mark(s);hits=occurrence(w,self.names)
        action=next((x for x in w[:5]if x in MOVE),w[0]if w else'')
        moves=action in MOVE
        pronoun=any(x in PRO for x in w[:5])
        focus=self.focus if self.history else []
        locs=candidates(w,action,self.morph,self.arm!='extract')
        shared=self.last if self.scenes and self.clock-self.when<=2 else ''
        frame=[];this={};queue=[];scored=[];places=[]
        for a,id in self.names.items():
            active=a in hits
            old=self.out.get(a,'-')if self.history else '-'
            recent=self.mem.get(a,0)>=self.clock-2 and a in self.mem
            f=a in focus
            if not active and (not self.history or not(f or recent)):
                this[a]=([],old);continue
            coords=hits.get(a,[(-1,-1)])
            n=len(a.split())
            if not useful(a):
                this[a]=([],old);continue
            def label(i,j):
                prev=w[i-1]if i>0 else ''
                left=i-1
                while left>=0 and (w[left]in ART or w[left]in ATTR or w[left].isdigit()):left-=1
                parent=w[left]if left>=0 else ''
                done=j==len(w)or j>=0 and (w[j]in STOP or not WORD.fullmatch(w[j]))
                simple=n==1 or a in PHRASE
                return self.voltage('subject',active,active and done,prev in ART,parent in MOVE or i==1,
                      parent in ('and','or',',','of','with'),n>1 and a.split()[0]in ATTR,
                      parent in PRE-{'of','from'}or prev in ('to','into','on','in'),f,f and pronoun,simple,
                      n>1 and done and (parent in MOVE or prev in ART))
            subj,i,j=max((label(i,j),i,j)for i,j in coords)
            guesses=list(locs)
            if validplace(old):guesses.append(Loc(old,old.partition(' ')[2]or old,-1,-1,5,'',False,False))
            if shared:guesses.append(Loc(shared,shared.partition(' ')[2]or shared,-1,-1,6,'',True,False))
            order={}
            for l in guesses:
                explicit=l.kind==1
                after=active and l.i>=j
                lead=l.i>=0 and l.j<=i and l.i<=4
                source=l.prep=='from'
                me=same(a,l.core,self.morph)or (active and i<l.j and j>l.i and l.i>=0)
                target=explicit and not source and l.prep not in ('between','near','behind')
                carries=l.kind==6 and action in FLOW
                q=self.voltage('place',explicit,l.typed,target,after,lead,source,l.mod,l.kind==3,
                              l.kind==5,carries,me)
                short=after and l.i-j<5
                linked=after and not set(w[j:l.i]).intersection(('.',';','!','?'))
                r=self.voltage('link',after,short,linked,target,active and l.i>=0,l.kind==5 and not active,
                         l.kind==5 and not moves,carries,l.kind==2 and not after,moves and l.i>=0,f and l.kind==5)
                score=q+r
                if self.arm=='fixed':score=0
                if l.value not in order or order[l.value][0]<score:order[l.value]=score,l
            top=sorted(order.values(),key=lambda x:-x[0])[:5]
            rank=[l.value for _,l in top]
            if not top:
                this[a]=([],old);continue
            v,l=top[0];loc=l.value
            if self.arm=='erased':v=0
            self.mem[a]=self.clock if active else self.mem.get(a,0)
            use=self.voltage('commit',v>0,subj>0,moves,f,l.kind==1,l.kind==6,l.kind==5,loc==old,
                not active,loc=='removed',loc!=old)
            if self.arm=='fixed':use=1 if active else -1
            state=loc if use>0 or active else old
            this[a]=(rank,state)
            if active:scored.append((subj,-id,a))
            if l.kind==1 and v>0 and l.typed and l.prep!='from':places.append((v,-id,loc))
            if subj>0 and state==loc and v>0:
                bits=(action in FLOW or action in ('store','serve','drop','set','hang','stick','attach','spread','apply','lay','push','arrange','slide','wrap','dip'),
                     moves,subj>=7,l.kind==1,l.typed,l.kind in (3,4,5),loc==old,not active and pronoun,
                     f,typed(a.split()[-1]),n>1 and a not in PHRASE)
                extra=self.voltage('emit',*bits)
                score=use+subj+min(v,22)
                frame.append((score,id,loc,code(*bits),use))
                if (extra if self.arm!='parent'else use)>self.bar:
                    queue.append((score,-id,a,loc))
        if self.arm in ('fixed','erased'):
            queue=[(1,-self.names[a],a,rank[0])for a,(rank,_)in this.items() if a in hits and rank]
        self.trace.append(frame)
        events=[]
        for _,neg,a,v in sorted(queue,reverse=True):
            if len(events)>=self.limit:break
            events.append([-neg,v])
        self.focus=[a for v,neg,a in sorted(scored,reverse=True)[:3]if v>0]
        if places:self.last=max(places)[2];self.when=self.clock
        elif frame and moves and action in FLOW:
            self.last=max(frame,key=lambda r:(r[0],-r[1]))[2];self.when=self.clock
        self.out={a:v for a,(rank,v)in this.items()}
        return list(this.values()),events
def run(sentences,banks,arm='field',bar=0,limit=3):
    m=Model(banks,arm,bar,limit)
    ranks=[];state=[];events=[]
    for t,s in enumerate(sentences):
        now,e=m.advance(s)
        for j,(rank,val)in enumerate(now):
            if j==len(state):state.append(['-']*(t+1));ranks.append([[]for _ in range(t)])
            ranks[j].append(rank);state[j].append(val)
        events.append(e)
    return dict(rank=ranks,state=state,events=events),m.count
