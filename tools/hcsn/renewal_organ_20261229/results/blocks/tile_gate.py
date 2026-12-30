"""Closed comparison only: explicit five-field commands, pixel feedback and bounded rounding.
No command is granted real-world authority by this checker.
"""
from pathlib import Path
import sys,json,tempfile,math,hashlib,os,base64
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tile_runner import Desktop,Processor,enc,sha,scenes,agrees,point

DIR={'up':(0,1),'down':(0,-1),'right':(1,0),'left':(-1,0)}
RANK={'topmost':(0,1),'bottommost':(0,-1),'leftmost':(-1,0),'rightmost':(1,0)}
COUNTS={'one':1,'two':2,'three':3,'four':4}
def certify(view,stamp,text,proposal):
    if (view['rev'],view['visible'])!=stamp:return 'old',None
    if proposal is None:return 'empty',None
    if proposal.get('text')!=text:return 'changed',None
    if not text.isascii()or not text.endswith('.'):return 'ambiguous',None
    t=text.lower()[:-1].split()
    if len(t)!=7 or t[0:2]!=['move','the']or t[3]!='block':return 'ambiguous',None
    n=COUNTS.get(t[4])
    if not n or t[5]!=('space'if n==1 else'spaces')or t[2]not in RANK or t[-1]not in DIR:return 'ambiguous',None
    b=view['board'];a,c=RANK[t[2]]
    seq=[x*a+z*c for x,z in b]
    if seq.count(max(seq))!=1:return 'tie',None
    i=seq.index(max(seq));x,z=b[i]
    if proposal['src']!=point(x,z):return 'reference',None
    u,v=DIR[t[-1]];goal=point(x+39*n*u,z+39*n*v)
    q=proposal['dst']
    if max(abs(j-k)for j,k in zip(goal,q))>1:return 'distance',None
    # Quantized statement is a constraint, not a second proposal. At most one integer code
    # of correction is permitted on either axis; never rewrite a missing proposal.
    for _,dx,dy in sorted((dx*dx+dy*dy,dx,dy)for dx in(-1,0,1)for dy in(-1,0,1)):
        t=[q[0]+dx,q[1]+dy]
        if max(abs(j-k)for j,k in zip(goal,t))>1:continue
        r,s=t[0]-246,246-t[1]
        if max(abs(r),abs(s))>205:continue
        if all(j==i or max(abs(r-x),abs(s-z))>=39 for j,(x,z)in enumerate(b)):
            return ('adjusted'if dx or dy else'exact'),dict(proposal,dst=t)
    return 'conflict',None

def replay(app,model,arm):
    c=Counter();stream=hashlib.sha256()
    for board,texts,gold in scenes():
        v=app.send('init',points=board);start=v
        assert v['board']==board
        ok=0;committed=[]
        for k,cmd in enumerate(texts):
            seen=start if arm=='cached'else v
            initial=(seen['rev'],seen['visible'])
            proposal=model.predict(seen['board'],cmd,arm)
            reason,move=certify(v,initial,cmd,proposal)
            c.update(n=1);c[reason]+=1;stream.update(enc([reason,move]))
            if move is None:c['refused']+=1;continue
            old=v['board'];rev=v['rev']
            stage=app.send('drag',rev=rev,**move)
            assert stage['tag']=='staged'and stage['board']==old
            v=app.send('commit',rev=rev,ticket=stage['ticket'])
            assert v['tag']=='clicked'and v['rev']==rev+1
            new_ok=agrees(v['board'],gold[k])
            c.update(committed=1,correct=int(new_ok));ok+=new_ok
            committed.append((old,v['board']))
        c['both']+=int(ok==len(texts));c['scenes']+=1
        for old,_ in reversed(committed):
            v=app.send('undo',rev=v['rev']);assert v['board']==old;c['undo']+=1
        for _,new in committed:
            v=app.send('redo',rev=v['rev']);assert v['board']==new;c['redo']+=1
    return dict(c,identity=stream.hexdigest())

def adversarial(app,model):
    b,texts,_=next(scenes())
    v=app.send('init',points=b);stamp=v['rev'],v['visible'];s=texts[0]
    a=model.predict(v['board'],s,'current')
    controls={
     'negation':'Do not '+s.lower(),
     'question':s.replace('.','?'),
     'two_requests':s+' '+texts[1],
     'rollback':s+' Wait, cancel.',
     'exception':s+' Unless the answer changed.',
     'conditional':'If ready, '+s.lower(),
     'quantity':s.replace('four','ten'),
     'language':'请把左边的块向上移动四格。',
     'statement':'The leftmost block moves four spaces up.',
     'similar_supported':'Move the leftmost cube four spaces up.'}
    reasons={}
    def require(k,vv,request,a):
        reason,accepted=certify(vv,stamp,request,a)
        assert accepted is None
        reasons[k]=reason
    for k,s2 in controls.items():
        p=model.predict(v['board'],s2,'current')
        require(k,v,s2,p)
    require('wrong_source',v,s,dict(a,src=[13,17]))
    require('wrong_destination',v,s,dict(a,dst=[40,40]))
    require('modified_text',v,s,dict(a,text=texts[1]))
    require('no_proposal',v,s,None)
    require('different_revision',dict(v,rev=v['rev']+1),s,a)
    require('different_frame',dict(v,visible=''),s,a)
    tied=app.send('init',points=[[-100,24],[-100,-50],[100,24]])
    reason,accepted=certify(tied,(tied['rev'],tied['visible']),s,model.predict(tied['board'],s,'current'))
    assert accepted is None and reason=='tie';reasons['tied_extreme']=reason
    assert not any(tied['clicked'].values())
    return reasons

def independent_bound():
    # Evaluate each 1-pixel endpoint tolerance box against actual static tile footprints.
    # Enumerate alternatives for the intended tile, with every other tile stationary.
    c=Counter()
    for board,texts,gold in scenes():
        initial=board;scene_ok=True
        for k,new in enumerate(gold):
            changes=[i for i,(x,y)in enumerate(zip(initial,new))if x!=y]
            assert len(changes)==1
            i=changes[0];p=new[i]
            valid=0
            for dx in (-1,0,1):
                for dz in (-1,0,1):
                    a,b=p[0]+dx,p[1]+dz
                    ok=True
                    for j,(u,v)in enumerate(new):
                        if j==i:continue
                        # Test positive-area rectangle intersection via interval endpoints.
                        if max(a-19,u-19)<min(a+20,u+20)and max(b-19,v-19)<min(b+20,v+20):ok=False
                    if ok and max(abs(a),abs(b))<=205:valid+=1
            c['steps']+=1;c['feasible']+=valid>0;scene_ok&=valid>0;initial=new
        c['both']+=scene_ok
    return dict(c)

def main(blocks,hcsn):
    proc=Processor(blocks,hcsn);out={}
    with tempfile.TemporaryDirectory(prefix='tile-check-')as home:
        app=Desktop(home)
        try:
            for arm in ('current','cached','erase','host'):out[arm]=replay(app,proc,arm)
            out['negative']=adversarial(app,proc)
            out['reads']=app.reads;out['stream']=app.traces.hexdigest()
        finally:app.close()
    assert out['current']==out['host']
    out['upper_bound']=independent_bound()
    out['sha256']={p.name:sha(p.read_bytes())for p in [Path(__file__),HERE/'tile_app.py',HERE/'tile_runner.py']}
    return out
if __name__=='__main__':print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
