"""Join a sparse role edit with value-aware or schema-only condition proposals."""
from pathlib import Path
from hashlib import sha256
import sys,json,tempfile
import numpy as np

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
SCHEMA=ENGINE/'table_where'
WRITER=ENGINE/'table_writer'
LOCK=(HERE/'FROZEN.json').read_bytes()


def need(x):
    if not x:
        raise ValueError('table impact mismatch')


for name,pin in json.loads(LOCK).items():
    need(sha256((HERE/name).read_bytes()).hexdigest()==pin)
for name,pin in json.loads((SCHEMA/'FROZEN.json').read_bytes()).items():
    need(sha256((SCHEMA/name).read_bytes()).hexdigest()==pin)

sys.path.insert(0,str(SCHEMA))
from where import Reader,Visible
from table_writer.roles import N,identity,project,locate

tempfile.tempdir=str(HERE)
sys.path.insert(0,str(SCHEMA))

ARMS=('parent','edit','force','edit_fixed','force_fixed')
FAMILIES=('headers','visible')
EDGES=((0,1),(0,2),(0,3),(0,4),(3,1),(4,2),(1,2))


def chosen():
    proposal=json.loads((WRITER/'WRITES.json').read_bytes())
    choice=json.loads((WRITER/'SELECTION.json').read_bytes())
    w=np.zeros((N,6),dtype='i1')
    for i in choice['options']['zero_any_loss']['best']['active']:
        j=proposal['edits'][i]['row']
        w[j]=proposal['weights'][j]
    need(w.shape==(14,6) and np.count_nonzero(w)==1 and w[2,2]==4)
    w.flags.writeable=False
    return w


class Joint:
    def __init__(self):
        self.reader=Reader()
        self.w=chosen()
        self.matrix=identity(self.w)

    def operators(self,q,h,t):
        m=self.reader.base
        try:
            j,a=m.encode(q,h,t)
        except ValueError:
            return -1,False,0,(-1,-1,-1)
        op=m.read(a,'hia48')
        r,i=locate(q,h,t,j)
        if r!=2:
            return j,False,0,(op,op,op)
        z=project(a,r,i,self.w)
        step=int(z[i,2]-a[i,2])
        need(step==min(4,16-int(a[i,2])) and np.count_nonzero(z!=a)==int(step!=0))
        edited=m.read(z,'hia48')
        return j,True,step,(op,edited,2)

    def join(self,q,h,t,prior,ops,index=None):
        result={}
        for op in ops:
            if op not in result:
                result[op]=self.reader.extract(q,h,t,op,prior,index,'hia48')
        a,b,c=(result[k] for k in ops)
        for row in (b,c):
            if (row[0] in (1,2,4,5))==(a[0] in (1,2,4,5)):
                need(row[1:]==a[1:])
        return a,b,c,(b[0],*a[1:]),(c[0],*a[1:])

    def propose(self,q,h,t,rows=None):
        j,trigger,delta,ops=self.operators(q,h,t)
        idx=rows if rows is None or isinstance(rows,Visible) else Visible(h,t,rows)
        return dict(zip(ARMS,self.join(q,h,t,j,ops,idx),strict=True))
