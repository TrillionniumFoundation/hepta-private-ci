"""Two-field constrained UI for a fresh, private Xvfb only. No personal display."""
from pathlib import Path
from hashlib import sha256
import os,sys,io,json,shutil,subprocess,time,re,sqlite3,secrets,ctypes as ct,ctypes.util
sys.path.insert(0,str(Path(__file__).resolve().parent))
import compact_sensor as sensor
from compact_sensor import np,check,file_sha,digest,cs
import speech_desk as board
REF='5247cb3f437e072454627f24e0dde9a9ebc770a3639ea946433107a3b066431e'
LABELS='0402a96d92fd2663957122ceb108a494c5af83dab82d92729df917d7dec38c34'
WIDTH,HEIGHT=board.WIDTH,board.HEIGHT
TOKEN='hepta.temporary.paired.ui.v1'
def view(row,field):
    return sorted(range(10),key=lambda d:sha256(('pair:%d:%d:%d'%(row,field,d)).encode()).digest())
class Sender:
    def __init__(self,win):
        self.win=win
        self.x=ct.CDLL(ct.util.find_library('X11') or 'libX11.so.6')
        self.t=ct.CDLL(ct.util.find_library('Xtst') or 'libXtst.so.6')
        pointer=ct.c_void_p
        i=ct.c_int
        self.x.XOpenDisplay.argtypes=[ct.c_char_p]
        self.x.XOpenDisplay.restype=pointer
        self.x.XSync.argtypes=[pointer,i]
        self.x.XCloseDisplay.argtypes=[pointer]
        self.t.XTestFakeMotionEvent.argtypes=[pointer,i,i,i,ct.c_ulong]
        self.t.XTestFakeButtonEvent.argtypes=[pointer,ct.c_uint,i,ct.c_ulong]
        self.d=self.x.XOpenDisplay(os.environ['DISPLAY'].encode())
        check(bool(self.d),'isolated server')
        self.n=0
    def send(self,xy,down):
        x,y=xy
        check(0<=x<WIDTH and 0<=y<HEIGHT and self.d,'within display')
        check(self.t.XTestFakeMotionEvent(self.d,0,x,y,0),'move')
        check(self.t.XTestFakeButtonEvent(self.d,1,int(down),0),'button')
        self.x.XSync(self.d,0)
        self.win.update()
        self.n+=1
    def close(self):
        self.x.XCloseDisplay(self.d)
        self.d=None

def isolated(path,packet):
    import tkinter as tk
    from PIL import ImageGrab
    check(packet['token']==TOKEN and len(packet['pairs']) in (4,480),'scope')
    d=os.environ['DISPLAY']
    auth=Path(os.environ['XAUTHORITY'])
    check(re.fullmatch(r':[0-9]+',d) and path.parent==Path.cwd()
          and auth.resolve().parents[1]==path.parent and not path.exists(),'private')
    win=tk.Tk()
    win.overrideredirect(True)
    win.geometry('%dx%d+0+0'%(WIDTH,HEIGHT))
    cv=tk.Canvas(win,width=WIDTH,height=HEIGHT,highlightthickness=0,borderwidth=0,bg='#071827')
    cv.pack()
    win.update()
    check((win.winfo_screenwidth(),win.winfo_screenheight())==(400,240),'test display')
    tx=Sender(win)
    db=sqlite3.connect(path)
    db.execute('pragma synchronous=full')
    db.execute('create table drafts(id integer primary key,category integer not null check(category between 0 and 9),quantity integer not null check(quantity between 0 and 9))')
    db.commit()
    def screen():
        a=np.asarray(ImageGrab.grab(bbox=(0,0,WIDTH,HEIGHT),xdisplay=d))
        return np.all(a[:,:,:3]>200,axis=2)
    def key(x,y):
        for j in range(10):
            xx,yy=board.location(j)
            if xx<=x<xx+56 and yy<=y<yy+78:return j
        return None
    status={'revoked':0,'valid':0,'repeat':0,'saved':0,'conflict':0}
    pending=None
    temp={}
    epoch=0
    def press(e):
        nonlocal pending
        j=key(e.x,e.y)
        pending=None if j is None else (epoch,i,col,j)
    def release(e):
        nonlocal pending
        prev,pending=pending,None
        j=key(e.x,e.y)
        if j is None or prev!=(epoch,i,col,j):
            status['revoked']+=1
            return
        v=keys[j]
        status['valid']+=1
        if col==0:
            if i in temp and temp[i]!=v:status['conflict']+=1
            else:temp[i]=v
            return
        if i not in temp:
            status['conflict']+=1
            return
        with db:
            current=(i,temp[i],v)
            inserted=db.execute('insert or ignore into drafts values (?,?,?)',current).rowcount
            found=db.execute('select id,category,quantity from drafts where id=?',(i,)).fetchone()
            if found!=current:status['conflict']+=1
            elif inserted:status['saved']+=1
            else:status['repeat']+=1
    cv.bind('<ButtonPress-1>',press)
    cv.bind('<ButtonRelease-1>',release)
    n=len(packet['pairs'])
    for i,pair in enumerate(packet['pairs']):
        check(len(pair)==2 and all(type(q)==int and 0<=q<=9 for q in pair),'sensor output')
        for col,target in enumerate(pair):
            epoch+=1
            keys=view(i,col)
            board.render(cv,keys)
            xy=board.find_key(screen(),target)
            check(xy is not None,'visual observation')
            tx.send(xy,True)
            epoch+=1
            tx.send(xy,False)
            check(status['revoked']==i*2+col+1 and status['saved']==i,'stale pair')
            for _ in range(2):
                tx.send(xy,True)
                tx.send(xy,False)
            if col==0:check(status['saved']==i,'no partial writes')
        check(status['saved']==i+1,'complete')
        # Contradictory late action cannot replace an accepted quantity.
        bad=board.find_key(screen(),(target+1)%10)
        check(bad is not None,'fault')
        tx.send(bad,True)
        tx.send(bad,False)
        del temp[i]
    check(status==dict(revoked=2*n,valid=5*n,repeat=n,saved=n,conflict=n),'counts')
    db.close();tx.close();win.destroy()
    return dict(**status,x11_button_events=tx.n)
def execute(flat,out):
    out=out.resolve()
    out.mkdir(mode=0o700)
    db=out/'trial.sqlite'
    env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')}
    env.update(TMPDIR=str(out),HOME=str(out))
    xv=shutil.which('xvfb-run')
    check(xv is not None,'Xvfb')
    task=subprocess.run([xv,'-a','-s','-screen 0 400x240x24 -nolisten tcp',
        sys.executable,'-I','-B',str(Path(__file__).resolve()),'isolated',str(db)],
        input=json.dumps(dict(token=TOKEN,pairs=flat)),cwd=out,env=env,text=True,capture_output=True,timeout=225)
    if task.returncode:raise RuntimeError(task.stderr[-760:])
    counts=json.loads(task.stdout)
    with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as con:
        check(con.execute('pragma integrity_check').fetchone()==('ok',),'reopened')
        data=con.execute('select id,category,quantity from drafts order by id').fetchall()
    check(data==[(i,*v) for i,v in enumerate(flat)],'exact recovery')
    return counts,np.array([v[1:] for v in data],dtype='<i8')
def grade(saved,truth):
    ok=saved==truth
    return dict(picture=int(ok[:,0].sum()),speech=int(ok[:,1].sum()),both=int(ok.all(1).sum()),
                neither=int((~ok.any(1)).sum()),n=len(saved))
def run(image,speech,weights,out,labels):
    start=time.monotonic()
    stem=cs.Slice(weights,'0.1B')
    z=sensor.paired(image,speech)
    vs=cs.decisions(stem.observe(stem.forward(z)))
    check(cs.stamp(vs)==REF,'physical reference')
    flat=np.vstack([vs[k] for k in cs.ARM]).tolist()
    middle=time.monotonic()
    counts,saved=execute(flat,out)
    stop=time.monotonic()
    # Grade after the isolated server exits. Never send truth through the GUI.
    truth=ground_truth(labels,speech)
    metrics={k:grade(row,truth) for k,row in zip(cs.ARM,np.split(saved,4),strict=True)}
    return dict(source=file_sha(Path(__file__)),checkpoint=file_sha(weights),board=file_sha(Path(board.__file__)),
        image=file_sha(image),audio=file_sha(speech),flat_choices=REF,body=stem.parent,
        actions=counts,by_branch=metrics,database_verified=True,exec_errors=0,
        display='private Xvfb',injection='XTEST',external_actions=0,production=False,
        model_and_input_seconds=middle-start,interface_seconds=stop-middle,
        operation_correct=True,all_semantics_correct=all(a['both']==120 for a in metrics.values()))
def ground_truth(labels,speech):
    labels=labels.read_bytes()
    check(digest(labels)==LABELS and len(labels)==10008,'reference labels')
    old=set(sorted(range(10000),key=lambda i:sha256(('hepta-fashion-subset-v1:2951:official_test:'+str(i)).encode()).digest())[:256])
    ids=sorted((i for i in range(10000) if i not in old),key=lambda i:sha256(('hepta-tuple-a:'+str(i)).encode()).digest())[:120]
    _,audio=board.inputs(speech)
    return np.column_stack(([labels[i+8] for i in ids],audio))
if __name__=='__main__':
    if sys.argv[1]=='isolated':v=isolated(Path(sys.argv[2]),json.load(sys.stdin))
    elif sys.argv[1]=='trial':v=execute([[0,9],[3,6],[2,7],[8,0]],Path(sys.argv[2]))[0]
    elif sys.argv[1]=='run':v=run(*map(Path,sys.argv[2:]))
    else:raise ValueError('mode')
    print(json.dumps(v,sort_keys=True,indent=2))
