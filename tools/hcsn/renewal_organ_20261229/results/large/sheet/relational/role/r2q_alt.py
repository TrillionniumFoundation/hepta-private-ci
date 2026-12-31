"""Second execution path. This checks counts from a separately written query compiler."""
import gzip,hashlib,json,re
from rq_alt import canonical,run
from r2q_policy import ARMS
from r2q_judge import audit
from sheet_split import sha,write,check
def second(a,h):
    path,t,q,fr,meta,refs,conn,pin=audit(a,h)
    schemas={};tot={key:{arm:[0]*7 for arm in ARMS}for key in ['all','clean']}
    acc=hashlib.sha256()
    with gzip.open(path,'rb')as stream:
        for (k,txt),z,(group,clean),line in zip(q,refs,fr,stream,strict=True):
            acc.update(line);res=json.loads(line)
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
            prior=None;value=None
            for arm in ARMS:
                output=res[arm]
                if output!=prior:
                    value=run(conn,tab,types,output)
                    prior=output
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
    check(acc.hexdigest()==json.loads((a.out/'r2q_seal.json').read_bytes())['predictions'],'readback')
    names=['n','issued','logical','execution','joint','rows','evaluated']
    report=dict(seal=a.pin,protocol=h,split=a.split,database=pin,fields=names,table=tot)
    print(write(a.out/'r2q_secondary.json',report))
    first=json.loads((a.out/'r2q_result.json').read_bytes());count=0
    for key in ('seal','protocol','split','database'):check(first[key]==report[key],'same projection')
    for s,v in tot.items():
        for arm,values in v.items():
            for name,number in zip(names,values,strict=True):
                check(first['table'][s][arm][name]==number,'scorers')
                count+=1
    print(count)
