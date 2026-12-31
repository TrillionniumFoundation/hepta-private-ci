"""Process-local private-draft experiment. Qt renders and receives scoped test events.
The UI reader sees only PNG images, the SQLite checker gets only a private DB path.
"""
from pathlib import Path
import os,sys,struct,hashlib,json,sqlite3,subprocess,tempfile,io
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def need(ok):
    if not ok:raise ValueError('unverified presentation')
EMPTY=['EMPTY','NONE','NONE']
def binary(db):
    p=Path(db)/'draft.sqlite'
    with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)as c:
        return [list(x)for x in c.execute('SELECT turn,epoch,label,literal FROM slot')]
def run(packet,work):
    from pizza_panel import Panel,Reader,app
    from PIL import Image,ImageEnhance
    q=app()
    reader=Reader(work)
    out={};tests=Counter();media={}
    def screen(p):
        b=p.png();v=reader.see(b)
        need(v is not None)
        return v,b
    def tap(p,view,key):
        p.tap(view[3][key])
        return screen(p)
    def controls(raw,v):
        im=Image.open(io.BytesIO(raw)).convert('RGB')
        def sample(x):
            c=io.BytesIO();x.save(c,format='PNG',compress_level=7)
            return reader.see(c.getvalue())
        x,y=v[3]['SAVE']
        occluded=im.copy()
        occluded.paste((0,0,0),(x-65,y-12,x+65,y+12))
        tests['obscured_reject']+=int(sample(occluded)is None)
        tests['mirror_reject']+=int(sample(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT))is None)
        tests['truncated_reject']+=int(reader.see(raw[:len(raw)//2])is None)
        tests['roundtrip']+=int(sample(im)==v)
        tests['dim']+=int(sample(ImageEnhance.Brightness(im).enhance(.94))==v)
        tests['controls_n']+=1
    try:
        for arm in ('parent','edited','undo','wrong'):
            obj=packet['arms'][arm];epoch=str(obj['epoch'])+'/'+obj['weights']
            results=[]
            for i,row in enumerate(obj['items']):
                word=row['focus'].upper();intent=row['output']
                if intent:need(word==intent[1])
                # Same geometry in all four arms; new position and sizes after reopen.
                seed=i*71+23
                p=Panel(work,i,epoch,word,seed)
                v,b=screen(p)
                need(v[:3]==EMPTY)
                a=Counter(taps=0)
                result=dict(first=sha(b))
                if arm=='edited'and i<12:controls(b,v)
                def close(x):
                    a['taps']+=x.clicks;x.finish()
                if intent:
                    start=v
                    v,b=tap(p,v,intent[0])
                    need(v[:3]==['STAGED']+intent and not binary(work))
                    if 'STAGED'not in media and arm=='edited':media['STAGED']=b
                    v,b=tap(p,v,'SAVE')
                    expected=['DRAFT']+intent
                    need(v[:3]==expected)
                    # Repeated save and a click of a different action must not mutate committed content.
                    v,_=tap(p,v,'SAVE')
                    v,_=tap(p,v,'COUNT'if intent[0]!='COUNT'else'STYLE')
                    need(v[:3]==expected)
                    close(p)
                    need(binary(work)==[[i,epoch,*intent]])
                    if arm=='edited':
                        # Fail closed on a stale generation. Never display the old literal.
                        stale=Panel(work,i,epoch+'!',word,seed+99)
                        z,_=screen(stale)
                        need(z[:3]==EMPTY)
                        z,_=tap(stale,z,'UNDO')
                        need(z[:3]==EMPTY and binary(work)==[[i,epoch,*intent]])
                        close(stale);tests['stale_version']+=1
                    p=Panel(work,i,epoch,word,seed+1)
                    v,b=screen(p)
                    need(v[:3]==expected)
                    if 'DRAFT'not in media and arm=='edited':media['DRAFT']=b
                    result.update(read=v[:3],reopen=sha(b),saved=True)
                    v,b=tap(p,v,'UNDO')
                    need(v[:3]==EMPTY)
                    if 'EMPTY'not in media and arm=='edited':media['EMPTY']=b
                else:
                    v,b=tap(p,v,'SAVE')
                    need(v[:3]==EMPTY and not binary(work))
                    result.update(read=v[:3],reopen=sha(b),saved=False)
                close(p)
                need(not binary(work))
                p=Panel(work,i,epoch,word,seed+2)
                after,b=screen(p)
                need(after[:3]==EMPTY)
                result.update(restore=sha(b),empty=True)
                close(p)
                if arm=='edited'and i<12:
                    # A moved target is detected by pre-write readback, and the staged value is cleared.
                    p=Panel(work,i,epoch,word,seed+3)
                    v,_=screen(p)
                    changed,_=tap(p,v,'DRINK')
                    if changed[:3]!=['STAGED','STYLE',word]:
                        changed,_=tap(p,changed,'CLEAR')
                        tests['misdirected_block']+=int(changed[:3]==EMPTY and not binary(work))
                    close(p)
                result.update(a)
                results.append(result)
            out[arm]=results
        need(out['parent']==out['undo'])
        need(tests['misdirected_block']==tests['controls_n'])
        for name,b in media.items():
            with (Path(work)/('preview_'+name+'.png')).open('xb')as f:f.write(b)
        return dict(observations=out,captures=reader.count,tests=tests,
                    images={k:sha(v)for k,v in media.items()})
    finally:reader.close()
if __name__=='__main__':
    raw=Path(sys.argv[1]).read_bytes()
    need(sha(raw)==sys.argv[2])
    work=Path(sys.argv[3]).resolve()
    os.environ.update(HOME=str(work),XDG_RUNTIME_DIR=str(work))
    os.chdir(work)
    obj=run(json.loads(raw),work)
    obj['packet']=sha(raw)
    b=pack(obj)
    with (work/'visible.json').open('xb')as f:f.write(b)
    print(sha(b))
