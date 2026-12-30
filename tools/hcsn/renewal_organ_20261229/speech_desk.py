"""Private Xvfb only. No desktop capture outside the ephemeral test server."""
import os,sys,io,json,zipfile,wave,sqlite3,time,subprocess,shutil,secrets,re
from pathlib import Path
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import phone_guards as g
from phone_data import ZIP
from sem_frozen import file_sha
from phase_core import check
import phone_evaluate as ev
ARMS=('parent','positive','negative1','negative4')
INPUT=Path(__file__).with_name('audio60_steps.json')
CODES=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
RECTS=((15,6,41,11),(42,12,47,35),(42,42,47,65),(15,66,41,71),
       (9,42,14,65),(9,12,14,35),(15,36,41,41))
WIDTH,HEIGHT=360,198

def location(j):
    return 8+(j%5)*70,8+(j//5)*94

def layout(row):
    return sorted(range(10),key=lambda d:sha256(('task-order:%d:%d'%(row,d)).encode()).digest())

def render(cv,keys):
    cv.delete('all')
    for j,digit in enumerate(keys):
        x,y=location(j)
        cv.create_rectangle(x-3,y-2,x+59,y+80,fill='#192e46',width=0)
        if digit is None:continue
        for k,(a,b,c,d) in enumerate(RECTS):
            if chr(k+97) in CODES[digit]:
                cv.create_rectangle(x+a,y+b,x+c,y+d,width=0,fill='#faf9e9')
    cv.update_idletasks()
    cv.update()

def find_key(bright,target):
    # A 7-input affine classifier for each exact code, then a bijection check.
    if bright.shape!=(HEIGHT,WIDTH):return None
    w=np.array([[1 if chr(j+97) in s else -1 for j in range(7)] for s in CODES],dtype=int)
    b=(w==1).sum(1)
    choices=[]
    for j in range(10):
        x,y=location(j)
        patch=bright[y:y+78,x:x+56]
        v=[]
        total=0
        for a,f,c,d in RECTS:
            lit=patch[f:d,a:c]
            if not (lit.all() or not lit.any()):return None
            total+=int(lit.sum())
            v.append(int(lit.all()))
        if int(patch.sum())!=total:return None
        match=np.flatnonzero(w@np.array(v)-b==0)
        if len(match)!=1:return None
        choices.append(int(match[0]))
    if sorted(choices)!=list(range(10)) or target not in choices:return None
    x,y=location(choices.index(target))
    return x+27,y+37

def inputs(archive):
    check(file_sha(archive)==ZIP,'archive')
    with zipfile.ZipFile(archive) as z:
        names=[s for s in z.namelist() if s.endswith('.wav')]
        def rank(s):return sha256(('hepta-desk-digit-1:'+Path(s).name).encode()).digest()
        groups={}
        for s in names:
            key=tuple(Path(s).name.split('_')[:2])
            groups.setdefault(key,[]).append(s)
        pick=sorted([s for g0 in groups.values() for s in sorted(g0,key=rank)[:2]],key=rank)
        check(len(pick)==120 and len(groups)==60 and len(set(pick))==120,'case set')
        audio=[]
        for s in pick:
            with wave.open(io.BytesIO(z.read(s))) as f:
                check(f.getsampwidth()==2 and f.getframerate()==8000 and f.getnchannels()==1,'format')
                audio.append(np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)/32768)
    return audio,[int(Path(s).name[0]) for s in pick]

def predict(waves,library):
    X=g.f.quantize(np.column_stack([ev.features(waves)/4.,np.ones(len(waves))]))
    r=json.loads(INPUT.read_bytes())
    lib=g.runtime(library)
    out={}
    for k in ARMS:
        steps=r[k]['steps']
        w=g.merge(*g.endpoints(),steps)
        data=json.dumps(dict(steps=steps,rows=w.tolist()),separators=(',',':')).encode()
        check(sha256(data).hexdigest()==r[k]['digest'],'Q31')
        out[k]=g.dispatch(lib,X,steps)
    return out

def read(p):
    with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as db:
        check(db.execute('pragma integrity_check').fetchone()==('ok',),'sqlite health')
        return db.execute('select id,digit from drafts order by id').fetchall()

def isolated(p,guesses):
    # Invoked only by the private Xvfb child in start(). The root window belongs to this test.
    import tkinter as tk
    from PIL import ImageGrab
    display=os.environ['DISPLAY']
    auth=Path(os.environ['XAUTHORITY'])
    check(re.fullmatch(r':[0-9]+',display) and auth.resolve().parents[1]==p.parent.resolve(),
          'temporary display')
    win=tk.Tk()
    win.overrideredirect(True)
    win.geometry('%dx%d+0+0'%(WIDTH,HEIGHT))
    cv=tk.Canvas(win,width=WIDTH,height=HEIGHT,highlightthickness=0,borderwidth=0,bg='#071827')
    cv.pack()
    win.update()
    check((win.winfo_screenwidth(),win.winfo_screenheight())==(400,240),'virtual display')
    def get():
        z=np.asarray(ImageGrab.grab(bbox=(0,0,WIDTH,HEIGHT),xdisplay=display))
        return np.all(z[:,:,:3]>200,axis=2)
    keys=list(range(10))
    for case in ('missing','duplicate','malformed'):
        other=list(keys)
        if case=='missing':other[0]=None
        if case=='duplicate':other[2]=4
        render(cv,other)
        if case=='malformed':
            cv.create_rectangle(25,16,28,17,width=0,fill='#191919')
            win.update()
        check(find_key(get(),5) is None,case)
    db=sqlite3.connect(p)
    db.execute('pragma synchronous=full')
    db.execute('create table drafts(id integer primary key,digit integer not null check (digit between 0 and 9))')
    db.commit()
    staged=None
    active=None
    calls=[]
    def press(e):
        nonlocal staged
        staged=None
        for j in range(10):
            x,y=location(j)
            if x<=e.x<x+56 and y<=e.y<y+78:staged=(active,j)
    def release(e):
        nonlocal staged
        if staged is None:return
        old,j=staged
        staged=None
        x,y=location(j)
        if old!=active or not (x<=e.x<x+56 and y<=e.y<y+78):return
        digit=keys[j]
        with db:
            db.execute('insert or ignore into drafts values(?,?)',(active,digit))
            v=db.execute('select digit from drafts where id=?',(active,)).fetchone()
        calls.append((active,digit,None if v is None else v[0]))
    cv.bind('<ButtonPress-1>',press)
    cv.bind('<ButtonRelease-1>',release)
    for active,guess in enumerate(guesses):
        keys=layout(active)
        render(cv,keys)
        at=find_key(get(),guess)
        check(at is not None,'frame')
        for _ in range(2):
            cv.event_generate('<ButtonPress-1>',x=at[0],y=at[1])
            cv.event_generate('<ButtonRelease-1>',x=at[0],y=at[1])
            win.update()
    check(len(calls)==len(guesses)*2,'callback count')
    check(all(a==j//2 and b==c for j,(a,b,c) in enumerate(calls)),'durable callback')
    db.close()
    win.destroy()
    return len(calls)

def start(archive,library,out):
    t=time.monotonic()
    out.mkdir(mode=0o700)
    db=out/'trial.sqlite'
    waves,truth=inputs(archive)
    answers=predict(waves,library)
    flat=[int(n) for k in ARMS for n in answers[k]]
    env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')}
    env.update(TMPDIR=str(out),HOME=str(out))
    xv=shutil.which('xvfb-run')
    check(xv is not None,'Xvfb')
    task=subprocess.run([xv,'-a','-s','-screen 0 400x240x24 -nolisten tcp',
        sys.executable,'-I','-B',str(Path(__file__).resolve()),'isolated',str(db)],
        input=json.dumps(flat),cwd=out,env=env,text=True,capture_output=True,timeout=180)
    if task.returncode:raise RuntimeError(task.stderr[-750:])
    counts=json.loads(task.stdout)
    scores=read(db)
    check([i for i,y in scores]==list(range(len(flat))),'readback IDs')
    picks=np.array([y for i,y in scores]).reshape(len(ARMS),-1)
    y=np.array(truth)
    results={}
    for i,k in enumerate(ARMS):
        v=answers[k]
        results[k]=dict(n=len(y),intent_correct=int(np.sum(v==y)),
               saved_correct=int(np.sum(picks[i]==y)),ui_errors=int(np.sum(picks[i]!=v)))
    return dict(arms=results,callbacks=counts,unique_writes=len(scores),controls=3,
          parent_model='manual',native_library=g.LIB,applied_to_personal_desktop=False,
          process_reopen=True,external_actions=0,elapsed=time.monotonic()-t,
          passes=all(a['ui_errors']==0 for a in results.values()))
if __name__=='__main__':
    if sys.argv[1]=='isolated':
        print(json.dumps(isolated(Path(sys.argv[2]),json.load(sys.stdin))))
    elif sys.argv[1]=='run':
        print(json.dumps(start(*(Path(s).resolve() for s in sys.argv[2:])),sort_keys=True,indent=2))
    else:raise ValueError('mode')
