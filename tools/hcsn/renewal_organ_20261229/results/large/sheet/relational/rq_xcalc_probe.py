from rq_xcalc import stage,execute,record
import hashlib
import sqlite3
def test(pack):
    t=['text','real','text']
    c=sqlite3.connect(':memory:')
    c.execute("create table table_1_1(col0 text,col1 real,col2 text)")
    c.executemany("insert into table_1_1 values(?,?,?)",[('elm',3,'east'),('ash',4,'west'),('oak',5,'west')])
    g=[]
    for j in range(6):
     for cond in [[],[[2,0,'west']],[[1,1,4]],[[1,2,4]],[[2,0,'invalid']]]:
        sel=1 if j!=0 or any(c[0]==1 for c in cond)else 0
        q=(sel,j,cond)
        x=stage(c,'1-1',t,q)
        expect=execute(c,'1-1',t,q,True)
        g.append(dict(position=len(g),item=x,target=expect,admitted=True))
    v=dict(batches=0,formulas=0)
    record(g,v,hashlib.sha256(),pack,[])
    assert v['all']['exact']==v['all']['undone']==v['all']['empty_after']==30
    print(v)
