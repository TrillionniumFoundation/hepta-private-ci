"""Cue extraction, direct integer readout writes and fixed synthetic conformance suite."""
from pathlib import Path
import json,sys
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from life_capture import E,L,capture,setup,digest,dot
from life_law import permits,search
NEG=set("no not never neither nor without hardly isn't doesn't cannot can't don't didn't wasn't won't".split())
ENDED=set("disappears disappear vanishes vanish destroyed removed consumed dies die".split())
STAY=set("stays stay remains remain sits sit rests rest".split())
class Edited:
    def __init__(self,ctx,solution):
        self.ctx=ctx
        life=ctx[0]
        self.sol=solution
        self.codes=solution['code']
        self.side=[]
        self.notes={}
        names=('closure','continuity','departure') if len(solution['E'])==3 else ('close_or_move','stay_or_move')
        names=names+tuple('unused'+str(i)for i in range(len(names),12))
        for h in ('E','L'):
            weights=solution[h]+(0,)*(12-len(solution[h]))
            raw=life.frozen(weights,names)
            rows=[]
            for dep in (24,30,38):
                values,check=life.compile_gate(raw,dep)
                assert all(int(values[x])==dot(weights,x) for x in range(4096))
                rows.append(check)
            self.notes[h]=dict(weights=weights,sha=digest(raw),checks=rows)
            self.side.append(values)
    def update(self,e,l,v,tag):
        x=self.codes.get(tag,0)
        ve=int(self.ctx[-1][0][e])+int(self.side[0][2048+x])
        vl=int(self.ctx[-1][1][l])+int(self.side[1][2048+x])if l else None
        if tag:
            assert permits('E',tag,e)
            if l:assert permits('L',tag,l)
        else:
            assert ve==dot(E,e) and (l is None or vl==dot(L,l))
        y='-'if ve<0 else v if vl and vl>0 else '?'
        assert ve%2 and (vl is None or vl%2)
        if tag:assert y=={'D':'-','R':v,'M':'?'}[tag]
        return y

def signals(ctx,row,items):
    """Small deterministic detector, not a semantic oracle. No state label is supplied."""
    life=ctx[0]
    result=[]
    lines=row['sentence_texts']
    words=[set(),*(set(life.tokens(line)) for line in lines)]
    for group in items:
        last=None
        previous=-999
        tags=[]
        for t,(e,l,v,old,item) in enumerate(group):
            tag=''
            deny=bool(NEG & words[t])
            fresh=t-previous<=2 and last is not None
            if item and not item[0] and item[3] and not deny and ENDED & words[t]:
                tag='D'
            elif fresh and item and item[7] and not item[1] and not item[3] and not item[4] and not deny:
                tag='M'
            elif fresh and not deny and v==last and (not item or (
                     not item[1] and not item[3] and not item[4] and not item[7] and STAY & words[t])):
                tag='R'
            if item:
                # Avoid carrying a stale anchor after motion, ambiguous references or conversion.
                if not item[0] and item[1] and not item[3] and not item[4] and not deny:
                    last=item[1]
                    previous=t
                elif tag!='R' or not item[0]:
                    last=None
            tags.append(tag)
        result.append(tags)
    return result

def apply(ctx,row,editor,retro=False):
    observations=capture(ctx,row,retro)
    flags=signals(ctx,row,observations)
    return [[editor.update(e,l,v,z)for (e,l,v,y,item),z in zip(g,f,strict=True)]
            for g,f in zip(observations,flags,strict=True)]

def synthetic(ctx,edits):
    out=Counter()
    examples={}
    for who in ('Copper','Ticket','Parcel','Marble'):
        for room in ('pad','drawer','shelf','box','cart'):
            a=f'{who} is in the {room}.'
            filler='The bell rings.'
            dest='drawer'if room=='box'else'box'
            cases=[
                ('end',[f'{who} disappears.'],1,'-'),
                ('denied',[f'{who} does not disappear.'],1,'?'),
                ('end_again',[a,f'{who} disappears.'],2,'-'),
                ('end_future',[a,f'{who} disappears.',f'{who} moves from the {dest} into the {room}.'],2,'-'),
                ('retain',[a,'It stays.'],2,room),
                ('go',[a,'It moves.'],2,'?'),
                ('depart',[a,f'It moves from the {room}.'],2,'?'),
                ('wait1',[a,filler],2,room),
                ('wait2',[a,filler,filler],3,room),
                ('late',[filler,a,filler],3,room),
                ('name_stay',[a,f'{who} stays.'],2,room),
                ('name_move',[a,f'{who} moves.'],2,'?'),
                ('explicit',[a],1,room),
                ('other_room',[a,f'It moves to the {dest}.'],2,dest),
                ('noop',[filler],1,'-'),
            ]
            for retro in (False,True):
                for case,lines,t,target in cases:
                    row=dict(sentence_texts=lines,participants=[who.casefold()])
                    obs=capture(ctx,row,retro)
                    cues=signals(ctx,row,obs)
                    e,l,v,old,item=obs[0][t]
                    tag=cues[0][t]
                    choices=[x.update(e,l,v,tag) for x in edits]
                    assert choices[0]==choices[1]
                    out['total']+=1
                    out['old_hit']+=old==target
                    out['new_hit']+=choices[0]==target
                    out['gain']+=old!=target and choices[0]==target
                    out['loss']+=old==target and choices[0]!=target
                    out['cue_'+(tag or 'normal')]+=1
                    if who=='Copper'and room=='pad':
                        key=('retro_'if retro else'forward_')+case
                        examples[key]=dict(e=e,l=l,proposal=v,old=old,tag=tag,chosen=choices[0],target=target)
    for mode in ('retro_','forward_'):
        for a,b in (('retain','go'),('end','denied')):
            left,right=examples[mode+a],examples[mode+b]
            assert all(left[k]==right[k]for k in ('e','l','proposal','old'))
            assert left['target']!=right['target']
    # Unrecoverable upstream candidate on a negated disappearance despite the correct prior.
    row=dict(sentence_texts=['Copper is in the pad.','Copper does not disappear.'],participants=['copper'])
    e,l,v,old,item=capture(ctx,row,False)[0][-1]
    assert v=='?'and l is None
    unreachable=dict(e=e,l=l,proposal=v,old=old,required='pad',refuse=True)
    return dict(counts=out,examples=examples,unrepresentable=unreachable)
def test(root):
    proof=search()
    ctx=setup(root)
    edits=[Edited(ctx,proof[k])for k in ('chosen','one_hot')]
    tests=synthetic(ctx,edits)
    return dict(sources={k:digest((HERE/k).read_bytes())for k in ('life_capture.py','life_law.py','life_edit.py')},
                gates=[x.notes for x in edits],tests=tests,
                proof=digest((json.dumps(proof,sort_keys=True,separators=(',',':'))+'\n').encode()))
if __name__=='__main__':print(json.dumps(test(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
