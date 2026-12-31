"""Typed relational programs and two independent query shapes over real SQLite tables."""
import math,sqlite3
from collections import Counter
from sheet_split import canonical,check
AGG=('','MAX','MIN','COUNT','SUM','AVG')
CMP={2:'=',3:'>',4:'<',5:'>=',6:'<=',7:'<>'}
class Outside(ValueError):pass
def require(ok,label):
    if not ok:raise Outside(label)
def valid_num(x):return type(x)in (int,float)and math.isfinite(x)
def value(x):
    if valid_num(x):
        require(abs(x)<1e16,'value_range')
        return int(x)if x==int(x)else x
    require(type(x)is str and len(x)<=2048,'literal')
    return x
def target(s,c):
    require(type(c)is int and 0<c<len(s['column_names_original']),'column')
    return s['column_names_original'][c][0]
def expr(kind,index,distinct=False):
    return [kind,index,int(bool(distinct))]
def clause(index,op,x,kind=0):return [kind,index,op,value(x)]
def plan(tables,edges,select,where=(),distinct=False,group=(),having=(),order=(),limit=None):
    return dict(t=sorted(tables),e=sorted(sorted(pair)for pair in edges),s=list(select),w=sorted(where,key=canonical),
                d=int(bool(distinct)),g=sorted(group),h=sorted(having,key=canonical),o=list(order),l=limit)
def validate(p,s):
    t,e,sel,w,d,g,h,o,l=[p[k]for k in ('t','e','s','w','d','g','h','o','l')]
    require(1<=len(t)<=4 and len(set(t))==len(t),'table_count')
    require(all(type(i)is int and 0<=i<len(s['table_names'])for i in t),'table')
    require(len(e)==len(t)-1,'tree_size')
    seen={t[0]}
    for i in range(len(t)):
        for a,b in e:
            f,j=target(s,a),target(s,b)
            require(f in t and j in t and f!=j,'join_address')
            if f in seen or j in seen:seen.update((f,j))
    require(seen==set(t),'connectivity')
    def test(a,c,z=0):
        require(type(a)is int and 0<=a<6 and z in (0,1),'function')
        if c==0:require((a==3 or (a==0 and len(t)==len(sel)==1))and not z,'wildcard')
        else:require(target(s,c)in t,'scope')
    require(1<=len(sel)<=4 and d in (0,1),'columns')
    for a,c,z in sel:
        test(a,c,z)
        require(not z or a,'field_distinct')
    require(len(w)<=4 and len(h)<=2 and len(g)<=3,'scope_width')
    for a,c,op,v in w+h:
        test(a,c)
        require((a or c)and type(op)is int and op in CMP,'comparison')
        value(v)
    require(all(a==0 for a,c,op,v in w),'filter')
    require((not h or g)and all(target(s,c)in t for c in g),'group')
    if o:
        require(len(o)==4 and o[0]in ('asc','desc'),'order')
        test(*o[1:])
    require(l is None or type(l)is int and 0<l<=1000,'limit')
    return p
def unit(u):
    require(isinstance(u,list)and len(u)==3,'column_unit')
    a,c,z=u
    require(type(a)is int and type(c)is int and z in (True,False,None),'column_id')
    return expr(a,c,z)
def operand(u):
    require(isinstance(u,list)and len(u)==3 and not u[0]and u[2]is None,'arithmetic')
    return unit(u[1])
def literal(x):
    if type(x)is str and len(x)>=2 and x[0]in ('"',"'")and x[0]==x[-1]:x=x[1:-1]
    return value(x)
def conjuncts(items):
    require(not items or len(items)%2==1,'connective')
    for z,q in enumerate(items):
        if z%2:
            require(q=='and','or')
            continue
        neg,op,term,x,y=q
        require(not neg and op in CMP and y is None,'operator')
        a,c,d=operand(term);require(not d,'predicate_distinct')
        yield a,c,op,x
def label(s,sql):
    require(not any(sql.get(k)for k in ('intersect','union','except')),'set')
    tables=[]
    for key,idx in sql['from']['table_units']:
        require(key=='table_unit'and type(idx)is int,'derived')
        tables.append(idx)
    require(len(tables)==len(set(tables)),'self_join')
    edges=[];w=[];having=[]
    for items in (sql['from']['conds'],sql['where']):
        for a,c,op,x in conjuncts(items):
            if type(x)is list:
                aa,k,d=unit(x)
                require(not(a or aa or d)and op==2,'join_predicate')
                edges.append([c,k])
            else:w.append(clause(c,op,literal(x),a))
    distinct,columns=sql['select']
    fields=[]
    for outer,u in columns:
        a,c,d=operand(u)
        require(type(outer)is int and not (outer and a),'nested_aggregate')
        fields.append(expr(a or outer,c,d))
    group=[]
    for tag in sql['groupBy']:
        a,c,d=unit(tag)
        require(not(a or d),'complex_group')
        group.append(c)
    for a,c,op,x in conjuncts(sql['having']):having.append(clause(c,op,literal(x),a))
    order=[]
    if sql['orderBy']:
        direction,keys=sql['orderBy']
        require(len(keys)==1,'order_keys')
        order=[direction,*operand(keys[0])]
    return validate(plan(tables,edges,fields,w,distinct,group,having,order,sql['limit']),s)
def check_cols(p,db):
    s=db.info
    cols={c for a,c,d in p['s']if c}
    cols.update(c for a,c,op,v in p['w']+p['h']if c)
    cols.update(p['g'])
    if p['o']and p['o'][2]:cols.add(p['o'][2])
    if p['s']==[[0,0,0]]:cols.update(db.ids[p['t'][0]])
    return sorted(cols)
def render(db,p,steps=False,disconnect=False):
    s=db.info
    validate(p,s)
    def raw(c):
        i=target(s,c)
        return 't'+str(i)+'.'+db.cn(c)
    def table(i):return db.tn(i)+' AS t'+str(i)
    def col(c):return 'x'+str(c)if steps else raw(c)
    t=p['t'];e=p['e']
    seen={t[0]};source=table(t[0])
    while len(seen)<len(t):
        a,b=next((a,b)for a,b in e if (target(s,a)in seen)!=(target(s,b)in seen))
        nxt=target(s,a)if target(s,b)in seen else target(s,b)
        source+=' JOIN '+table(nxt)+' ON '+('0 AND 'if disconnect and len(seen)==1 else '')+raw(a)+' = '+raw(b)
        seen.add(nxt)
    def ref(a,c,z=0):
        name=col(c)if c else '*'
        if not a:return name
        return AGG[a]+'('+('DISTINCT 'if z else '')+name+')'
    params=[]
    def terms(clauses):
        out=[]
        for a,c,op,v in clauses:
            out.append(ref(a,c)+' '+CMP[op]+' ?')
            params.append(value(v))
        return ' AND '.join(out)
    where=' WHERE '+terms(p['w'])if p['w']else ''
    projections=','.join(ref(*x)for x in p['s'])
    prefix=''
    if steps:
        fields=check_cols(p,db)
        load=','.join(raw(j)+' AS x'+str(j)for j in fields)or '1 AS row_marker'
        prefix='WITH combined AS MATERIALIZED (SELECT '+load+' FROM '+source+'), filtered AS MATERIALIZED (SELECT * FROM combined'+where+') '
        source='filtered';where=''
    sql=prefix+'SELECT '+('DISTINCT 'if p['d']else '')+projections+' FROM '+source+where
    if p['g']:sql+=' GROUP BY '+','.join(col(c)for c in p['g'])
    if p['h']:sql+=' HAVING '+terms(p['h'])
    if p['o']:sql+=' ORDER BY '+ref(*p['o'][1:])+' '+p['o'][0].upper()
    if p['l']is not None:sql+=' LIMIT ?';params.append(p['l'])
    return sql,params
def execute(db,p,steps=False,disconnect=False):
    if p is None:return None,'abstain'
    ticks=0
    def budget():
        nonlocal ticks
        ticks+=1
        return int(ticks>600)
    try:
        sql,params=render(db,p,steps,disconnect)
        db.conn.set_progress_handler(budget,10000)
        ans=db.conn.execute(sql,params).fetchmany(5001)
        if len(ans)>5000:return None,'size'
        return (tuple(ans)if p['o']else Counter(ans)),'ok'
    except (ValueError,sqlite3.Error,OverflowError):return None,'budget'if ticks>600 else 'invalid'
    finally:db.conn.set_progress_handler(None,0)
