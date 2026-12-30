"""Independent synthetic desktop trial. The current board is observed from rendered pixels only."""
import os,sys,hashlib,subprocess,json,base64,tempfile,io,time,math,random
from collections import Counter
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def enc(o):return (json.dumps(o,separators=(',',':'),sort_keys=True)+'\n').encode()
PAINTS=('0b827d','de6249','6056aa','cf8b28','3e76bd','a24b75')
SIDE=.1524
def point(x,z):return [246+x,246-z]

def observe(raw,n):
    # No state vector, object metadata, side channel or widget dump.
    img=Image.open(io.BytesIO(raw)).convert('RGB')
    if img.size!=(492,492):raise ValueError('wrong canvas size')
    a=np.array(img,dtype=np.uint32)
    rgb=a[:,:,0]*65536+a[:,:,1]*256+a[:,:,2]
    board=[]
    for key in PAINTS[:n]:
        iy,ix=np.where(rgb==int(key,16))
        if len(ix)<1080 or int(ix.max()-ix.min())!=36 or int(iy.max()-iy.min())!=36:raise ValueError('missing or clipped tile')
        board.append([int(ix.min())+18-246,246-int(iy.min())-18])
    return board

class Desktop:
    def __init__(self,home):
        env=dict(HOME=home,XDG_RUNTIME_DIR=home,QT_QPA_PLATFORM='offscreen',LC_ALL='C.UTF-8',PATH='/usr/bin:/bin')
        self.p=subprocess.Popen(['/usr/bin/python3','-I','-B',str(HERE/'tile_app.py')],cwd=home,
             env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.reads=0;self.traces=hashlib.sha256()
    def send(self,op,**kw):
        request=dict(op=op,**kw)
        self.p.stdin.write(enc(request));self.p.stdin.flush()
        r=json.loads(self.p.stdout.readline())
        if op=='init':self.n=len(kw['points'])
        raw=base64.b64decode(r.pop('pixels'),validate=True)
        r['board']=observe(raw,self.n)
        r['visible']=sha(raw)
        self.traces.update(enc([request,{k:v for k,v in r.items()if k!='frame'}]))
        self.reads+=1
        return r
    def close(self):
        self.p.stdin.write(enc(dict(op='close')));self.p.stdin.flush()
        self.p.stdin.close()
        assert self.p.wait(timeout=10)==0

class Processor:
    def __init__(self,blocks,hcsn):
        sys.path[:0]=[str(HERE),str(blocks),str(hcsn)]
        import world_coords,blank_shape
        self.coords=world_coords;self.model=blank_shape
        self.weights=world_coords.recover(blocks/'world_coords.json','0.1B')
        self.triggered=0;self.host=0;self.err=0.;self.verified=0
    def predict(self,board,text,arm):
        row=dict(decoration='blank',side=SIDE,text=text,board=[[x/256,SIDE/2,z/256]for x,z in board])
        i,op,w=self.model.blank_plan(row,None)
        q=np.array(w,dtype=np.int64)%1024
        expected=self.coords.truth(q)
        if arm=='host':
            out=expected;self.host+=1
        else:
            y=self.coords.native_scan(q,'0.1B',self.weights,forget=arm=='erase')
            self.triggered+=1
            out=np.rint(y).astype('i8')
            if arm=='erase':assert not out.any()
            else:
                self.err=max(self.err,float(np.abs(expected-y).max()))
                assert np.array_equal(out,expected);self.verified+=int(out.size)
        x,h,z=map(int,out[:,op])
        # This desktop task only implements flat tiles. No stacking or off-board effects.
        if abs(h-SIDE*128)>2 or max(abs(x),abs(z))>205:return None
        return dict(src=point(*board[i]),dst=point(x,z),text=text)

def scenes():
    # No imported episodes. The first move intentionally changes the referent of the second.
    r=random.Random(136031)
    for trial in range(24):
        a=-1 if trial%2==0 else 1
        b=1 if (trial//2)%2==0 else -1
        x=a*2*r.randint(72,86);z=-b*2*r.randint(23,31)
        items=[[x,z],[2*r.randint(-9,9),b*2*r.randint(25,34)],[-a*2*r.randint(49,68),-b*16],
               [2*r.randint(-22,22),-b*2*r.randint(61,77)]]
        r.shuffle(items)
        i=items.index([x,z])
        left='leftmost'if a<0 else'rightmost';direction='up'if b>0 else'down'
        top='topmost'if b>0 else'bottommost';horizontal='right'if a<0 else'left'
        n=2 if trial%3 else 3;num='two'if n==2 else'three'
        s1='Move the '+left+' block four spaces '+direction+'.'
        s2='Move the '+top+' block '+num+' spaces '+horizontal+'.'
        # Reference authored in tile lengths, independent of the Q7 arithmetic.
        state1=[p[:]for p in items];state1[i]=[x,z+156*b]
        state2=[p[:]for p in state1];state2[i][0]-=a*n*39
        yield items,[s1,s2],[state1,state2]

def agrees(obs,ref):
    return len(obs)==len(ref)and all(max(abs(x-a),abs(z-b))<=1 for (x,z),(a,b)in zip(obs,ref))

def run_arm(app,model,arm,frames):
    c=Counter()
    def keep(r,label):
        if 'frame'in r:frames[label]=base64.b64decode(r['frame'],validate=True)
    for j,(initial,questions,gold)in enumerate(scenes()):
        sample=arm=='current'and j==0
        r=app.send('init',points=initial,panel=sample)
        assert r['board']==initial
        keep(r,'initial');origin=r['board']
        states=[origin];wins=0;c['scenes']+=1
        for k,q in enumerate(questions):
            old=r['board'];rev=r['rev']
            visible=origin if arm=='first_frame'else old
            instruction=model.predict(visible,q,arm);c['steps']+=1
            if instruction is None:c['model_reject']+=1;continue
            r=app.send('drag',rev=rev,panel=sample,**instruction)
            assert r['board']==old and r['rev']==rev
            if r['tag']!='staged':
                c['ui_reject']+=1;continue
            c['staged']+=1;keep(r,'preview'+str(k+1))
            ticket=r['ticket']
            r=app.send('commit',ticket=ticket,rev=rev,panel=sample)
            assert r['tag']=='clicked'and r['rev']==rev+1 and r['board']!=old
            c['committed']+=1
            assert sum(x!=a for x,a in zip(old,r['board']))==1
            keep(r,'applied'+str(k+1));states.append(r['board'])
            good=agrees(r['board'],gold[k])
            c['step'+str(k+1)]+=good;wins+=good;c['semantic_hits']+=good
            # An old association cannot be applied twice, even if the target changes.
            again=app.send('commit',ticket=ticket,rev=rev)
            assert again['tag']=='stale'and again['board']==r['board']and again['rev']==r['rev']
            c['stale_rejected']+=1
        c['both']+=wins==2
        for j2,state in enumerate(reversed(states[:-1])):
            r=app.send('undo',rev=r['rev'],panel=sample)
            keep(r,'undo'+str(j2+1))
            assert r['tag']=='clicked'and r['board']==state;c['undo']+=1
        assert r['board']==origin
        for state in states[1:]:
            r=app.send('redo',rev=r['rev'])
            assert r['tag']=='clicked'and r['board']==state;c['redo']+=1
        assert r['board']==states[-1]
        c['press']+=r['mouse'][0];c['move']+=r['mouse'][1];c['release']+=r['mouse'][2]
        c['button_signals']+=sum(r['clicked'].values())
    return {k:c[k]for k in ('scenes','steps','staged','committed','model_reject','ui_reject','step1','step2',
       'semantic_hits','both','stale_rejected','undo','redo','press','move','release','button_signals')}

def negatives(app,model):
    board,texts,_=next(scenes())
    c=Counter()
    def move(op,**args):
        nonlocal state
        state=app.send(op,**args)
        return state
    state=app.send('init',points=board)
    def unchanged(key,tag):
        assert state['board']==board and state['tag']==tag
        c[key]+=1
    move('commit',rev=0,ticket=0);unchanged('premature','disabled')
    move('undo',rev=0);unchanged('empty_undo','disabled')
    move('drag',rev=0,src=point(*board[0]),dst=point(*board[1]),text='Collision test');unchanged('occupied','rejected')
    move('drag',rev=0,src=[12,8],dst=[75,80],text='Miss');unchanged('empty_pick','rejected')
    move('drag',rev=0,src=point(*board[0]),dst=[-1,8],text='Outside');unchanged('bounds','bounds')
    a=model.predict(state['board'],texts[0],'current')
    move('drag',rev=0,**a);unchanged('staged','staged')
    move('commit',rev=0,ticket=99);unchanged('ticket_mismatch','ticket')
    move('undo',rev=0);unchanged('pending_undo','disabled')
    move('drag',rev=0,**a);unchanged('busy','busy')
    move('cancel',rev=0,ticket=1);unchanged('cancel','clicked')
    move('commit',rev=0,ticket=1);unchanged('cancelled','disabled')
    move('drag',rev=0,**a);unchanged('restaged','staged')
    move('commit',rev=0,ticket=1);unchanged('previous_ticket','ticket')
    move('commit',rev=0,ticket=2);assert state['rev']==1
    move('undo',rev=1);unchanged('undo','clicked')
    move('drag',rev=0,**a);unchanged('prior_revision','stale')
    b=dict(a,dst=point(100,140))
    move('drag',rev=2,**b);unchanged('alternate','staged')
    move('commit',rev=2,ticket=3);current=state['board'];assert current!=board
    move('redo',rev=3);assert state['tag']=='disabled'and state['board']==current;c['fork_invalidated_redo']+=1
    # A non-authorizing English negation can still become a geometric proposal.
    move('undo',rev=3);unchanged('another_undo','clicked')
    neg=model.predict(state['board'],'Do not '+texts[0].lower(),'current')
    if neg:
        move('drag',rev=4,**neg)
        if state['tag']=='staged':
            c['negation_staged_incorrectly']+=1
            move('cancel',rev=4,ticket=state['ticket']);unchanged('negation_discarded','clicked')
    assert state['board']==board
    return dict(c)

def run(blocks,hcsn,examples):
    start=time.perf_counter()
    model=Processor(blocks,hcsn)
    result={};frames={}
    with tempfile.TemporaryDirectory(prefix='tile-private-')as home:
        app=Desktop(home)
        try:
            for a in ('current','first_frame','erase','host'):
                t=time.perf_counter()
                result[a]=run_arm(app,model,a,frames)
                result[a]['elapsed_ms']=round(1000*(time.perf_counter()-t),3)
            checks=negatives(app,model)
            qt=app.send('init',points=next(scenes())[0])['qt']
        finally:app.close()
    info=dict(arms=result,negative=checks,reads=app.reads,qt=qt,synthetic_seed=136031,
         verified_integer_ports=model.verified,peak=model.err,native_calls=model.triggered,host_calls=model.host,
         stream_sha256=app.traces.hexdigest(),python=sys.version.split()[0],
         frames={k:sha(v)for k,v in frames.items()},
         hashes={p.name:sha(p.read_bytes())for p in [Path(__file__),HERE/'tile_app.py',Path(model.model.__file__),
               Path(model.coords.__file__),blocks/'world_coords.json',hcsn/'core_small.py',hcsn/'mq_synapse.py']})
    if examples:
        examples.mkdir(mode=0o700)
        for k,v in frames.items():(examples/(k+'.png')).write_bytes(v)
    info['elapsed_ms']=round(1000*(time.perf_counter()-start),3)
    return info
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3])if len(sys.argv)>3 else None),sort_keys=True,indent=1))
