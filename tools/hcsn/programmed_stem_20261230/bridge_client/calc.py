"""Calc consumer for the pinned HTRBR001 lab fixture. No supplied formula strings."""
import base64,hashlib,json,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'table_bridge'
sys.path[:0]=[str(SRC),str(HERE.parent/'sheet_organ')]
from wire import parse,solve,NONE,require
from office import calc,document,store

def col(i):
    return ('' if i<26 else 'A')+chr(65+i%26)


def expression(key,task):
    q,a,b=task
    op,out,k,f,cmp,v,rank,x,y=a
    if NONE in (a,b) or a!=b:return {}
    # Eight flags, prefix positions, first occurrence of each key, selected rows.
    form={}
    def cell(offset,j=0):return col(offset+j)+str(key+2)
    def fact(c,j):return '$'+'ABCD'[c]+'$'+str(j+2)
    def add(off,s,j=0):
        require(cell(off,j) not in form)
        form[cell(off,j)]='='+s
    def flags(j):return cell(5,j)
    def pos(j):return cell(13,j)
    def first(j):return cell(21,j)
    def hit(j):return cell(29,j)
    def tally(fn,n=8):return '+'.join(fn(i) for i in range(n)) or '0'
    def at(t,field):
        return tally(lambda i:f'IF({fact(0,i)}={t};{flags(i)}*{field(i)};0)')
    for i in range(8):
        cond='1' if f<0 else 'IF('+fact(f,i)+'=><'[cmp]+str(v)+';1;0)'
        add(5,cond,i)
        add(13,tally(flags,i+1),i)
    if op>=4:
        add(40,at(x,pos))
        if op==6:
            add(41,at(y,pos))
            add(42,at(x,lambda i:fact(k,i)))
            add(43,at(y,lambda i:fact(k,i)))
            add(38,'IF('+cell(40)+'*'+cell(41)+'>0;0;3)')
            add(39,f'IF({cell(38)}=0;ABS({cell(42)}-{cell(43)});0)')
            return form
    for i in range(8):
        if op<=1:
            old=tally(lambda j:f'IF({fact(k,j)}={fact(k,i)};{flags(j)};0)',i)
            add(21,f'IF(({old})=0;{flags(i)};0)',i)
            cmp='><'[op]
            better=tally(lambda j:f'IF({fact(k,j)}{cmp}{fact(k,i)};{first(j)};0)')
            test=f'({better})={rank-1}'
        elif op==2:test=f'{pos(i)}={rank}'
        elif op==3:test=f'{pos(i)}={pos(7)}+1-{rank}'
        else:
            delta='+1' if op==4 else '-1'
            test=f'AND({cell(40)}>0;{pos(i)}={cell(40)}{delta})'
        add(29,f'IF({test};{flags(i)};0)',i)
    add(37,tally(hit))
    add(38,f'IF({cell(37)}=0;3;IF({cell(37)}=1;0;4))')
    projection=tally(lambda j:hit(j)+'*'+fact(out,j))
    add(39,f'IF({cell(38)}=0;{projection};0)')
    return form


def execute():
    data=base64.b64decode((SRC/'PAYLOAD.base64').read_bytes().strip(),validate=True)
    rows,tasks=parse(data,bytes.fromhex('07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273'))
    formulas={}
    for i,t in enumerate(tasks):
        s=expression(i,t)
        require(not (formulas.keys()&s.keys()))
        formulas.update(s)
    # Change the ties, including one at the maximum. Two team assignments and all row positions also change.
    def changed():
        order=(5,4,3,7,2,1,0,6)
        for i in order:
            who,team,score,year=rows[i]
            yield (who,{104:13,102:11}.get(who,team),{108:0,101:100,106:100}.get(who,score),year)
    later=tuple(changed())
    zero=tuple((x,t,0,y) for x,t,_,y in rows)
    checks=0
    def read(doc,sheet,facts):
        nonlocal checks
        doc.calculateAll()
        require(sheet.getCellRangeByName('A2:D9').getDataArray()==facts)
        for name in formulas:
            c=sheet.getCellRangeByName(name)
            require(c.getType().value=='FORMULA' and c.getError()==0)
            checks+=1
        values=[]
        for j,(q,a,b) in enumerate(tasks):
            e=sheet.getCellByPosition(38,j+1)
            u=sheet.getCellByPosition(39,j+1)
            if NONE in (a,b) or a!=b:
                require(e.getType().value==u.getType().value=='EMPTY')
                result=(1 if NONE in (a,b) else 2,0)
            else:
                result=(e.getValue(),u.getValue())
            if result!=solve(facts,a,b):raise ValueError((j,result,solve(facts,a,b)))
            values.append([q,*map(int,result)])
        return values
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder=Path(tmp)
        with calc(folder) as desk:
            snapshots=[]
            for step,facts in enumerate((rows,later,zero,rows)):
                path=folder/(str(step)+'.ods')
                prev=folder/(str(step-1)+'.ods') if step else None
                with document(desk,prev) as (doc,sheet):
                    if not step:
                        for k,v in formulas.items():sheet.getCellRangeByName(k).setFormula(v)
                    else:require(read(doc,sheet,before)==snapshots[-1])
                    sheet.getCellRangeByName('A2:D9').setDataArray(facts)
                    snapshots.append(read(doc,sheet,facts))
                    before=facts
                    store(doc,path)
            with document(desk,path) as (doc,sheet):
                require(read(doc,sheet,rows)==snapshots[0]==snapshots[-1])
            require(not desk.getComponents().hasElements())
        require(json.loads((SRC/'EXPECTED.json').read_bytes())==snapshots[0])
    require(not folder.exists())
    return dict(engine='LibreOffice Calc',source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        packets=1,formula_count=len(formulas),formula_checks=checks,reads=8,
        filtered_at_client=sum(NONE in (a,b) or a!=b for _,a,b in tasks),snapshots=snapshots,
        reopened=4,restored=True,removed=True,personal_documents_opened=0)

if __name__=='__main__':
    print(json.dumps(execute(),sort_keys=True,indent=1))
