"""Offline, content-only workbook edits. Predict uses metadata + initial XLSX only.
Outputs in the private destination are not for distribution. Only the aggregated receipt can leave.
"""
from pathlib import Path
import sys,os,hashlib,datetime as dt,json,math,time,tempfile,collections,traceback,warnings
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from sheet_split import archive,bind,sha,canonical,write,read,check
import sheet_control as ctl
import sheet_store as store
from sheet_store import same,build,changes,checked,revise
from sheet_input import task,static
from sheet_math import ARMS,propose
SPLIT='249d652964a47188b57ac04121862beb3bcc771766774e91fcc7f0c2d086fb34'
FILES=['sheet_split.py','sheet_input.py','sheet_store.py','sheet_control.py','sheet_control.hepta','compiler.json','sheet_math.py','sheet_run.py','sheet_judge.py','sheet_test.py']
COUNT={'dev':302,'hold':98}
def identity():
    return dict(split=SPLIT,parameters=ctl.digest(),arms=list(ARMS),sha256={n:sha((ROOT/n).read_bytes())for n in FILES})
def locked():
    path=ROOT/'sheet_lock.json'
    check(json.loads(path.read_bytes())==identity(),'identity changed')
    return sha(path.read_bytes())
def catalogue(a,w,fold):
    b=(w/'work/split.json').read_bytes()
    check(sha(b)==SPLIT,'split')
    part=json.loads(b)
    sel=[(i,r,f,g)for i,(r,f,g)in enumerate(bind(a))if part[i][0]==fold]
    check(len(sel)==COUNT[fold],'size')
    return sorted(sel,key=lambda v:v[2].offset)
def encode(x):
    if isinstance(x,(dt.date,dt.time)):return [type(x).__name__,x.isoformat()]
    if type(x)in (float,int) and -1e16<float(x)<1e16 and int(x)==x:return ['number',int(x)]
    return [type(x).__name__,x]
def decode(pair):
    ty,x=pair
    if ty in ('datetime','date','time'):return getattr(dt,ty).fromisoformat(x)
    if ty=='number':
        check(type(x)is int and abs(x)<10**16,'integer')
        return x
    check(ty==type(x).__name__ and ty in ('NoneType','int','float','str','bool'),'type')
    return store.literal(x)
def reason(ex):
    # Never print data-dependent exceptions, cell values, file names or per-row locations.
    return type(ex).__name__+':'+str(traceback.extract_tb(ex.__traceback__)[-1].lineno)
def values(t):return [t['sheets'][k].get(c)for k,c in t['targets']]
def bind_input(r,blob):
    return sha(canonical([r['instruction'],r['instruction_type'],r['answer_position'],r.get('answer_sheet'),sha(blob)]))
def roundtrip(root,base,t,patch,index):
    xy=t['targets'];allowed=set(xy)
    check(set(patch)<=allowed,'scope')
    path=root/('change%d.xlsx'%index);back=root/('back%d.xlsx'%index)
    new,shift,undo=revise(base,path,patch,xy)
    check(shift<=allowed and bool(shift),'scope or empty')
    restored,rev,_=revise(path,back,undo,xy)
    check(rev==shift and not list(changes(t['sheets'],restored)),'undo')
    return new,shift,path
def one(r,blob,root,engine,table):
    result={'initial':bind_input(r,blob)}
    try:
        t,unknown,f=task(r,blob)
        pairs=t['targets']
        before=values(t)
        result.update(targets=len(pairs),missing=len(set(pairs)&unknown),formula=f,category='cell'if t['kind'].casefold().startswith('cell')else'book')
    except Exception as ex:
        result.update(status='input',issue=reason(ex));return result
    try:
        out,logs=propose(t,engine,table)
        check(set(out)==set(ARMS),'arms')
    except Exception as ex:
        result.update(status='compute',issue=reason(ex));return result
    base=root/'original.xlsx'
    try:
        build(base,t['sheets'])
        old=checked(base)
        check(not list(changes(t['sheets'],old)),'projection')
        digest=sha(base.read_bytes())
    except Exception as ex:
        result.update(status='base',issue=reason(ex));return result
    result.update(status='ok',arms={})
    cache={};position={p:i for i,p in enumerate(pairs)}
    for j,arm in enumerate(ARMS):
        action=out[arm];a={'submitted':len(action),'edits':[]}
        result['arms'][arm]=a
        try:
            check(set(action)<=set(pairs),'scope')
            patch={p:v for p,v in action.items()if not same(v,before[position[p]])}
            if not patch:
                a['status']='noop' if action or arm=='raw'else 'reject'
                continue
            key=canonical([[position[p],encode(v)]for p,v in sorted(patch.items())])
            if key not in cache:
                cache[key]=roundtrip(root,base,t,patch,j)
                a['distinct']=1
            new,shift,path=cache[key]
            a['edits']=[[index,encode(new[s].get(c))]for index,(s,c)in enumerate(pairs)if (s,c)in shift]
            check(len(a['edits'])==len(shift)==len(patch),'count')
            a['status']='saved'
            if arm=='main':
                # Display an ordered sample of the first 12 eligible changed cells, not an outcome-selected subset.
                keys=[(s,c)for s,c in pairs if (s,c)in shift and str(new[s].get(c,'')).isascii()
                      and str(new[s].get(c,'')).isprintable()and len(str(new[s].get(c,'')))<=46][:12]
                if keys:
                    try:
                        a['pdf']=store.render_text(root,path,keys)
                    except Exception as ex:a['pdf_error']=reason(ex)
        except Exception as ex:
            a.update(status='failed',issue=reason(ex),edits=[])
    check(sha(base.read_bytes())==digest,'mutation')
    return result
def run(w,fold,outdir,deps):
    os.umask(0o077)
    start=time.monotonic();cputime=time.process_time()
    auth=locked();outdir.mkdir(mode=0o700,exist_ok=False)
    engine=ctl.Native(deps);table=ctl.weights()
    records=[];stats=collections.Counter();issue=collections.Counter();arms={a:collections.Counter()for a in ARMS}
    with tempfile.TemporaryDirectory(prefix='private-',dir=outdir)as session:
        os.environ.update(HOME=session,XDG_RUNTIME_DIR=session,QT_QPA_PLATFORM='offscreen')
        from PyQt5.QtGui import QGuiApplication
        qt=QGuiApplication.instance()or QGuiApplication(['review','-platform','offscreen'])
        with archive(w/'verified400.tar.gz')as corpus:
            for _,r,f,_ in catalogue(corpus,w,fold):
                with tempfile.TemporaryDirectory(prefix='case-',dir=session)as exp:
                    with warnings.catch_warnings():
                        warnings.filterwarnings('error',category=UserWarning,module=r'openpyxl\..*')
                        item=one(r,read(corpus,f),Path(exp),engine,table)
                records.append(item)
                stats[item['status']]+=1
                if 'issue'in item:issue[item['issue']]+=1
                for arm,entry in item.get('arms',{}).items():
                    d=arms[arm];d[entry['status']]+=1
                    d['changed']+=len(entry['edits']);d['unique_writes']+=entry.get('distinct',0)
                    if 'issue'in entry:issue[entry['issue']]+=1
                    if 'pdf'in entry:
                        d['pdf']+=1;d['pdf_total']+=entry['pdf']['cells'];d['pdf_visible']+=entry['pdf']['visible']
                    if 'pdf_error'in entry:d['pdf_error']+=1
    check(len(records)==COUNT[fold],'denominator')
    h=write(outdir/'private_results.json',records)
    final=dict(lock=auth,n=COUNT[fold],partition=fold,prediction_sha=h,attempts=arms,engine=engine.details(),status=stats,issues=issue)
    sha_seal=write(outdir/'seal.json',final)
    print(json.dumps(dict(sha256=sha_seal,cpu_s=round(time.process_time()-cputime,3),wall_s=round(time.monotonic()-start,3),seal=final),sort_keys=True))
if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='lock':print(write(ROOT/'sheet_lock.json',identity()))
    elif len(sys.argv)==5 and sys.argv[2]in COUNT:run(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]))
    else:raise SystemExit('python3 -I -B sheet_run.py PRIVATE_DIR dev|hold NEW_PRIVATE_OUT HIA_DEPENDENCIES')