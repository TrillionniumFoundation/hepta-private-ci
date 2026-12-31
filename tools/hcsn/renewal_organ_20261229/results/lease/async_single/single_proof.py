"""Exact single-slot interval covers and finite witnesses for at most one blank edit."""
S=1<<80
# clean, one edit allowed, empty
E=[(S//2,(78*S+99)//100),(48*S//100,(83*S+99)//100),(S//2,S//2)]
DOUBLE=('0202121212021202121202020212020202020202202021202022',
        '02121202121202121212120212020212120212202')
def need(v,s):
    if not v:raise ArithmeticError(s)
def target(w):return int(('00'+w.replace('2',''))[-2:],2)
def blanks(w):
    b=[]
    for t in w:
        if t=='2':b[-1]+=1
        else:b.append(0)
    return b
def scaled(v):
    a,b=v.as_integer_ratio()
    need(S%b==0 and v>0,'coefficient')
    return a*(S//b)
def route(code,plan):
    y=plan['segments'][0][2]
    for low,high,out in plan['segments'][1:]:
        if code<low:break
        y=out
    return y
def cover(coeff,q,positive_last,edits,errbits=28):
    constants=[[scaled(y)for y in v]for v in coeff]
    eta=S>>errbits
    def step(box,t):
        lo,hi=box
        d,r=constants[int(t)]
        a,b=d*lo//S+r-eta,(d*hi+S-1)//S+r+eta
        need(S//4<a<=b<S,'raw bounds')
        return a,b
    def forward(box,w):
        for c in w:box=step(box,c)
        return box
    def options(kind):
        for x in ['0','1']:
            yield x+'2',kind
            if kind==1:
                for g in edits:yield x+'2'*g,0
    for kind in (0,1):
        for w,prev in options(kind):
            lo,hi=forward(E[prev],w)
            need(E[kind][0]<=lo<=hi<=E[kind][1],'inductive inclusion')
    def node(w,kind):
        a,b=forward(E[kind],w)
        return a>>(80-q),b>>(80-q),w,kind,target(w)
    def split(row):
        _,_,w,kind,y=row
        need(kind<2,'cannot split empty')
        yield node(w,2)
        for more,prev in options(kind):
            if not w and positive_last and len(more)==1:continue
            yield node(more+w,prev)
    rows=[node('',1)]
    for _ in range(2):
        rows=[v for r in rows for v in (split(r)if r[3]!=2 else [r])]
    for iteration in range(64):
        rows.sort()
        refine=set()
        for j,x in enumerate(rows):
            for i in range(j+1,len(rows)):
                y=rows[i]
                if y[0]>x[1]:break
                if x[-1]==y[-1]:continue
                if x[0]==x[1]==y[0]==y[1]:
                    return dict(pass_all=False,bits=q,code=x[0],ticks=[x[2],y[2]],
                                targets=[x[-1],y[-1]])
                refine.add(i if y[1]-y[0]>x[1]-x[0] else j)
        if not refine:break
        need(len(rows)<5000,'no finite cover at this resolution')
        rows=[v for i,r in enumerate(rows)for v in (split(r)if i in refine else [r])]
    else:raise ArithmeticError('incomplete refinement')
    groups=[];ticks=[]
    for a,b,w,kind,y in rows:
        if groups and groups[-1][2]==y:groups[-1][1]=max(groups[-1][1],b)
        else:
            need(not groups or a>groups[-1][1],'overlap')
            groups.append([a,b,y]);ticks.append(w)
    return dict(pass_all=True,bits=q,segments=groups,increasing_witnesses=ticks,leaves=len(rows),
                bin_count=len(groups),max_suffix_pulses=max(len(blanks(r[2]))for r in rows))
def jobs(coeff):
    out={}
    for name,types,q in [('omit',(0,),19),('duplicate',(2,),23),('either',(0,2),23)]:
        for positive in ([True]if name=='duplicate'else [True,False]):
            case=name+('_positive'if positive else '_all')
            yes=cover(coeff,q,positive,types)
            no=cover(coeff,q-1,positive,types)
            need(yes['pass_all'] and not no['pass_all'],'minimality')
            for w in yes['increasing_witnesses']+no['ticks']:
                g=blanks(w)
                need(sum(k!=1 for k in g)<=1 and set(g)<=set((1,*types)),'legal gaps')
                need(not positive or not g or g[-1]>0,'final gap')
            out[case]=dict(upper=yes,lower=no)
    return out
