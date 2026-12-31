"""Compile sealed relational candidates into numeric-only, self-contained XLSX formula blocks."""
from pathlib import Path
from collections import Counter
import tempfile,hashlib,sys,subprocess,zipfile,math,json,time
from xml.etree import ElementTree as ET
import openpyxl as xl
from openpyxl.utils import get_column_letter as letter
from sheet_split import check,canonical,sha,write
from rq_frame import frame,db,table_name
from rq_sql import plan,execute,REL
from calc_local import envargs

PINS={'dev':'e48ed8f043d2e827334407529121dcfc8a5715b601756275b19932cfeb43ee5d',
      'test':'f125f5e9a3bdbc473d912b0d269adb1d619173c26720f1ef33829ced41cf8548'}
FORM={1:'MAX',2:'MIN',4:'SUM',5:'AVERAGE'}
def ranks(xs):
    # SQL text values from this database use binary collation. Numeric < text.
    check(all(type(x)in (int,float,str)and(type(x)is str or math.isfinite(x))for x in xs),'rank')
    keys=sorted(set(xs),key=lambda t:(isinstance(t,str),t))
    idx={v:i+1 for i,v in enumerate(keys)}
    return [idx[x]for x in xs],keys
def stage(conn,k,types,q):
    if q is None:return None
    try:
        _,_,values=plan(types,q)
    except (ValueError,OverflowError):return None
    j,a,conds=q
    if len(conds)>12:return None
    name=table_name(k);fields=['col'+str(j)]+['col'+str(c)for c,o,v in conds]
    if a in (4,5):fields[0]='CAST('+fields[0]+' AS REAL)'
    # This projection reads all rows. It never evaluates a WHERE or an aggregate.
    data=conn.execute('SELECT rowid,'+','.join(fields)+' FROM '+name+' ORDER BY rowid').fetchall()
    if not 0<len(data)<=5000:return None
    cols=list(zip(*data));idx=cols[0]
    if a in (4,5):raw=cols[1];codebook=None
    else:raw,codebook=ranks(cols[1])
    check(all(type(z)in (float,int)and math.isfinite(z)for z in raw),'numeric')
    # The formulas receive only a local order-preserving ID in each predicate column.
    predicates=[];thresholds=[];operators=[]
    for r,((c,op,v),p)in enumerate(zip(conds,values,strict=True)):
        if types[c]=='text'and type(p)is not str:
            p=conn.execute('SELECT CAST(? AS TEXT)',[p]).fetchone()[0]
        mapped,_=ranks(list(cols[r+2])+[p])
        predicates.append(mapped[:-1]);thresholds.append(mapped[-1]);operators.append(REL[op])
    return dict(agg=a,source=raw,index=idx,book=codebook,columns=predicates,cmp=operators,threshold=thresholds)
def formulas(item,h):
    a=item['agg'];lines=[]
    n=len(item['source']);ops=item['cmp']
    for r in range(h+1,h+1+n):
        pre=['D$'+str(h)+'=1']
        pre+=[letter(5+i)+str(r)+op+letter(5+i)+'$'+str(h)for i,op in enumerate(ops)]
        truth='AND('+','.join(pre)+')'if len(pre)>1 else pre[0]
        lines.append(['=IF('+truth+',1,0)','=IF(B'+str(r)+'=1,A'+str(r)+',"")'])
    summary='=SUM(B'+str(h+1)+':B'+str(h+n)+')'
    if a in FORM:out='=IF(B'+str(h)+'=0,"",'+FORM[a]+'(C'+str(h+1)+':C'+str(h+n)+'))'
    else:out='=B'+str(h)
    return (summary,out),lines
def build(path,items):
    wb=xl.Workbook(write_only=True);s=wb.create_sheet('Plan')
    cursor=1
    for item in items:
        n=len(item['source'])
        item['head']=cursor
        (summary,ret),lines=formulas(item,cursor)
        s.append([n,summary,ret,1]+item['threshold'])
        for i,(tf,value)in enumerate(lines):
            s.append([item['source'][i],tf,value,None]+[u[i]for u in item['columns']])
        cursor+=n+1
    wb.save(path);wb.close()
def mutate(src,dest,items,undo):
    # Reopening in formula mode preserves formulas and invalidates cached values upon saving.
    wb=xl.load_workbook(src,keep_links=False)
    check(len(wb.worksheets)==1,'sheet count')
    s=wb.active;changed=0
    for item in items:
        ops=item['cmp']
        row=item['head']
        if ops:
            col=5;orig=item['threshold'][0]
            replacement=len(item['source'])+2 if ops[0]=='>'else 0
        else:
            col=4;orig=1;replacement=0
        c=s.cell(row,col)
        before,after=(replacement,orig)if undo else(orig,replacement)
        check(before!=after and c.value==before,'precondition')
        c.value=after;changed+=1
    check(changed==len(items),'edits')
    wb.save(dest);wb.close()
def cells(path):
    # The result is decoded independently from formula source mode in mutate().
    with zipfile.ZipFile(path)as z:
        files=z.namelist()
        check(len(files)==len(set(files))and 'xl/worksheets/sheet1.xml'in files,'sheet XML')
        check(not any(s.lower().startswith(('xl/externallinks','xl/vbaproject','xl/embeddings','xl/activex'))for s in files),'active member')
        for k in files:
            if k.endswith('.rels'):
                check(all(r.get('TargetMode')!='External'for r in ET.fromstring(z.read(k))),'external')
        sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    values={};f=set()
    for c in sheet.findall('.//{*}c'):
        key=c.attrib['r']
        if c.find('{*}f')is not None:f.add(key)
        raw=c.findtext('{*}v')
        if not raw:values[key]=None
        elif c.get('t','n')=='n':values[key]=float(raw)
        else:values[key]='error'
    return values,f
def emitted(values,f,item):
    h=item['head'];ids=item['index'];a=item['agg'];book=item['book']
    sel=[];vals=[]
    for j,old in enumerate(ids):
        i=str(h+1+j);k='B'+i;r='C'+i
        check(k in f and r in f and k in values and r in values,'cell formula')
        bit=values[k];v=values[r]
        check(bit in (0.,1.),'predicate')
        if bit:
            sel.append(old);vals.append(v)
            check(type(v)is float and math.isfinite(v),'emitted value')
        else:check(v is None,'blank')
    check('B'+str(h)in f and 'C'+str(h)in f,'summary')
    size=values['B'+str(h)];value=values['C'+str(h)]
    check(size==len(sel),'size')
    def decode(z):
        if book is None:return z
        check(type(z)is float and z==int(z)and 1<=z<=len(book),'index')
        return book[int(z)-1]
    if a==0:return ([decode(v)for v in vals],sel)
    if a==3:
        check(value==size,'count')
        return ([int(value)],sel)
    if size==0:
        check(value is None,'null aggregate')
        return ([None],sel)
    check(type(value)is float and math.isfinite(value),'aggregate')
    return ([decode(value)],sel)
def equal(got,expect,strict):
    if got is None or expect is None:return False
    x,i=got;y,j=expect
    if i!=j or len(x)!=len(y):return False
    for a,b in zip(x,y):
        if a==b:continue
        if strict or type(a)not in (int,float)or type(b)not in (int,float)or not math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-10):return False
    return True
def convert(pack,work,paths,folder):
    env,cmd=envargs(pack,pack/'lo',work)
    folder.mkdir()
    q=subprocess.run(cmd+['--convert-to','xlsx','--outdir',str(folder)]+[str(p)for p in paths],
                     cwd=work,capture_output=True,env=env,timeout=240)
    check(q.returncode==0 and all((folder/p.name).is_file() for p in paths),'Calc conversion')
def batch(pack,items):
    # Only locally generated formulas are sent to Calc. Never load a source workbook into Calc.
    with tempfile.TemporaryDirectory(dir=pack,prefix='sheet-')as td:
        work=Path(td)
        src=work/'source.xlsx'
        build(src,items)
        paths=[src]
        history=[];traces=[];counts=[]
        for i in range(3):
            folder=work/('stage'+str(i))
            convert(pack,work,paths,folder)
            result=folder/src.name
            values,f=cells(result)
            counts.append(len(f))
            history.append([emitted(values,f,it)for it in items])
            traces.append(sha(canonical(sorted(f))))
            if i<2:
                target=folder/('step'+str(i))
                target.mkdir()
                paths=[target/src.name]
                mutate(result,paths[0],items,undo=bool(i))
        check(all(t==traces[0]for t in traces),'formulas')
        return history,counts
def record(entries,stats,clock,pack,flags):
    items=[e['item']for e in entries]
    history,counts=batch(pack,items)
    stats['batches']+=1;stats['formulas']+=counts[0]
    check(counts[0]==2*sum(len(it['index'])+1 for it in items),'formula count')
    for pair,one,two,three in zip(entries,*history,strict=True):
        it=pair['item'];expected=pair['target']
        known=equal(one,expected,True)
        useful=equal(one,expected,False)
        undo=equal(one,three,True)
        empty=two==(([0]if it['agg']==3 else[None]if it['agg']else []),[])
        check(undo and empty,'rollback or edit')
        for k in ['all','agg'+str(it['agg'])]+(['strict']if pair['admitted']else[]):
            c=stats.setdefault(k,Counter())
            c.update(run=1,rows=len(it['index']),exact=int(known),numeric=int(useful),undone=int(undo),
                   empty_after=int(empty),nonempty_before=int(bool(one[1])))
        detail=[pair['position'],known,useful,undo,empty,len(one[1])]
        flags.append(detail)
        clock.update(canonical(detail))
def accumulate(w,base,fold,pack,flags,limit=None):
    start=time.monotonic()
    src=w/fold
    auth=(src/'rq_seal.json').read_bytes()
    check(sha(auth)==PINS[fold],'forecast seal')
    raw=(src/'private_predictions.json').read_bytes()
    check(sha(raw)==json.loads(auth)['predictions'],'prediction file')
    predictions=json.loads(raw)
    t,pairs,fr,meta=frame(base,fold)
    check(meta==json.loads(auth)['data'],'frame')
    dbconn,pin=db(base,fold)
    stats=dict(batches=0,formulas=0,declined=0,admitted_declined=0,visited=0)
    group=[];size=0
    digest=hashlib.sha256()
    for i,((k,_),(_,clean),ans)in enumerate(zip(pairs,fr,predictions,strict=True)):
        if not clean:continue
        if limit is not None and stats['visited']>=limit:break
        q=ans['clock'];keep=ans['strict']is not None
        stats['visited']+=1
        it=stage(dbconn,k,t[k]['types'],q)
        if it is None:
            stats['declined']+=1;stats['admitted_declined']+=int(keep);continue
        expected=execute(dbconn,k,t[k]['types'],q,True)
        group.append(dict(position=i,item=it,admitted=keep,target=expected))
        size+=len(it['index'])+1
        if size>=5200:
            record(group,stats,digest,pack,flags)
            if stats['batches']%10==0:print('finished',stats['batches'],stats['visited'],flush=True)
            group=[];size=0
    if group:record(group,stats,digest,pack,flags)
    dbconn.close()
    check(stats['all']['run']+stats['declined']==stats['visited'],'denominator')
    print('wall',time.monotonic()-start)
    return dict(fold=fold,limit=limit,source=PINS[fold],database=pin,stats=stats,agreement_bits=digest.hexdigest(),flags=sha(canonical(flags)))
def run(w,base,fold,pack,out,limit=None):
    flags=[]
    check(not out.exists(),'fresh')
    out.mkdir(mode=0o700)
    result=accumulate(w,base,fold,pack,flags,limit)
    check(write(out/'private_flags.json',flags)==result['flags'],'flag storage')
    print(write(out/'recalc.json',result))
    print(json.dumps(result))

