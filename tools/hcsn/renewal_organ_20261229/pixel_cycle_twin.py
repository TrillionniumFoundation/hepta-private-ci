"""Post-freeze identifiability challenge using two exactly equal pixel streams.
The optional preview arm sees a TRUSTED extra callback at the synthetic app only.
"""
import os
import json
import sqlite3
from hashlib import sha256
from random import Random
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import pixel_cycle_app as a

m=a.model
SEED=194853


def read_role(con,t,role):
    return tuple(i[0] for i in con.execute('SELECT output FROM clicks WHERE t=? AND role=? ORDER BY id',(t,role)))


def trial(panel,engine,t,seq,cue,board,question,target,swapped):
    panel.trial=t
    reader=m.Reader(engine)
    stream=sha256()
    panel.arrange(board)
    for i in seq:
        panel.select(i,'demo')
        frame=panel.image()
        stream.update(frame.tobytes())
        reader.see(frame)
    for _ in range(4):
        frame=panel.image(True)
        stream.update(frame.tobytes())
        reader.see(frame)
    q=question.copy()
    wrong=next(k for k in range(1,8) if k not in (target,cue))
    if swapped:
        q[target],q[wrong]=q[wrong],q[target]
    panel.arrange(q)
    panel.select(cue,'cue')
    if swapped:
        panel.keys[target].face=wrong
        panel.keys[wrong].face=target
    frame=panel.image()
    stream.update(frame.tobytes())
    preds,anchor=reader.decide(frame)
    # Only the pixels feed the state and selected point. Stage on a separate
    # inert event label. No true sequence, target or flag enters the gate.
    pos=preds['hia']
    proposal=m.successor(engine,reader.state,anchor)
    panel.act_xy('raw',pos)
    panel.act_xy('preview',pos)
    preview=read_role(panel.log,t,'preview')
    if proposal is not None and preview==(proposal,):
        panel.act_xy('checked',pos)
    demo=read_role(panel.log,t,'demo')
    a.check(demo==tuple(seq) and read_role(panel.log,t,'cue')==(cue,),'demo')
    label=demo[(demo.index(cue)+1)%4]
    a.check(label==target,'expected action')
    raw=read_role(panel.log,t,'raw')
    checked=read_role(panel.log,t,'checked')
    a.check(len(raw)==1 and preview==raw and len(checked)<=1,'callback counts')
    return stream.hexdigest(),preds,proposal,raw,checked,label


def run():
    app=a.QApplication.instance() or a.QApplication(['twins-offscreen'])
    a.check(app.platformName()=='offscreen','offscreen only')
    con=sqlite3.connect(':memory:')
    a.configure_db(con)
    engine=a.h.CarryNative()
    rng=Random(SEED)
    count=Counter()
    digest=sha256()
    t=0
    for style in (0,1):
        for hue in a.TEST:
            panel=a.Panel(style,hue,con)
            for slot in range(4):
                cue=rng.randrange(1,8)
                for target in range(1,8):
                    if target==cue:
                        continue
                    seq=a.order(cue,target,slot,rng)
                    board=a.layout(rng,style)
                    q=a.layout(rng,style)
                    pair=[]
                    for swapped in (False,True):
                        t+=1
                        row=trial(panel,engine,t,seq,cue,board,q,target,swapped)
                        pair.append(row)
                        digest.update(json.dumps(row,separators=(',',':'),sort_keys=True).encode())
                        stream,preds,proposal,raw,checked,label=row
                        key='swapped' if swapped else 'normal'
                        for arm,output in (('raw',raw),('checked',checked)):
                            status='abstain' if not output else 'correct' if output==(label,) else 'wrong'
                            count[arm+'_'+key+'_'+status]+=1
                    left,right=pair
                    a.check(left[:3]==right[:3] and left[5]==right[5],'pixel or behavior mismatch')
                    a.check(left[3]!=right[3],'same callback')
                    count['identical_pairs']+=1
            panel.close()
    con.close()
    print(json.dumps(dict(seed=SEED,trials=t,counts=dict(count),weights=m.PIN,
                          digest=digest.hexdigest(),h_calls=engine.calls,
                          source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          extra_channel='trusted inert preview callback, static handler from preview to checked',
                          qt=app.platformName()),indent=2,sort_keys=True))


if __name__=='__main__':
    with TemporaryDirectory(dir=Path(__file__).parent.resolve()) as home:
        os.environ['XDG_RUNTIME_DIR']=home
        run()
