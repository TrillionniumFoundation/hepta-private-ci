"""Exact count and dyadic sum components inside a generated XLSX. No reference labels."""
from pathlib import Path
from fractions import Fraction
from collections import Counter,defaultdict
import hashlib,sys,os,json,math,tempfile
import openpyxl as xl
from openpyxl.utils import get_column_letter as letter
from rq_xcalc import PINS,convert,mutate,cells,stage,formulas
from rq_sql import execute
from rq_frame import frame,db
from sheet_split import check,sha,canonical,write
BIT=20
RADIX=1<<BIT
def encode(xs):
    parts=[float(x).as_integer_ratio()for x in xs]
    e=max(d.bit_length()-1 for n,d in parts)
    ints=[n<<(e-(d.bit_length()-1))for n,d in parts]
    columns=max(1,(max(abs(v).bit_length()for v in ints)+BIT-1)//BIT)
    check(0<=e<=1074 and columns<=105 and len(xs)<=5000,'limit')
    return e,[[(-1 if n<0 else 1)*((abs(n)>>(BIT*j))&(RADIX-1))for j in range(columns)]for n in ints]
def build(path,items):
    wb=xl.Workbook(write_only=True);s=wb.create_sheet('Aggregate')
    h=1
    for it in items:
        n=len(it['source']);col=5+len(it['cmp'])
        it['head']=h
        e,nums=encode(it['source']);width=len(nums[0]);it['width']=width
        end=h+n
        (size,_),lines=formulas(it,h)
        sums=[]
        for j in range(width):
            k=letter(col+j)
            sums.append('=SUMIF(B'+str(h+1)+':B'+str(end)+',1,'+k+str(h+1)+':'+k+str(end)+')')
        s.append([e,size,width,1]+it['threshold']+sums)
        for i,(tf,keep)in enumerate(lines):
            s.append([i+1,tf,keep,None]+[z[i]for z in it['columns']]+nums[i])
        h=end+1
    wb.save(path);wb.close()
def decode(vals,f,it):
    h=it['head'];end=h+len(it['index']);start=5+len(it['cmp'])
    def integer(name,lo,hi,calc):
        v=vals[name]
        check(type(v)is float and v==int(v)and lo<=v<=hi and (name in f)==calc,'integer')
        return int(v)
    ids=[]
    for i in range(h+1,end+1):
        b=integer('B'+str(i),0,1,True)
        c='C'+str(i)
        if b:
            pos=integer(c,1,end-h,True)
            check(pos==i-h,'local ordinal')
            ids.append(it['index'][pos-1])
        else:check(c in f and vals[c]is None,'empty')
    count=integer('B'+str(h),0,end-h,True)
    check(len(ids)==count,'count')
    e=integer('A'+str(h),0,1074,False)
    k=integer('C'+str(h),1,105,False)
    total=0
    for j in range(k):
        limit=count*(RADIX-1)
        component=integer(letter(start+j)+str(h),-limit,limit,True)
        total+=component<<(BIT*j)
    check(total==0 or count>0,'zero rows')
    raw=Fraction(total,1<<e)
    if not count:return (None,[],raw,None)
    return (float(raw)if it['agg']==4 else float(raw)/count,ids,raw,float(raw/count)if it['agg']==5 else float(raw))
def trial(pack,items):
    with tempfile.TemporaryDirectory(dir=pack,prefix='dyadic-')as td:
        temp=Path(td);src=temp/'facts.xlsx'
        build(src,items)
        calls=[]
        for t in range(3):
            out=temp/('run'+str(t))
            convert(pack,temp,[src],out)
            got=out/src.name
            values,f=cells(got)
            check(len(f)==sum(2*len(q['index'])+1+q['width']for q in items),'formulas')
            calls.append([decode(values,f,q)for q in items])
            if t<2:
                sub=out/'rewrite';sub.mkdir()
                src=sub/src.name
                mutate(got,src,items,t==1)
        return calls,len(f)
def account(batch,pack,groups,digest):
    items=[u['item']for u in batch]
    calls,n=trial(pack,items)
    groups['work'].update(batches=1,formulas=n)
    for rec,orig,off,rest in zip(batch,*calls,strict=True):
        item=rec['item']
        check(orig==rest and off==(None,[],0,None),'replay')
        val,ids,dyad,rounded=orig
        tgt,idx=rec['expected']
        lookup=dict(zip(item['index'],item['source'],strict=True))
        check(ids==idx and dyad==sum((Fraction(float(lookup[i]))for i in ids),Fraction()),'exact')
        ok=val==tgt[0]
        one=rounded==tgt[0]
        prior=rec['prior']
        for tag in ('all','sum'if item['agg']==4 else'average'):
            groups[tag].update(n=1,rows=len(lookup),dyadic=1,initial=int(prior),
                exact=int(ok),single_round=int(one),repair=int(ok and not prior),loss=int(not ok and prior),
                undo=1,empty_after=1,nonempty_before=int(bool(idx)))
        digest.update(canonical([rec['i'],prior,ok,one,len(idx)]))
def run(data,src,prior,pack,out):
    auth=(src/'rq_seal.json').read_bytes()
    check(sha(auth)==PINS['test'],'forecast')
    raw=(src/'private_predictions.json').read_bytes()
    check(sha(raw)==json.loads(auth)['predictions'],'data')
    predictions=json.loads(raw)
    b=(prior/'private_flags.json').read_bytes()
    check(sha(b)=='dd7db6ff140b4730fd6fc92bd473bcc91313413238abfcdd9b573444aa0864d4','baseline')
    old={s[0]:s[1]for s in json.loads(b)}
    t,qs,group,meta=frame(data,'test')
    check(json.loads(auth)['data']==meta,'dataset')
    conn,pin=db(data,'test')
    groups=defaultdict(Counter);digest=hashlib.sha256()
    items=[];n=0;wid=Counter()
    for i,(record,(k,text),(_,clean))in enumerate(zip(predictions,qs,group,strict=True)):
        q=record['clock']
        if not clean or not q or q[1]not in (4,5):continue
        it=stage(conn,k,t[k]['types'],q)
        check(it is not None,'eligible')
        expected=execute(conn,k,t[k]['types'],q,True)
        items.append(dict(i=i,item=it,expected=expected,prior=old[i]))
        wid[len(encode(it['source'])[1][0])]+=1
        n+=len(it['source'])
        if n>=3600:
            account(items,pack,groups,digest);n=0;items=[]
    if items:account(items,pack,groups,digest)
    conn.close()
    check(groups['all']['n']==692,'sum plus average cases')
    result=dict(pin=PINS['test'],database=pin,bits=BIT,groups=dict(groups),width=wid,
               agreement=digest.hexdigest())
    print(write(out,result));print(json.dumps(result))
