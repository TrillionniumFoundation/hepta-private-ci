"""Second scoring path. Rebuild typed schema and queries without rq_sql or rq_judge."""
import re,json,math
from collections import Counter
from babel.numbers import parse_decimal
from rq_main import ARMS
from rq_frame import db,parse,frame
from sheet_split import sha,check,write
def canonical(x):
    j,a,parts=x
    return (j,a,sorted(set((v,op,str(s).lower())for v,op,s in parts)))
def run(conn,table,types,pred):
    if pred is None:return None
    try:
        index,f,args=pred
        check(type(index)is int and 0<=index<len(types)and type(f)is int and 0<=f<6,'index')
        check(len({c for c,_,_ in args})==len(args),'column')
        fields=[f'"col{i}"'for i in range(len(types))]
        where=[];params={}
        for col,op,x in reversed(args):
            check(type(col)is int and 0<=col<len(fields)and type(op)is int and 0<=op<3,'clause')
            symbol=['==','>','<'][op]
            if isinstance(x,str):
                x=x.lower()
                if types[col]=='real':
                    try:x=float(parse_decimal(x,locale='en_US'))
                    except ValueError:x=float(next(iter(re.findall(r'[-+]?\d*\.\d+|\d+',x))))
            if not isinstance(x,str):check(math.isfinite(x),'number')
            label='var'+str(col);params[label]=x
            where.append('('+fields[col]+symbol+':'+label+')')
        fn=['','max','min','count','sum','avg'][f]
        sql=' from "' + table + '"'+(' where '+' and '.join(where)if where else '')
        points=conn.execute('select '+fn+'('+fields[index]+')'+sql,params).fetchall()
        rows=conn.execute('select _rowid_'+sql,params).fetchall()
        return points,rows
    except (ValueError,OverflowError,StopIteration):
        return None
def independent(a,h):
    seal=(a.out/'rq_seal.json').read_bytes()
    check(sha(seal)==a.pin,'seal')
    info=json.loads(seal)
    check(info['protocol']==h and info['partition']==a.split,'protocol')
    b=(a.out/'private_predictions.json').read_bytes()
    check(info['predictions']==sha(b),'predictions')
    obs=json.loads(b)
    ts,q,fr,meta=frame(a.data,a.split)
    check(info['data']==meta,'frame')
    t,raw,refs=parse(a.data,a.split,True)
    check(t==ts and q==raw,'pair')
    conn,pin=db(a.data,a.split)
    schemas={};tot={key:{arm:[0]*7 for arm in ARMS}for key in ['all','clean']}
    for (k,txt),z,(group,clean),res in zip(q,refs,fr,obs,strict=True):
        tab='table_'+k.replace('-','_')
        check(re.fullmatch(r'table_[0-9_]+',tab),'name')
        if tab not in schemas:
            specs=conn.execute('pragma table_info("'+tab+'")').fetchall()
            check([a[1]for a in specs]==['col'+str(i)for i in range(len(specs))],'heading')
            schemas[tab]=[a[2].lower()for a in specs]
        types=schemas[tab]
        check(types==t[k]['types'],'schema')
        goal=[z['sel'],z['agg'],z['conds']]
        reference=run(conn,tab,types,goal)
        for arm in ARMS:
            output=res[arm]
            value=run(conn,tab,types,output)
            logical=output is not None and canonical(output)==canonical(goal)
            good=value is not None and reference is not None
            den=good and value[0]==reference[0]
            ok=den and logical
            rows=good and value[1]==reference[1]
            for name in ('all','clean')if clean else ('all',):
                count=tot[name][arm]
                for i,b in enumerate((True,output is not None,logical,den,ok,rows,value is not None)):
                    count[i]+=int(b)
    conn.close()
    names=['n','issued','logical','execution','joint','rows','evaluated']
    report=dict(seal=a.pin,protocol=h,split=a.split,database=pin,fields=names,table=tot)
    print(write(a.out/'rq_secondary.json',report))
    print(tot['clean']['clock'])
