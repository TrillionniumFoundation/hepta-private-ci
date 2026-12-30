"""Constructed transfer task with a separate, explicitly programmed sensor head."""
from hashlib import sha256
import json
from random import Random

import numpy as np
from lineage import HERE,Family,require
from verify import panel,project
from reference import reference

SIZE=9
DX=(0,1,0,-1)
DY=(-1,0,1,0)
ACTIONS=('I_WALK','I_RUN','I_LOOK','I_JUMP','I_TURN_LEFT','I_TURN_RIGHT')

# Inputs 0..5 one-hot movement, 6 front marker, 7/8 free targets, 9 old latch.
# Unit weights with positive half-unit margin for conjunction. Readout columns
# are signed heading change, nonnegative distance and sticky latch drive.
GROUPS=((4,),(5,),(2,6),(0,7),(1,7),(1,7,8),(3,8),(9,))
READOUT=((-1,0,0),(1,0,0),(0,0,1),(0,1,0),(0,1,0),(0,1,0),(0,2,0),(0,0,1))


def weights():
    matrix=np.zeros((10,len(GROUPS)),np.int16)
    for i,channels in enumerate(GROUPS):
        matrix[list(channels),i]=2
    bias=1-matrix.sum(axis=0,dtype=np.int16)
    return matrix,bias,np.array(READOUT,np.int16)


def board(seed,heading,visible,plain=False):
    rng=Random(seed)
    walls=set()
    doors=set()
    marks=set()
    for x in range(SIZE):
        for y in range(SIZE):
            if (x,y)==(4,4) or plain:
                continue
            v=rng.random()
            if v<.18:
                walls.add((x,y))
            elif v<.34:
                doors.add((x,y))
            if rng.random()<.12:
                marks.add((x,y))
    ahead=(4+DX[heading],4+DY[heading])
    walls.discard(ahead)
    doors.add(ahead)
    (marks.add if visible else marks.discard)(ahead)
    return walls,doors,marks,heading


def scalar(words,scene):
    """Independent sequential oracle over official action tokens."""
    walls,doors,markers,h=scene
    x=y=4
    free=False
    for w in words:
        if w=='I_TURN_LEFT':
            h=(h-1)%4
        elif w=='I_TURN_RIGHT':
            h=(h+1)%4
        elif w=='I_LOOK':
            if (x+DX[h],y+DY[h]) in markers:
                free=True
        else:
            distance=2 if w=='I_JUMP' else 1
            for _ in range(2 if w=='I_RUN' else 1):
                target=(x+distance*DX[h],y+distance*DY[h])
                if (min(target)<0 or max(target)>=SIZE or target in walls
                        or (not free and target in doors)):
                    break
                x,y=target
    return x,y,h,int(free)


def tokenize(rows):
    code={name:i for i,name in enumerate(ACTIONS)}
    tape=np.full((len(rows),max(map(len,rows))),6,np.int8)
    for k,row in enumerate(rows):
        tape[k,:len(row)]=[code[x] for x in row]
    return tape


def execute(tape,scene,mode='full'):
    """No target states enter this decoder. Padded commands are no-ops."""
    walls,doors,markers,heading=scene
    pad=2
    kinds=np.full((SIZE+4,SIZE+4),2,np.int8)
    kinds[pad:-pad,pad:-pad]=0
    signs=np.zeros_like(kinds)
    if mode!='empty':
        for x,y in doors:
            kinds[y+pad,x+pad]=1
        for x,y in walls:
            kinds[y+pad,x+pad]=2
        if mode!='blind':
            for x,y in markers:
                signs[y+pad,x+pad]=1
    matrix,bias,output=weights()
    hot=np.eye(7,dtype=np.int16)[:,:6]
    turns=np.array([[0,-1],[1,0],[0,1],[-1,0]],np.int16)
    state=np.tile(np.array([4,4,heading,0],np.int16),(len(tape),1))
    for events in tape.T:
        active=np.flatnonzero(events!=6)
        x,y,h,latch=state[active].T
        dx,dy=turns[h].T
        if mode=='forget':
            latch=np.zeros_like(latch)
        near=kinds[y+dy+pad,x+dx+pad]
        far=kinds[y+2*dy+pad,x+2*dx+pad]
        sensed=signs[y+dy+pad,x+dx+pad]
        drive=np.column_stack((hot[events[active]],sensed,near<=latch,far<=latch,latch))
        hidden=(drive@matrix+bias)>0
        turn,step,updated=(hidden@output).T
        state[active]=np.column_stack((x+step*dx,y+step*dy,(h+turn)%4,updated>0))
    require(state[:,:2].min()>=0 and state[:,:2].max()<SIZE)
    return state


def measure(out,y):
    return dict(state=int((out==y).all(axis=1).sum()),position=int((out[:,:2]==y[:,:2]).all(axis=1).sum()))


def pair_test(repair):
    # Prepend the rotation required to face north, east, south or west.
    texts=('look and walk','look and walk twice','look and walk thrice',
           'look and run','walk after look','run after look')
    rotations=(('',0),('turn left and ',-1),('turn right and ',1),('turn opposite left and ',2))
    env=Family('paired-world')
    total=changed=success=blind=0
    for start in range(4):
        for prefix,delta in rotations:
            # Retain the original failed ordering control. For a left fold, X and Y after Z
            # means Z, X, Y. To execute X, Z, Y for an after-expression Y after Z, use
            # (Y after Z) after X. Never change the frozen language parser.
            requests=[t+' after '+prefix[:-5] if repair and prefix and ' after ' in t else prefix+t
                      for t in texts]
            replies,_=env.run(requests)
            words=env.receive(replies,requests)
            reference_words=list(map(reference,requests))
            require(words==tuple(reference_words))
            tape=tokenize(words)
            target=[]
            for marker in (False,True):
                w,d,m,_=board(0,(start+delta)%4,marker,True)
                scene=(w,d,m,start)
                y=np.array([scalar(x,scene) for x in reference_words],np.int16)
                target.append(y)
                success+=measure(execute(tape,scene),y)['position']
                blind+=measure(execute(tape,scene,'blind'),y)['position']
            total+=len(texts)
            changed+=int((target[0][:,:2]!=target[1][:,:2]).any(axis=1).sum())
    if repair:
        require(changed==total and success==2*total and blind==total)
    return dict(pairs=total,different_position=changed,resolved=success,
                sensor_hidden=blind,position_bound_without_marker=2*total-changed)


def run():
    report=(HERE/'RESULTS.json').read_bytes()
    require(sha256(report).hexdigest()=='4e97b04aa2ba74e3217a02d4167a760704cc511de48ef728d037a31294761db3')
    text,original=panel()
    env=Family('world')
    initial=env.head()
    base,_=env.run(text)
    trajectory=tokenize(env.receive(base,text))
    branch=env.fork(initial.revision,'jump','look')
    env.publish(initial,branch)
    edited,_=env.run(text)
    changed=tokenize(env.receive(edited,text))
    expected=project(original,{'I_JUMP':'I_LOOK'})
    moves=np.array([a!=b for a,b in zip(original,expected)])
    require(moves.sum()==7706)
    results=[]
    audit=sha256()
    for i,h in enumerate((1,2,3)):
        for visible in (False,True):
            scene=board(99123+i,h,visible)
            truth=np.array([scalar(s,scene) for s in original],np.int16)
            after=np.array([scalar(s,scene) for s in expected],np.int16)
            observed={mode:measure(execute(trajectory,scene,mode),truth)
                      for mode in ('full','blind','forget','empty')}
            new=execute(changed,scene)
            observed['edited']=measure(new,after)
            observed['edited_vs_original']=measure(new,truth)
            require(observed['full']['state']==observed['edited']['state']==len(text))
            require(np.array_equal(new[~moves],truth[~moves]))
            audit.update(truth.astype('<i2').tobytes()+after.astype('<i2').tobytes())
            results.append(dict(pair=i,front_marker=visible,measurements=observed))
    totals={mode:{metric:sum(row['measurements'][mode][metric] for row in results)
                  for metric in ('state','position')} for mode in results[0]['measurements']}
    return dict(schema='hepta.composition-cache.transfer.v1',authority='DENY_ALL',external_actions=0,
           synthetic_only=True,n_per_map=len(text),maps=results,totals=totals,initial_ordering=pair_test(False),paired=pair_test(True),
           edited_language_rows_per_map=int(moves.sum()),oracle_sha256=audit.hexdigest(),
           weights_sha256=sha256(b''.join(a.astype('<i2').tobytes() for a in weights())).hexdigest(),
           source_sha256={n:sha256((HERE/n).read_bytes()).hexdigest()
                          for n in ('grid.py','TRANSFER_ZH.md','RESULTS.json','lineage.py')})


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
