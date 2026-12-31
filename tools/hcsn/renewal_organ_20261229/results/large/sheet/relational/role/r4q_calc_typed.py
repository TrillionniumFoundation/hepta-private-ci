"""Supplementary physical workbook validation on the reused development partition only."""
from pathlib import Path
from collections import defaultdict,Counter
from sheet_split import check,sha,write,canonical
from r4q_source import opened,Database
from r4q_ir import execute,validate,target,CMP,Outside,label
from rq_xcalc import cells,convert,ranks
from openpyxl.utils import get_column_letter as letter
import openpyxl as xl
import math,hashlib,json,gzip,tempfile
def coded(xs):
    if any(type(v)not in (int,float,str)for v in xs):return None
    if any(type(v)is float and not math.isfinite(v)for v in xs):return None
    return ranks(xs)
def keypair(db,lhs,rhs):
    # Only the join key is normalized. Preserve projection and filter types.
    def affinity(j):
        i=target(db.info,j)
        table=db.info['table_names_original'][i]
        col=db.info['column_names_original'][j][1]
        name=next(t.upper()for c,t in db.conn.execute('SELECT name,type FROM pragma_table_info(?)',[table])if c.casefold()==col.casefold())
        if 'INT' in name:return 'NUMERIC'
        if any(tag in name for tag in ('CHAR','CLOB','TEXT')):return 'TEXT'
        if 'BLOB' in name or not name:return 'BLOB'
        return 'NUMERIC'
    use_numeric='NUMERIC' in {affinity(lhs),affinity(rhs)}
    def convert(xs):
        if not use_numeric:return xs
        import re
        def number(x):
            if type(x) is str and re.fullmatch(r'[ \t\r\n\v\f]*[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?[ \t\r\n\v\f]*',x):
                return db.conn.execute('SELECT CAST(? AS NUMERIC)',[x]).fetchone()[0]
            return x
        return [number(x) for x in xs]
    return convert
def material(db,p):
    validate(p,db.info)
    if len(p['t'])!=2 or len(p['e'])!=1:return 'shape'
    extra=any(u[2]==7 for u in p['w'])
    source={};s=db.info
    own=lambda j:target(s,j)
    for i in p['t']:
        fields=sorted({c for x,c,op,v in p['w']if own(c)==i}|{j for j in p['e'][0]if own(j)==i}|
                      {j for k,j,d in p['s']if j and own(j)==i})
        if i not in db.usable:return 'table'
        sql='SELECT rowid,'+','.join(db.cn(c)for c in fields)+' FROM '+db.tn(i)+' ORDER BY rowid LIMIT 1501'
        rows=db.conn.execute(sql).fetchall()
        if not rows or len(rows)>1500:return 'size'
        source[i]=dict(zip([0]+fields,zip(*rows),strict=True))
    a,b=p['e'][0];l=own(a);r=own(b)
    typed=keypair(db,a,b)
    def unique(j):return len(set(typed(source[own(j)][j])))==len(source[own(j)][j])
    if not unique(b):
        if not unique(a):return 'many_to_many'
        a,b,l,r=b,a,r,l
    left=source[l];right=source[r]
    total=len(left[0])+len(right[0])
    if total>1500:return 'size'
    bundle=coded(typed(list(left[a])+list(right[b])))
    if bundle is None:return 'null_key'
    ids,vals=bundle
    n=len(left[a]);left_cols=[left[0],ids[:n]];right_cols=[right[0],ids[n:]]
    predicates=[];thresholds=[];operators=[]
    for tag,c,op,v in p['w']:
        raw=source[own(c)][c]
        x=v
        if all(type(z)in (int,float)for z in raw)and type(x)is str:
            try:x=float(x)
            except ValueError:pass
        if all(type(z)is str for z in raw)and type(x)is not str:
            x=db.conn.execute('SELECT CAST(? AS TEXT)',[x]).fetchone()[0]
        result=coded(list(raw)+[x])
        if result is None:return 'null_predicate'
        vec,_=result;target_cols=left_cols if own(c)==l else right_cols
        predicates.append((own(c)==l,len(target_cols)+4))
        target_cols.append(vec[:-1]);thresholds.append(vec[-1]);operators.append(CMP[op])
    simple=not(p['d']or p['g']or p['h']or p['o']or p['l'])and all(not a and c and not z for a,c,z in p['s'])
    count=not(p['d']or p['g']or p['h']or p['o']or p['l'])and p['s']==[[3,0,0]]
    fields=[];books=[]
    if simple:
        for _,c,_ in p['s']:
            result=coded(list(source[own(c)][c]))
            if result is None:return 'null_output'
            vec,book=result
            target_cols=left_cols if own(c)==l else right_cols
            fields.append((own(c)==l,len(target_cols)+4));target_cols.append(vec);books.append(book)
    def ref(j):return 't'+str(own(j))+'.'+db.cn(j)
    sql=('SELECT t'+str(l)+'.rowid,t'+str(r)+'.rowid FROM '+db.tn(l)+' AS t'+str(l)+' JOIN '
         +db.tn(r)+' AS t'+str(r)+' ON '+ref(a)+' = '+ref(b))
    params=[]
    if p['w']:
        sql+=' WHERE '+' AND '.join(ref(c)+' '+CMP[op]+' ?'for _,c,op,v in p['w'])
        params=[v for _,c,op,v in p['w']]
    before=Counter(db.conn.execute(sql,params).fetchall())
    full=execute(db,p)[0]if simple or count else None
    return dict(extra=extra,left=left_cols,right=right_cols,fields=fields,books=books,predicates=predicates,
                thresholds=thresholds,operators=operators,offset=total+1,expected=before,result=full,
                mode='count'if count else'project'if simple else'rows')
def emit(ws,b,h):
    n=len(b['left'][0]);m=len(b['right'][0])
    b['header']=h
    # First rows contain only the relation on the unique-key side.
    start=h+1;end=h+m;first=end+1;last=end+n
    ws.append([0,'=SUM(E'+str(first)+':E'+str(last)+')',None,None,None]+b['thresholds'])
    for row in zip(*b['right'],strict=True):
        ws.append([row[0],row[1],None,None,None,*row[2:]])
    width=max(len(b['left']),len(b['right']))+4
    b['width']=width
    for index,row in enumerate(zip(*b['left'],strict=True),first):
        i=str(index)
        lookup='B'+i+'+A$'+str(h)
        rng='B$'+str(start)+':B$'+str(end)
        link='=IF(COUNTIF('+rng+','+lookup+')=1,MATCH('+lookup+','+rng+',0),0)'
        def read(pair):
            side,j=pair;col=letter(j)
            if side:return col+i
            area=col+'$'+str(start)+':'+col+'$'+str(end)
            return 'IF(C'+i+'>0,INDEX('+area+',C'+i+'),0)'
        back='='+read((False,1))
        filters=['C'+i+'>0']
        for k,(pred,op)in enumerate(zip(b['predicates'],b['operators'],strict=True)):
            filters.append(read(pred)+op+letter(k+6)+'$'+str(h))
        yes='=IF(AND('+','.join(filters)+'),1,0)'
        body=[row[0],row[1],link,back,yes,*row[2:]]
        body.extend([None]*(width-1-len(body)))
        body.extend('=IF(E'+i+'=1,'+read(z)+',0)'for z in b['fields'])
        ws.append(body)
    return last+1
def decode(b,vals,formulas):
    rows=Counter();outputs=Counter()
    h=b['header'];start=h+len(b['right'][0])+1
    for index,l in enumerate(b['left'][0],start):
        i=str(index)
        check(all(k+i in formulas for k in ('C','D','E')),'link formulas')
        hit=vals['E'+i];check(hit in (0,1),'predicate output')
        if hit:
            r=vals['D'+i];check(type(r)is float and int(r)==r,'right row')
            rows[l,int(r)]+=1
            if b['mode']=='project':
                record=[]
                for j,book in enumerate(b['books']):
                    code=vals[letter(b['width']+j)+i]
                    check(code==int(code)and 1<=code<=len(book),'projection code')
                    record.append(book[int(code)-1])
                outputs[tuple(record)]+=1
    size=sum(rows.values())
    check(vals['B'+str(h)]==size,'summary')
    if b['mode']=='count':outputs[(size,)]=1
    return rows,outputs
def batch(pack,blocks):
    with tempfile.TemporaryDirectory(dir=pack,prefix='r4dev-')as td:
        work=Path(td);current=work/'sheet.xlsx'
        wb=xl.Workbook(write_only=True);ws=wb.create_sheet('Lookup')
        h=1
        for b in blocks:h=emit(ws,b,h)
        wb.save(current);wb.close()
        history=[];counts=[]
        for phase in range(3):
            out=work/('out'+str(phase));convert(pack,work,[current],out)
            dest=out/current.name
            vals,f=cells(dest);counts.append(len(f))
            history.append([decode(b,vals,f)for b in blocks])
            if phase==2:break
            wb=xl.load_workbook(dest,keep_links=False)
            for b in blocks:
                cell=wb.active.cell(b['header'],1)
                check(cell.value==(0 if phase==0 else b['offset']),'marker')
                cell.value=b['offset']if phase==0 else 0
            current=work/('repeat'+str(phase)+'.xlsx')
            wb.save(current);wb.close()
        check(len(set(counts))==1,'formula count')
        return history,counts[0]

def inspect(a,out):
    from r4q_main import audit
    check(a.split=='dev'and a.release is None,'development only')
    folder=a.run/a.split
    raw=(folder/'r4q_seal.json').read_bytes()
    check(sha(raw)==a.seal,'development forecast')
    seal=json.loads(raw)
    check(seal['protocol']==audit(a)and seal['split']=='dev','protocol')
    h=hashlib.sha256();pred=[]
    with gzip.open(folder/'private_predictions.gz','rb')as f:
        for line in f:
            h.update(line);pred.append(json.loads(line)['main'])
    check(h.hexdigest()==seal['predictions'],'predictions')
    src=opened(a);q=src.project();labels=src.labels()
    check(sha(canonical(q))==seal['data']['projection'],'input')
    selected=defaultdict(list)
    for i,p in enumerate(pred):
        if p and len(p['t'])==2:selected[q[i][0]].append(i)
    stats=Counter();declined=Counter();digest=hashlib.sha256();todo=[];size=0
    def send():
        history,n=batch(a.pack,todo)
        stats.update(batches=1,formulas=n)
        for b,one,two,three in zip(todo,*history,strict=True):
            row=one[0]==b['expected'];undo=three==one;empty=not two[0]
            full=b['mode']!='rows';result=full and b['result']==one[1]
            stats.update(extra=b['extra'],extra_ok=row and b['extra'],extra_logical=b['logical']and b['extra'],
                extra_complete=full and b['extra'],extra_full=result and b['extra'],
                extra_complete_and_logical=b['logical']and result and b['extra'],replayed=1,exact_row_pairs=row,undo=undo,empty=empty,
                nonempty=bool(one[0]),complete=full,complete_execution=result,
                filtered=bool(b['predicates']),filtered_ok=row and bool(b['predicates']),
                projection=b['mode']=='project',count=b['mode']=='count',
                logical=b['logical'],logical_and_rows=b['logical']and row,
                complete_and_logical=b['logical']and result)
            digest.update(canonical([row,undo,empty,full,result,b['logical']]))
    for k,ids in sorted(selected.items()):
        db=Database(src,k)
        for i in ids:
            p=pred[i];stats['proposals']+=1
            b=material(db,p)
            if type(b)is str:declined[b]+=1;continue
            try:ref=label(db.info,labels[i]['sql'])
            except Outside:ref=None
            b['logical']=p==ref
            width=len(b['left'][0])+len(b['right'][0])
            stats['rows']+=width
            todo.append(b);size+=width
            if size>=5000:
                send();todo=[];size=0
        db.close()
    if todo:send()
    src.close()
    check(stats['proposals']==stats['replayed']+sum(declined.values()),'coverage')
    rec=dict(development_only=True,source=a.seal,script=sha(Path(__file__).read_bytes()),stats=stats,
             declined=declined,trace=digest.hexdigest())
    print(write(out/'r4q_calc_typed.json',rec),rec)
