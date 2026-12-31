"""Synthetic execution checks without access to held-out questions or labels."""
import sqlite3
from collections import Counter
from r4q_ir import execute,label,validate,plan,expr,clause,Outside
from r4q_field import Field,FEATURES,CHANNELS
from r2q_vote import VoteVM
from sheet_split import check,write,sha
class Sample:
    def __init__(self):
        self.info={'table_names':['teams','games','scores'],
            'column_names_original':[(-1,'*'),(0,'team'),(0,'name'),(1,'game'),(1,'team'),(2,'game'),(2,'points')]}
        self.ids={0:[1,2],1:[3,4],2:[5,6]}
        self.conn=sqlite3.connect(':memory:')
        self.conn.executescript("""CREATE TABLE teams(team INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE games(game INTEGER PRIMARY KEY, team INTEGER);
CREATE TABLE scores(game INTEGER, points REAL);
INSERT INTO teams VALUES (1,'N'),(2,'S'),(3,'W');
INSERT INTO games VALUES (3,1),(4,1),(5,2),(6,3);
INSERT INTO scores VALUES (3,7),(4,8),(4,9),(5,6),(5,5),(6,1);""")
        self.conn.execute('PRAGMA query_only=ON')
    def tn(self,i):return self.info['table_names'][i]
    def cn(self,c):return self.info['column_names_original'][c][1]
def test(a):
    db=Sample()
    p=plan([0,1,2],[[1,4],[3,5]],[expr(0,2),expr(4,6),expr(3,0)],
        [clause(6,5,5)],False,[1],[clause(0,3,1,3)],['desc',4,6,0],2)
    truth=(('N',24.0,3),('S',11.0,2))
    for staged in (False,True):
        check(execute(db,p,staged)==(truth,'ok'),'three-way aggregate')
        check(execute(db,p,staged,True)==((),'ok'),'disconnect')
        check(execute(db,p,staged)==(truth,'ok'),'recovery')
    check(execute(db,plan([0],[],[expr(3,0)]))==(Counter({(3,):1}),'ok'),'row count')
    changes=[dict(e=[]),dict(e=[[1,2],[3,5]]),dict(e=[[1,4],[3,7]]),dict(s=[[8,1,0]]),
             dict(l=-1),dict(o=['sideways',4,6,0]),dict(w=[clause(6,8,3)])]
    for patch in changes:
        try:validate(dict(p,**patch),db.info)
        except Outside:continue
        else:raise ValueError('invalid accepted')
    db.conn.close()
    vm=VoteVM(a.deps);field=Field(vm)
    for i,k in enumerate(CHANNELS):
        for tag,x in FEATURES.items():check(field.ask(k,[tag])==x[i],'all field entries')
    packet=field.report();check(packet['before']==packet['undo']!=packet['after'],'rollback')
    rec=dict(staged=2,invalid=len(changes),packet=packet,vm=vm.details())
    print('checks',write(a.run/'r4q_check.json',rec))
