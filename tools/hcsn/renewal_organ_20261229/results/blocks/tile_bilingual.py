"""Self tests against a separate offscreen Qt process, synthetic boards only."""
import os,sys,time,hashlib,json,random,tempfile
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tile_runner import Desktop,Processor,observe,agrees,enc,sha,scenes
from tile_gate import certify
from tile_language import parse,features,Heads,spec

class Interaction:
    def __init__(self,worker,processor,heads,points):
        self.app=worker;self.processor=processor;self.heads=heads
        self.v=worker.send('init',points=points)
        self.draft=None;self.held=False
        assert self.v['board']==points
    def frame(self):
        return self.v['rev'],self.v['visible']
    def propose(self,text):
        v=parse(text,self.draft)
        bits=features(v,self.v,self.held)
        return v,bits
    def click(self,op):
        r=self.app.send(op,rev=self.v['rev'],ticket=self.v['ticket'])
        assert r['tag']=='clicked'
        self.v=r
    def step(self,text,arm='weights'):
        reading,bits=self.propose(text)
        op=self.heads.read(bits,arm)
        if op=='reject':
            if self.draft:self.held=True
            return op
        if op in ('stage','replace'):
            canonical=reading.canonical()
            proposal=self.processor.predict(self.v['board'],canonical,'current')
            reason,cmd=certify(self.v,self.frame(),canonical,proposal)
            if cmd is None:
                if self.draft:self.held=True
                return 'reject'
            before=self.v['board']
            if op=='replace':self.click('cancel')
            cmd['text']=text
            self.v=self.app.send('drag',rev=self.v['rev'],**cmd)
            assert self.v['board']==before
            if self.v['tag']!='staged':
                self.draft=None;self.held=True
                return 'reject'
            self.draft=reading.source;self.held=False
        else:
            self.click(op);self.draft=None;self.held=False
        return op

def cases():
    rng=random.Random(291311)
    for k in range(4):
        h=1 if k%2 else-1
        x=h*2*rng.randint(65,80);z=2*rng.randint(-8,8)
        b=[[x,z],[-h*80,104],[-h*126,-116],[6,-42]]
        rng.shuffle(b);j=b.index([x,z])
        def target(d):
            a=[q[:]for q in b];a[j][1]+=39*d
            return a
        s='rightmost'if h==1 else'leftmost';s2='far right'if h==1 else'far left'
        c='最右侧'if h==1 else'最左边'
        rows=[
          ('negated',f'Do not move the {s} block two spaces up.',f'不要把{c}的方块往上挪两格。','reject',0),
          ('vague','Move a block up by two cells.','随便找一块上移两格。','reject',0),
          ('draft',f'Please slide the {s2} tile up by two cells.',f'麻烦你把{c}的积木向上移动两格。','stage',0),
          ('withhold','Do not confirm.','别确认。','reject',0),
          ('pending','Confirm.','确定应用。','reject',0),
          ('substitute','Change that to down two steps.','改成往下挪两格。','replace',0),
          ('apply','Go ahead with this move.','执行这一步。','commit',-2),
          ('duplicate','Apply it.','确认移动。','reject',-2),
          ('negative_undo','Never undo the last move.','不要撤销上一步。','reject',-2),
          ('undo','Take back that move.','撤回刚才的移动。','undo',0),
          ('redo','Restore that move.','重做刚才的移动。','redo',-2),
          ('undo_again','Undo that.','回到上一步。','undo',0),
          ('inline',f"Don't move the {s} cube down one step, instead up three spaces.",f'不要把{c}的方块向下移动一格，改成往上挪三格。','stage',0),
          ('cancel','Drop this draft.','算了。','cancel',0),
          ('expired','Confirm it.','确认这次移动。','reject',0),
          ('held',f'Please move the {s} tile two squares down.',f'帮我将{c}的方块往下挪两格。','stage',0),
          ('conflict',f'Move the {s} block up one space.',f'把{c}的积木往上移动一格。','reject',0),
          ('pending_after_conflict','Apply.','确认。','reject',0),
          ('correct',f'Actually, shift the {s2} square up by three cells.',f'还是把{c}的积木往上挪三格。','replace',0),
          ('commit_again','Confirm the move.','确认移动。','commit',3),
          ('stale_redo','Redo.','重做。','reject',3),
          ('restore','Put it back.','撤销上一步。','undo',0),
          ('two_clauses',f'Move the {s} tile up one square and move it down two.',f'把{c}的块上移一格然后下移两格。','reject',0),
          ('unfinished',f'Could you move the {s} tile up by one square?',f'能让{c}的方块上移一格吗？','reject',0),
          ('tie',f'Move the {s} tile up one cell.',f'请把{c}的积木上移一格。','stage',0),
          ('drop','Never mind.','取消刚才的提议。','cancel',0)]
        yield b,[(tag,en,zh,op,target(d))for tag,en,zh,op,d in rows]
def evaluate(app,model,gates):
    totals={};form=Counter();events={};decisions={};frames={}
    for lang in ('en','zh'):
        c=Counter();compare={k:Counter()for k in ('weights','logic','no_negation','no_referent','reset','erase')}
        stream=hashlib.sha256();pictures=hashlib.sha256()
        for b,rows in cases():
            host=Interaction(app,model,gates,b)
            n=0
            for tag,en,zh,expected,goal in rows:
                text=zh if lang=='zh'else en
                v,bits=host.propose(text)
                for arm,w in compare.items():
                    arg=gates.read(bits,arm)
                    w.update(n=1,agree=arg==expected,false_positive=arg!='reject'and expected=='reject',
                             false_negative=arg=='reject'and expected!='reject',wrong_action=arg!=expected and arg!='reject'and expected!='reject')
                prev=host.v['board'];rev=host.v['rev']
                action=host.step(text)
                actual=host.v['board']
                if action in ('reject','stage','replace','cancel'):
                    assert actual==prev and rev==host.v['rev']
                if action in ('commit','undo','redo'):
                    assert host.v['rev']==rev+1
                exact=action==expected;match=agrees(actual,goal)
                if not exact or not match:form[tag]+=1
                n+=int(exact and match)
                c.update(turns=1,decision=exact,full_board=match,both=exact and match,expected_stop=expected=='reject',
                         expected_action=expected!='reject',refusal=action=='reject')
                if action!='reject':c[action]+=1
                stream.update(enc([action,host.v['rev'],host.v['ticket'],host.held]))
                pictures.update(enc(actual))
                for arm in ('weights','logic'):assert gates.read(bits,arm)==action
            c.update(scenes=1,complete=n==len(rows),mouse_presses=host.v['mouse'][0],clicks=sum(host.v['clicked'].values()))
        totals[lang]=c;events[lang]=compare;decisions[lang]=stream.hexdigest();frames[lang]=pictures.hexdigest()
    return dict(results=totals,teacher_forced_gate=events,by_failure=form,sequence_digests=decisions,board_digests=frames)

def retained(app,model,gates):
    out=Counter()
    for b,texts,goal in scenes():
        h=Interaction(app,model,gates,b)
        cases_ok=0
        for i,t in enumerate(texts):
            state=h.step(t);out['n']+=1
            if state=='stage'and h.step('Apply.')=='commit':
                out['moves']+=1
                ok=agrees(h.v['board'],goal[i]);cases_ok+=int(ok);out['correct']+=int(ok)
        out['both']+=cases_ok==2
    b,t,_=next(scenes())
    h=Interaction(app,model,gates,b)
    neg='Do not '+t[0].lower()
    out['old_negation_prevented']=int(h.step(neg)=='reject'and not h.draft and not h.v['mouse'][0])
    return out

def probes(gates):
    known=[[-120,0],[0,35],[120,-80]]
    neg=[('Do not move the leftmost block two spaces up.','不要把最左边的方块向上移两格。'),
         ('Move the leftmost block two spaces up?','把最左边的方块上移两格吗？'),
         ('If you like, move the leftmost block two spaces up.','如果可以就把最左边的方块上移两格。'),
         ('Move the leftmost block two spaces up, not down.','把最左边的方块上移两格，不要往下。'),
         ('Move the leftmost and the rightmost blocks up by two.','把最左和最右两个方块都上移两格。')]
    pos=[('Move the leftmost block two spaces up.','请把最左边的方块上移两格。'),
         ('Nudge the far left cube up by 2 cells.','帮我把最靠左的积木往上挪2格。'),
         ('Please shift the leftmost tile upward two squares.','把最左边的块向上推二格。'),
         ('Slide the square on the far left up two steps.','让最左侧的方块上移两格。'),
         ('Could you move that tile on the left up a couple of spots?','能不能把左边那一块向上挪两个格子？'),
         ('Bring the westernmost piece two notches north.','最西边那块，往北两格。'),
         ('The leftmost tile should go up twice.','最左边的积木应该往上挪两格。')]
    out={}
    for k in range(2):
        c=Counter()
        for idx,texts in enumerate(pos+neg):
            v=parse(texts[k])
            view={'board':known,'enabled':dict(commit=False,undo=False,redo=False)}
            q=gates.read(features(v,view))
            c.update(positive=idx<len(pos),negative=idx>=len(pos),positive_stage=idx<len(pos)and q=='stage',
                     negative_stage=idx>=len(pos)and q!='reject')
        view['board']=[[-120,0],[-120,50],[4,-50]]
        bits=features(parse(pos[0][k]),view)
        c['tie_rejected']=gates.read(bits)=='reject'
        c['tie_without_uniqueness']=gates.read(bits,'no_referent')=='stage'
        out[['en','zh'][k]]=c
    return out
def main(blocks,hcsn,regression):
    t=time.perf_counter()
    g=Heads(blocks,hcsn);m=Processor(blocks,hcsn)
    with tempfile.TemporaryDirectory(prefix='tile-bilingual-')as d:
        a=Desktop(d)
        try:
            out=evaluate(a,m,g);out['phrases']=probes(g);out['gates']=g.evidence
            if regression:out['retained']=retained(a,m,g)
            out['reads']=a.reads;out['stream']=a.traces.hexdigest()
        finally:a.close()
    out['wall_ms']=round((time.perf_counter()-t)*1e3)
    out['artifacts']={k:sha((HERE/k).read_bytes())for k in ('tile_language.py','tile_bilingual.py','tile_app.py','tile_runner.py','tile_gate.py')}
    return out
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2]),True),sort_keys=True,indent=1))
