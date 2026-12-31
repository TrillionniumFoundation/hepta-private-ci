"""Fixed grammar, query-only ephemeral SQLite. All values are parameters."""
import math,sqlite3,re
from babel.numbers import parse_decimal,NumberFormatError
from rq_frame import table_name
from sheet_split import check
AGG=('','MAX','MIN','COUNT','SUM','AVG')
REL=('=','>','<')
def cast(ty,z):
    check(type(z)in(str,float,int),'type')
    v=z.lower()if type(z)is str else z
    if ty=='real'and type(v)is str:
        try:v=float(parse_decimal(v,locale='en_US'))
        except NumberFormatError:
            g=re.search(r'[-+]?\d*\.\d+|\d+',v)
            check(bool(g),'non-numeric')
            v=float(g[0])
    if type(v)is not str:check(math.isfinite(v),'finite')
    return v
def plan(types,q):
    j,a,conds=q
    good=lambda x,y: type(x)is int and 0<=x<y
    check(good(j,len(types))and good(a,len(AGG))and 0<=len(conds)<=128,'selection')
    check(len({x[0]for x in conds})==len(conds),'repeat')
    clauses=[];args=[]
    for c,op,x in conds:
        check(good(c,len(types))and good(op,len(REL)),'operand')
        clauses.append('col'+str(c)+' '+REL[op]+' ?')
        args.append(cast(types[c],x))
    s='col'+str(j)
    return AGG[a]+'('+s+')'if a else s, (' WHERE '+' AND '.join(clauses))if clauses else '',args
def execute(conn,k,types,q,ids=False):
    if q is None:return None
    try:
        name=table_name(k)
        what,t,params=plan(types,q)
        def run(select):
            return [v for v, in conn.execute('SELECT '+select+' FROM '+name+t,params)]
        return (run(what),run('rowid'))if ids else run(what)
    except (ValueError,OverflowError,sqlite3.Error):
        return None
