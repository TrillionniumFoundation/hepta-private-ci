"""Self-contained Qt pixel/action trial. Only the private off-screen panel is targeted."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
os.environ['QT_SCALE_FACTOR']='1'
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR']='0'
from PyQt5.QtCore import Qt,QPoint,QRectF,QPointF
from PyQt5.QtWidgets import QApplication,QWidget,QAbstractButton
from PyQt5.QtGui import QPainter,QColor,QPolygonF,QImage
from PyQt5.QtTest import QTest
import argparse
from pathlib import Path
from hashlib import sha256
from random import Random
from tempfile import TemporaryDirectory
from collections import Counter,defaultdict
import sqlite3
import json
import numpy as np
import pixel_cycle as model
import hia_q38 as h

HERE=Path(__file__).resolve().parent
METHODS=model.METHODS
NAMES=('play','pause','stop','plus','minus','previous','next')
GAPS=(0,1,2,4,8)
PILOT=(212,)
TEST=(32,137,306)
COUNTER=('hidden_demo','double_cue','duplicate_face','swapped_binding','missing_mark')
SEEDS={'pilot':17289,'heldout':937143,'challenge':45123}


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def style_colors(theme,hue):
    params=(((48,213),(12,253),(220,72),(239,101),(115,161)),
            ((100,29),(115,83),(48,250),(214,255),(85,157)))[theme]
    return tuple(QColor.fromHsv(hue,s,v) for s,v in params)


def glyph(p,label):
    def rect(x,y,a,b):
        p.drawRect(QRectF(x,y,a,b))
    def triangle(a,b,c):
        p.drawPolygon(QPolygonF([QPointF(*q) for q in (a,b,c)]))
    if label==1:
        triangle((-.72,-.92),(.81,0),(-.72,.92))
    elif label==2:
        rect(-.62,-.86,.38,1.72)
        rect(.24,-.86,.38,1.72)
    elif label==3:
        p.drawRoundedRect(QRectF(-.88,-.88,1.76,1.76),.15,.15)
    elif label in (4,5):
        rect(-.94,-.16,1.88,.32)
        if label==4:
            rect(-.16,-.94,.32,1.88)
    elif label in (6,7):
        if label==6:
            p.scale(-1,1)
        triangle((-.86,-.80),(.20,0),(-.86,.80))
        rect(.56,-.86,.30,1.72)


class Key(QAbstractButton):
    def __init__(self,panel,i):
        super().__init__(panel)
        self.panel=panel
        self.semantics=self.face=i
        self.setFocusPolicy(Qt.NoFocus)
        self.clicked.connect(lambda checked=False: panel.clicked(i))

    def paintEvent(self,event):
        base,face,ink,ring,edge=self.panel.colors
        w,d=self.width(),self.height()
        m=min(w,d)
        marked=self.semantics in self.panel.active
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        def fill(inset,color):
            p.setBrush(color)
            area=QRectF(inset,inset,w-2*inset,d-2*inset)
            if self.panel.theme==0:
                p.drawRoundedRect(area,m*.13,m*.13)
            else:
                p.drawEllipse(area)
        fill(.3,ring if marked else edge)
        fill(m*(.118 if marked else .024),face)
        p.translate(w/2,d/2)
        p.scale(.295*m,.295*m)
        p.setBrush(ink)
        glyph(p,self.face)
        p.end()


class Cover(QWidget):
    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),self.parent().colors[0])
        p.end()


class Panel(QWidget):
    def __init__(self,theme,hue,record):
        super().__init__()
        self.theme=theme
        self.colors=style_colors(theme,hue)
        self.setFixedSize(*((432,324),(256,432))[theme])
        self.active=set()
        self.keys={i:Key(self,i) for i in range(1,8)}
        self.cover=Cover(self)
        self.cover.setGeometry(self.rect())
        self.cover.hide()
        self.log=record
        self.phase='demo'
        self.trial=0
        self.show()

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),self.colors[0])
        p.end()

    def arrange(self,layout):
        self.cover.hide()
        self.active.clear()
        for i,box in layout.items():
            q=self.keys[i]
            q.face=q.semantics
            q.setGeometry(*box)
            q.update()

    def clicked(self,i):
        if self.phase in ('demo','cue'):
            self.active={i}
            for k in self.keys.values():
                k.update()
        self.log.execute('INSERT INTO clicks(t,role,output) VALUES(?,?,?)',(self.trial,self.phase,i))

    def select(self,i,source):
        self.phase=source
        QTest.mouseClick(self.keys[i],Qt.LeftButton)

    def act_xy(self,method,xy):
        self.phase=method
        if xy is None:
            return
        point=QPoint(*xy)
        key=self.childAt(point)
        check(isinstance(key,Key) and key.parent() is self,'predicted point not on a local control')
        QTest.mouseClick(key,Qt.LeftButton,Qt.NoModifier,key.mapFrom(self,point))

    def image(self,occluded=False):
        self.cover.setVisible(occluded)
        if occluded:
            self.cover.raise_()
        QApplication.processEvents()
        img=self.grab().toImage().convertToFormat(QImage.Format_RGB888)
        w,v=img.width(),img.height()
        check((w,v)==(self.width(),self.height()),'unexpected DPR')
        data=img.bits()
        data.setsize(img.byteCount())
        return np.frombuffer(data,np.uint8).reshape(v,img.bytesPerLine())[:,:w*3].reshape(v,w,3).copy()


def layout(rng,theme):
    cols=3 if not theme else 2
    dx=144 if not theme else 128
    cells=list(range((3 if not theme else 4)*cols))
    rng.shuffle(cells)
    out={}
    for i,cell in enumerate(cells[:7],1):
        d=rng.randint(70,94)
        w=round(d*rng.uniform(1.08,1.35)) if not theme else d
        x=(cell%cols)*dx+(dx-w)//2+rng.randint(-5,5)
        y=(cell//cols)*108+(108-d)//2+rng.randint(-4,4)
        out[i]=x,y,w,d
    return out


def suite(mode):
    rng=Random(SEEDS[mode])
    hues=TEST if mode=='heldout' else PILOT
    for style in range(2):
        for hue in hues:
            for case in (COUNTER if mode=='challenge' else ('normal',)):
                for gap in ((4,) if case!='normal' else GAPS):
                    for index in (range(4) if mode=='heldout' else (0,3)):
                        cue=rng.randrange(1,8)
                        tail=[i for i in range(1,8) if i!=cue]
                        rng.shuffle(tail)
                        board=layout(rng,style)
                        question=layout(rng,style)
                        yield style,hue,case,gap,index,cue,tail,board,question


def order(cue,target,position,rng):
    other=rng.sample([k for k in range(1,8) if k not in (cue,target)],2)
    seq=[cue,target]+other
    return seq[-position:]+seq[:-position] if position else seq


def configure_db(conn):
    conn.executescript('''
      CREATE TABLE trials(t INTEGER PRIMARY KEY,grp INTEGER,style INTEGER,hue INTEGER,
                          kind TEXT,gap INTEGER,pos INTEGER,anchor INTEGER,target INTEGER,
                          qhash TEXT,perception_ok INTEGER);
      CREATE TABLE clicks(id INTEGER PRIMARY KEY,t INTEGER NOT NULL,role TEXT NOT NULL,output INTEGER);
      CREATE TABLE predictions(t INTEGER,role TEXT,x INTEGER,y INTEGER,PRIMARY KEY(t,role));''')


def trial(panel,meta,index,engine,snapshot):
    group,style,hue,kind,gap,position,cue,target,seq,board,question=meta
    panel.trial=index
    reader=model.Reader(engine)
    panel.arrange(board)
    observed=[]
    for i,label in enumerate(seq):
        panel.cover.hide()
        panel.select(label,'demo')
        frame=panel.image(kind=='hidden_demo' and i==1)
        observed.append(reader.see(frame))
        if snapshot is not None:
            snapshot.append(frame)
    for i in range(gap):
        frame=panel.image(True)
        obs=reader.see(frame)
        check(obs==0,'nonblank occlusion')
        if i==0 and snapshot is not None:
            snapshot.append(frame)
    panel.arrange(question)
    panel.select(cue,'cue')
    extra=next(k for k in range(1,8) if k not in (cue,target))
    if kind=='double_cue':
        panel.active.add(extra)
    if kind=='missing_mark':
        panel.active.clear()
    if kind=='duplicate_face':
        panel.keys[extra].face=target
    if kind=='swapped_binding':
        panel.keys[extra].face=target
        panel.keys[target].face=extra
    frame=panel.image()
    if snapshot is not None:
        snapshot.append(frame)
    # No geometry, expected labels, theme, trial key, metadata or QWidget is
    # passed to the reader. Query pixels alone determine the proposed centers.
    predictions,label=reader.decide(frame)
    qhash=sha256(frame.tobytes()).hexdigest()
    panel.log.execute('INSERT INTO trials VALUES('+','.join('?'*11)+')',
        (index,group,style,hue,kind,gap,position,cue,target,qhash,int(observed==seq and label==cue)))
    for method,xy in predictions.items():
        panel.log.execute('INSERT INTO predictions VALUES(?,?,?,?)',
                          (index,method,*(xy if xy else (None,None))))
        panel.act_xy(method,xy)
    return qhash


def grade(db,mode):
    con=sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True)
    check(con.execute('PRAGMA integrity_check').fetchone()==('ok',),'SQLite')
    stats=defaultdict(lambda:{k:Counter(n=0,correct=0,wrong=0,abstain=0) for k in METHODS})
    digest=sha256()
    n=perception=0
    for record in con.execute('SELECT * FROM trials ORDER BY t'):
        t,g,st,hue,case,gap,pos,cue,target,qhash,ok=record
        rows=list(con.execute('SELECT role,output FROM clicks WHERE t=? ORDER BY id',(t,)))
        demos=[j for k,j in rows if k=='demo']
        anchors=[j for k,j in rows if k=='cue']
        check(anchors==[cue] and len(demos)==len(set(demos))==4 and demos[pos]==cue,'demonstrator receipt')
        check(demos[(demos.index(cue)+1)%4]==target,'cycle target')
        responses=[(k,j) for k,j in rows if k in METHODS]
        check(len(dict(responses))==len(responses),'duplicate signal')
        pred=list(con.execute('SELECT role,x,y FROM predictions WHERE t=? ORDER BY role',(t,)))
        check(len(pred)==len(METHODS),'incomplete predictions')
        check({k for k,x,y in pred if x is not None and y is not None}==set(dict(responses)),'click mismatch')
        answers=dict(responses)
        for key in ('all','theme_'+str(st),'gap_'+str(gap),'case_'+case,'hue_'+str(hue),'anchor_'+str(pos)):
            for method in METHODS:
                a=answers.get(method)
                outcome='abstain' if a is None else 'correct' if a==target else 'wrong'
                stats[key][method]['n']+=1
                stats[key][method][outcome]+=1
        n+=1
        perception+=ok
        digest.update(json.dumps((record,rows,pred),separators=(',',':')).encode())
    groups=list(con.execute('SELECT grp,count(*),count(distinct target),count(distinct qhash) FROM trials GROUP BY grp'))
    if mode!='challenge':
        check(all((a,b,c)==(6,6,1) for g,a,b,c in groups),'different query pixels inside matched set')
        check(stats['all']['current']['correct']<=len(groups),'current frame bound')
        for gap in (4,8):
            z=stats['gap_'+str(gap)]['window4']
            check(z['correct']*6<=z['n'],'short window bound')
    result=dict(trials=n,groups=len(groups),selection_and_anchor_exact=perception,
                click_signals=con.execute('SELECT count(*) FROM clicks').fetchone()[0],
                digest=digest.hexdigest(),arm_counts=dict(stats))
    con.close()
    return result


def run(mode,home,preview=False):
    db=home/'window.sqlite'
    conn=sqlite3.connect(db)
    configure_db(conn)
    app=QApplication.instance() or QApplication(['cycle-offscreen'])
    check(app.platformName()=='offscreen','must be offscreen')
    engine=h.CarryNative()
    rng=Random(SEEDS[mode]+100)
    saved=[]
    index=0
    panel=None
    for g,(style,hue,case,gap,pos,cue,tail,board,q) in enumerate(suite(mode)):
        if panel is None or panel.theme!=style or panel.hue!=hue:
            if panel is not None:
                panel.close()
            panel=Panel(style,hue,conn)
            panel.hue=hue
        for target in tail:
            index+=1
            seq=order(cue,target,pos,rng)
            pictures=[] if preview and len(saved)==style and gap==4 else None
            trial(panel,(g,style,hue,case,gap,pos,cue,target,seq,board,q),index,engine,pictures)
            if pictures:
                saved.append(pictures)
        conn.commit()
    panel.close()
    conn.close()
    if saved:
        for kind,frames in enumerate(saved):
            strip=np.ascontiguousarray(np.concatenate(frames,axis=1))
            v,w,_=strip.shape
            img=QImage(strip.data,w,v,w*3,QImage.Format_RGB888)
            name=HERE/f'pixel_cycle_{mode}_strip_{kind}.png'
            check(not name.exists() and img.save(str(name)),'preview')
    result=grade(db,mode)
    result.update(suite=mode,seed=SEEDS[mode],h_calls=engine.calls,arm_order=METHODS,backend=engine.backend,
                  weights=model.PIN,qt=app.platformName(),visual_probes=model.PROBES,
                  pins={p.name:sha256(p.read_bytes()).hexdigest() for p in
                        (Path(__file__),Path(model.__file__),Path(h.__file__))})
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=SEEDS)
    p.add_argument('--preview',action='store_true')
    opts=p.parse_args()
    with TemporaryDirectory(dir=HERE) as d:
        os.environ['XDG_RUNTIME_DIR']=d
        out=run(opts.mode,Path(d),opts.preview)
    print(json.dumps(out,indent=2,sort_keys=True))
