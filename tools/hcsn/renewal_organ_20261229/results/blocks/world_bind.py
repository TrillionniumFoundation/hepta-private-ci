"""Bounded axis binding for visible English instructions. Direct signed role and selector weights."""
from pathlib import Path
import sys,math,re,json
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import height_parser as old
from world_parser import at,ctx,hit,direct,read,mask,run
from world_roles import ALIASES,MARK,NUM,ORD,VERBS,LINK,UNITS,VECTORS,count,tokens,identities,build
from blank_shape import blank_plan,raw_plan
WEIGHTS={
 'object':('first preceded_by_move immediate_verb marked early mentioned_loc quantity link_before fronted moved_attr refers_earlier one',
           (14,14,6,4,6,-10,-26,-6,24,-8,4,-7)),
 'relation':('prefix close next_to_anchor compound pos_in_clause same_direction_after edge_rel object_qualifier approaching adverb away one',
           (6,8,4,8,8,8,6,-14,-12,-20,-10,-7)),
 'axis':('near_anchor explicit_alignment offset_count named same_clause cross_anchor intervening directed opposite end weak one',
           (12,14,8,6,12,-16,-6,8,6,2,-20,-11)),
 'place':('on_top atop stack supporting place_verb direct vertical_word plane edge_object low orient one',
           (18,22,16,8,4,4,8,-40,-18,-14,-8,-13)),
 'mix':('two between pair align line equal layer offset plural subject_inside fronts one',
           (6,16,8,-8,-6,12,8,-8,6,-28,-12,-15))}
def tables(weights=None):
    from world_roles import dot
    return {k:tuple(dot(w,x)for x in range(4096)) for k,(_,w)in (weights or WEIGHTS).items()}
G=tables()
XWORDS={'column','columns','vertically','vertical','longitude','col','x'}
ZWORDS={'row','rows','horizontally','horizontal','latitude','level','z'}
UN=UNITS|{'row','rows','column','columns','gaps','width','widths','step','steps','grid','degrees','levels','level','squares','intervening','empty','half','halves'}
BOTH={'corner','diagonal','diagonally','ne','se','sw','nw','catty','kitty','cattycorner','cattywampus','touching'}
DIR=dict(VECTORS,downwards=(0,-1),upward=(0,1),downward=(0,-1),upwards=(0,1),
         ne=(1,1),se=(1,-1),nw=(-1,1),sw=(-1,-1),underneath=(0,-1),tops=(0,1),bottoms=(0,-1))
ADDVERBS=VERBS|{'moving','putting','locate','bring','set','tuck','lay','attach','stick','positioning','replace','placing','insert','push','rest','wedge','add','use'}
EXTRA={'chrysler':8,'nvdia':9,'nyidia':9,'nividia':9,'heinkin':5,'totyota':17,'targer':15,'essco':4,
      'starbuck':13,'macdonald':7,'mcdonald':7,'micky':7,'stellaartois':14}
@lru_cache(maxsize=4096)
def typo(x):
    if x in ALIASES:return ALIASES[x]
    if x in EXTRA:return EXTRA[x]
    if len(x)<5 or x in ADDVERBS|set(DIR)|MARK|UN:return None
    def near(v):
        if abs(len(v)-len(x))>1:return False
        if len(v)==len(x):
            q=[j for j,(l,r)in enumerate(zip(x,v))if l!=r]
            return len(q)==1 or len(q)==2 and q[0]+1==q[1]and x[q[0]]==v[q[1]]and x[q[1]]==v[q[0]]
        p,q=(v,x)if len(v)<len(x)else (x,v)
        return any(q[:i]+q[i+1:]==p for i in range(len(q)))
    ids={z for v,z in ALIASES.items()if len(v)>=5 and near(v)}
    return next(iter(ids)) if len(ids)==1 else None
def parse(s):
    s=re.sub(r"(?i)\b(?:mac|mc)\s*donald(?:\s*['’]?s)?\b","mcdonalds",s)
    s=re.sub(r"(?i)\b(one|two|three|four|five|six|seven|eight|\d+) and (?:a |one )?half\b",r"\1 plus_half",s)
    return tokens(s)
def qty(t,j):
    if not count(t[j]):return False
    p=at(t,j-1);q=at(t,j+1)
    if p in MARK and q not in UN-MARK:return False
    return bool((q in UN and (q not in MARK or p not in ADDVERBS))or q in ('away','clockwise','further','more','plus','spaces','spots','additional','intervening') or
                q in ('to','above','below','up','down','left','right') and p in ('down','up','left','right','another','over','then') or
                q in ('of',)and at(t,j+2)=='the'and t[j]=='one')
def entities(t,kind,n):
    if kind=='logo':return [(j,k)for j,x in enumerate(t)if (k:=typo(x))is not None and k<n]
    ids=identities(t,kind,n)
    return [(j,k)for j,k in ids if not qty(t,j)or (j,k)==ids[0]and (j==0 or at(t,j-1)in MARK|ADDVERBS)]
def source(t,ids,g):
    def sc(z):
        j,x=z
        l=ctx(t,j,-4,0);r=ctx(t,j,1,4)
        prev=max((i for i,k in ids if i<j),default=-1)
        clause=t[prev+1:j]
        front=prev>=0 and (hit(clause,ADDVERBS-{'turn','rotate'})or 'will'in clause or 'should'in clause) and not hit(t[:ids[0][0]],ADDVERBS-{'turn','rotate'})
        verb=max((k for k in range(max(0,j-5),j)if t[k]in ADDVERBS),default=-1)
        action=verb>=0 and not hit(t[verb+1:j],LINK-{'with'}) and not any(verb<i<j for i,k in ids)
        return run(g,'object',j==ids[0][0],action,at(t,j-1)in ADDVERBS,at(t,j-1)in MARK or at(t,j+1)in MARK,
          j<5,hit(l,LINK-{'with','to'})and not action,qty(t,j),prev>=0 and hit(l,LINK),front,
          at(t,j+1)=="'s",sum(k==x for _,k in ids)>1),-j
    return max(ids,key=sc)
def measure(t,k,ids):
    blocked={i for i,x in ids}
    for j in range(k-1,max(-1,k-9),-1):
        x=t[j]
        if j in blocked or x in DIR or x in ('then',',',';','.'):break
        if x=='half':
            if at(t,j-1)=='plus'and count(at(t,j-2)):return .5+count(at(t,j-2))
            return .5
        if x in ('quarter','fourth','tad','slight','slightly','bit','little'):return .33
        if x in ('couple','few'):return 2
        n=count(x)
        if n and n<=10:return n+int(hit(t[j:k],('empty','intervening','gap')))
    for j in range(k+1,min(len(t),k+6)):
        x=t[j]
        if j in blocked or x in DIR or x in (',','then',';','.'):break
        if count(x)and at(t,j+1)in UN:
            return min(10,count(x))+int(hit(ctx(t,j,1,5),('gap','intervening','empty')))
    return 1.
def pair(t,k,refs,axis=False):
    after=[(j,h)for j,h in refs if k<j]
    before=[(j,h)for j,h in refs if k>j]
    if before:
        j,h=before[-1]
        if "'s"in t[j+1:k]or k-j<=2 and (not after or at(t,k+1)in ('edge','corner','side','face')):return j,h
    if after:return after[0]
    return before[-1]if before else (-1,-1)
def pack(i,op,a,b,d,q):
    return i,op,tuple(tuple(max(-512,min(511,round(p[k]*128)))for p in (a,b,d,q))for k in range(3))
def grid(b,kind):
    return kind=='digit'or all(abs(p[1]-.1)<=1/256+.0001 for p in b)
def infer(row,base,variant='bind',g=G):
    b=row['board'];kind=row['decoration'];s=row['side']
    if kind=='blank':
        if variant=='no_shape':return old.plan(row,base)
        return (raw_plan if variant=='raw_shape'else blank_plan)(row,base)
    flat=grid(b,kind)
    t=parse(row['text'])
    ids=entities(t,kind,len(b))
    if not ids:return old.plan(row,base)
    y,i=source(t,ids,g)
    refs=[(j,h)for j,h in ids if i!=h]
    u=1/6 if flat else s
    floor=min(v[1]for v in b);q=b[i]
    motion=t[y+1:]
    unique=list(dict.fromkeys(h for _,h in refs))
    amid=t.index('between') if 'between'in t else -1
    if not refs:
        if not flat:return old.plan(row,base)
        absolute=hit(motion,('edge','corner','table','boundary','board','map','mat','surface','grid','corners','screen','center','centre'))
        if absolute:
            pos=[None,floor,None]
            for axis in (0,2):
                vect={w:v[axis//2]for w,v in DIR.items()if v[axis//2]}
                l=[j for j in range(y+1,len(t))if t[j]in vect]
                if not l:continue
                k=l[-1];a=vect[t[k]]
                if 'middle'in motion and len(l)==2 and at(t,l[0]+1)=='and':continue
                inner=any(vect[t[h]]==-a for h in l[:-1])
                n=measure(t,l[0],ids)if inner else 0
                if 'from'in ctx(t,k,-5,0):
                    atfrom=max(h for h in range(k)if t[h]=='from')
                    n=measure(t,atfrom,ids)
                pos[axis]=a*(1-n*u)
            return pack(i,6,q,q,[x or 0. for x in pos],q)
        d=[0.,0.,0.]
        for k in range(y+1,len(t)):
            if t[k]in DIR:
                for axis,v in zip((0,2),DIR[t[k]]):
                    if v:d[axis]=u*v*measure(t,k,ids)
        if any(d):return pack(i,4,q,q,d,q)
        return old.plan(row,base)
    # Score a direction together with its anchor token. A position after the name
    # may refer to the named edge; a phrase before it can describe the moving edge.
    choices=[[],[],[]];fixed=[[],[],[]]
    explicit=set();vertical=[]
    firstj=refs[0][0]
    for k,x in enumerate(t):
        if x not in DIR and x not in XWORDS|ZWORDS and x not in ('atop','on','onto','stack','stacked'):continue
        if k<y and firstj>y:continue
        j,h=pair(t,k,refs)
        if j<0:continue
        a=ctx(t,k,-4,0);p=ctx(t,k,1,6);joint=t[min(j,k):max(j,k)+1]
        a0=at(t,k-1);p0=at(t,k+1)
        on_top=x=='top' and (a0 in ('on','onto','at')or hit(a[-3:],('on','onto','stacked')))
        orient=hit(p[:3],('corner','edge','face','side','sides','corners','edges','right','left'))
        verticalword=x in ('over','atop','above','up','higher')
        ison=x in ('on','onto')and not hit(p[:4],DIR) and not hit(p[:4],XWORDS|ZWORDS)
        if x in ('on','onto','top','atop','above','stack','stacked','over','up','higher'):
            z=run(g,'place',on_top,x=='atop',x in ('stack','stacked')or hit(a,{'stack','tower'}),b[h][1]>=floor+.5*s,
                hit(a,ADDVERBS-{'turn','rotate'}),x=='above'and hit(a,{'directly','vertically','straight'})or ison,verticalword or ison,
                flat,orient,hit(p[:3],{'below','under','edge','row','bottom'}),hit(joint,{'left','right','next','side','against','front','behind'}))
            if ison:z+=6
            if z>0:vertical.append((z,-abs(j-k),k,h))
        if x in XWORDS|ZWORDS:
            axis=0 if x in XWORDS else 2
            scope=ctx(t,k,-4,6)
            related=hit(scope,('same','aligned','align','horizontally','vertically','in','with','as','line','directly','even','level'))
            if p0 in DIR or (k>0 and qty(t,k-1)):continue
            if hit(t[k+1:j],DIR):continue
            if not related and x in ('level','rows','columns'):continue
            s0=run(g,'axis',abs(j-k)<=6,related,False,True,not hit(joint,{',',';','.'}),False,False,False,False,j>=len(t)-4,False)
            fixed[axis].append((s0,k,h,0))
            if related:explicit.add(axis)
            continue
        if x not in DIR:continue
        has_other=hit(a[-2:]+p[:2],BOTH|{'top','bottom','left','right','upper','lower'})
        edge=hit(p[:3],{'edge','face','corner','edges','corners','side','sides'})
        touching=hit(t[k+1:j],{'meet','meets','touch','touches','facing','faces','against','touching','with','aligns','aligned'})
        inverse=(k<j and edge and touching and ("'s"not in a or y>=k-4))
        adv=(x=='up' and (a0=='pick' or p0 in ('against','until','to','so','the','and')and k<=y+2))or (x in ('left','right')and p0 in ('above','over','under','behind','on','below','next','beside','at','up','down','against','in'))
        motionword=hit(t[k+1:j],('until','then','so','now','into','such')) and not hit(p[:2],LINK)
        if on_top and not flat:continue
        if x=='over'and (p0 in ('to','and','until') or hit(joint,{'left','right','below','above'})):continue
        if adv:continue
        past=k>j
        sd=run(g,'relation',not past,abs(j-k)<=5,hit(p[:3],LINK) or hit(a[-2:],LINK),
            has_other,not hit(joint,{'then','.',','}),past and ("'s"in a or edge),edge and not inverse,
            k<y and j>y,motionword,adv,abs(j-k)>9)
        for axis,v in zip((0,2),DIR[x]):
            if not v:continue
            mult=measure(t,k,ids)
            if x in ('left','right','up','down') and p0 in ('a','one') and at(t,k+2)in ('bit','little','tad'):mult=.4
            if (x=='above'or x=='below')and ('intervening'in p or 'intervening'in t[k+1:k+10]):
                nums=[count(a)for a in t[k+1:k+9]if count(a)]
                if nums:mult=nums[0]+1
            if inverse:v=-v
            dst=run(g,'axis',abs(j-k)<=6,False,mult!=1,True,not hit(joint,{',',';','.'}),False,
                hit(joint,{'and','then','until'}),p0 in LINK or a0 in LINK,inverse,j>=len(t)-4,motionword)
            choices[axis].append((sd+dst,k,h,v*mult))
    selected=[max(z)if z else None for z in choices]
    bestref=refs[0][1]
    opts=[z for z in selected if z and z[0]>0]
    if opts:bestref=max(opts)[2]
    # Resolve two-anchor composition. Conjunctive coordinates need not share a referent.
    two=len(unique)>1
    eq=hit(t,('equidistant','equidistantly','straddle','straddles','straddling','spans','across','bridging','bridge'))
    mid=run(g,'mix',two,amid>=0,hit(t,('pair','both','middle')),bool(explicit),hit(t,('row','column')),
        eq,vertical,hit(t,UN-{'block','box'}),hit(t,('blocks','logos','towers')),amid>firstj and at(t,amid+1)in ('it','this'),
        hit(t,('from','except','beyond')))
    if amid>firstj and at(t,amid+1)in ('it','this') and two:
        first,second=(b[unique[j]]for j in range(2))
        return pack(i,1,first,second,[a-k for a,k in zip(first,second)],q)
    if vertical:
        z,_,k,h=max(vertical)
        if z>0 and (z>=4 or not opts):
            if two and mid>0 and variant!='no_pair':
                candidates=[v for j,v in refs if j>k]
                if len(set(candidates))>=2:return pack(i,3,b[candidates[0]],b[candidates[-1]],[0,s,0],q)
            return pack(i,1,b[h],b[h],[0,s,0],q)
    if two and mid>0 and variant!='no_pair':
        after=list(dict.fromkeys(h for j,h in refs if j>amid))
        first,second=(b[j]for j in (after if len(after)>=2 else unique)[:2])
        if not explicit:return pack(i,2,first,second,[0.,0.,0.],q)
    a=list(b[bestref]);d=[0.,0.,0.]
    if two and not explicit and selected[0]and selected[2] and selected[0][2]!=selected[2][2]:
        # Two directional descriptions may refer to one adjacent and one far landmark.
        original=tuple(selected)
        for axis in (0,2):
            score,k,h,v=original[axis]
            companion=original[2-axis][2]
            if 'from'in ctx(t,k,-5,0) and 'to'in t[k+1:]:
                selected[axis]=None
            elif abs(v)==1 and (b[companion][axis]-b[h][axis])*v>=1.8*u:
                selected[axis]=None
    for axis in (0,2):
        z=selected[axis]
        if fixed[axis]and variant!='no_split':
            v=max(fixed[axis])
            if not z or v[0]>=z[0]-12 or axis in explicit:z=v
        if not z or z[0]<0:continue
        score,k,h,v=z
        if variant!='no_split':a[axis]=b[h][axis]
        d[axis]=v*u
    if not flat and a[1]>floor+.5*s and hit(motion,{'table','ground','floor'}):a[1]=floor
    if not any(d) and not explicit and not opts:return old.plan(row,base)
    return pack(i,1,a,b[bestref],d,q)
