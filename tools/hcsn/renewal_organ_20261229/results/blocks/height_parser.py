"""Bounded, single-observation scene transducer. No future state or filename input."""
from pathlib import Path
import sys,math,itertools,json,statistics
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_roles import mask,read,identities,NUM,ORD,count,tokens,distance,VECTORS,LINK,MARK,VERBS,UNITS
from world_coords import OPS,NAMES
def hit(w,items):
    return any(x in items for x in w)
def at(t,i):return t[i]if 0<=i<len(t)else''
def ctx(t,i,a,b):return t[max(0,i+a):max(0,i+b)]
def run(g,name,*items):
    return g[name][mask(*items)]
def simple_axis(t):
    x=z=0
    for w in t:
        if w in VECTORS:
            a,b=VECTORS[w]
            x=a or x;z=b or z
    return x,z
def centers(board,s):
    return {i for i,p in enumerate(board) if not any(j!=i and r[1]-p[1]>.5*s and math.hypot(r[0]-p[0],r[2]-p[2])<.6*s for j,r in enumerate(board))}
def blank(t,board,s,skip=None):
    points=sorted(centers(board,s)-{skip})
    if not points:points=[k for k in range(len(board))if k!=skip]
    x,z=simple_axis(t)
    def rank(axis,sign=1):
        return sorted(points,key=lambda k:board[k][axis]*sign)
    if 'stack'in t or 'tower'in t or 'tallest'in t:
        high=[i for i in points if board[i][1]>s]
        if high:points=high
        if hit(t,('tallest','highest')):points=[rank(1)[-1]]
    if 'row'in t or 'line'in t:
        j=t.index('row')if'row'in t else t.index('line')
        h=t[max(0,j-4):j]
        n=next((count(x)for x in reversed(h) if count(x)),None)
        groups=[]
        for i in rank(2,1 if hit(h,('bottom','last','lower')) else -1):
            if not groups or abs(board[groups[-1][0]][2]-board[i][2])>s:groups.append([])
            groups[-1].append(i)
        points=groups[min((n or 1)-1,len(groups)-1)]
        left=t[:max(0,j-1)]
        off=next((count(x)for x in left if count(x)),1)
        return rank(0,-1 if hit(left,('last','right','rightmost'))else 1)[min(len(points),off)-1]
    if 'leftmost'in t or 'rightmost'in t:
        return rank(0,1 if 'leftmost'in t else -1)[0]
    if x==z==0:
        if hit(t,('centre','center','middle')):return min(points,key=lambda i:board[i][0]**2+board[i][2]**2)
        return points[0]
    return max(points,key=lambda i:x*board[i][0]+z*board[i][2])
def cut(t):
    for j in range(2,len(t)):
        if t[j]in ('and','to','so','until','then','place','put','onto','toward','towards','on','into',';','in','move','down','up')and hit(t[1:j],MARK|{'tower','stack','one','row'}):return j
    return len(t)//2
def references(t,b,s,kind,g,basic):
    ids=identities(t,kind,len(b))
    if not ids:
        mid=cut(t)
        i=blank(t[:mid],b,s)
        r=blank(t[mid:],b,s,i)
        return min(mid-1,1),i,[(len(t)-1,r)]if hit(t[mid:],MARK|{'row','tower','stack','one','it'})else [],mid
    if basic:y,i=ids[0]
    else:
        def source(z):
            j,x=z
            left=ctx(t,j,-3,0);right=ctx(t,j,1,4)
            p=run(g,'source',j==ids[0][0],at(t,j-1)in VERBS,hit(left,VERBS),
                at(t,j-1)in MARK or at(t,j+1)in MARK,j<5,hit(left,LINK-{'with','to'}),
                distance(t,j),at(t,j)in ORD,any(a<j for a,_ in ids) and hit(left,LINK),
                at(t,j+1)=="'s",sum(v==x for _,v in ids)>1)
            return p,-j
        y,i=max(ids,key=source)
    rest=[z for z in ids if z[1]!=i]
    if not rest:return y,i,[],y+1
    def rank(z):
        j,x=z;left=ctx(t,j,-5,0);right=ctx(t,j,1,5)
        pts=run(g,'anchor',j>y,z==rest[0],hit(left,LINK),j==ids[0][0],
                at(t,j-1)in MARK or at(t,j+1)in MARK,j==ids[-1][0],distance(t,j),
                hit(left,VERBS)and not hit(left,LINK),hit(right,VECTORS),kind=='logo',j+3>=len(t))
        return pts,-j
    if not basic:rest=sorted((z for z in rest if rank(z)[0]>0),key=rank,reverse=True)
    unique=[]
    for l,k in rest:
        if k not in [r for a,r in unique]:unique.append((l,k))
    return y,i,unique,y+1
def vector(t,y,j,mid,kind,g,basic):
    scores=[[],[]]
    for k,a in enumerate(t):
        if a not in VECTORS:continue
        edge=at(t,k+1)in ('edge','side','face','corner','edges','sides')
        after=k>j and j<len(t)
        near=abs(k-j)<=5
        comp=hit(ctx(t,k,-1,2),{'lower','upper','corner','diagonally','diagonal'})
        prev=ctx(t,k,-3,0);post=ctx(t,k,1,5)
        adv=a in ('right','left')and at(t,k+1)in ('above','below','under','behind','next','over','beside')
        flip=edge and k<j and (hit(post,('touch','touches','meet','meets','against','touching')) or "'s"in prev)
        score=run(g,'orientation',k<j,near,hit(post,LINK|{'it'})or hit(prev,LINK),after and edge,
              comp,'corner'in post,k>=mid,k<y,adv,abs(k-j)>9,flip)
        if basic:score=1 if y<k<j else -1
        for axis,v in enumerate(VECTORS[a]):
            if v and (score>=-6 or not j<len(t)) and (kind!='blank' or k>=mid):
                if basic and score<0:continue
                if not basic and adv:continue
                scores[axis].append((score,-abs(k-j),k,(-v if flip and not basic else v)))
    return [max(q)[-1]if q else 0 for q in scores],[max(q)[-2]if q else -1 for q in scores]
def number(t,y,j,k,kind):
    if k<0:return 1.
    r=[]
    for h in range(max(0,y+1,k-7),min(len(t),k+6)):
        x=t[h];n=count(x)
        if h==j:continue
        if x in ('half','halfway'):n=.5
        elif x in ('couple','few'):n=2
        elif x in ('slightly','little','slight'):n=.5
        if n is None or n>8 or n<=0:continue
        if at(t,h+1)in ('degrees','degree','clockwise'):continue
        isunit=at(t,h+1)in UNITS
        if not isunit and n!=.5 and (kind=='digit' or abs(h-k)>2):continue
        if h>j and j<len(t)and k<j:continue
        if k>h and hit(t[h+1:k],VECTORS):continue
        if k<h and hit(t[k+1:h],VECTORS):continue
        r.append((isunit,-abs(h-k),n))
    return max(r)[2]if r else 1.
def plan(row,g,variant='field'):
    basic=variant=='literal'
    t=tokens(row['text'])
    b=row['board'];s=row['side'];kind=row['decoration']
    if not t:t=('.',)
    y,i,refs,mid=references(t,b,s,kind,g,basic)
    q=b[i]
    has=bool(refs);j,h=refs[0]if refs else(len(t),i)
    k=refs[1][1]if len(refs)>1 else h
    r=b[h]
    flat=kind=='digit'or all(abs(point[1]-.1)<=1/256+.0001 for point in b)
    scale=1/6 if flat and not basic else s
    motion=t[mid:]
    d,ix=vector(t,y,j,mid,kind,g,basic)
    x,z=d
    floor=min(point[1]for point in b)
    delta=[x*scale,0.,z*scale]
    if not basic:
        delta[0]*=number(t,y,j,ix[0],kind)
        delta[2]*=number(t,y,j,ix[1],kind)
    horiz=bool(x)
    adj=t[max(0,j-7):j+4]
    elev=run(g,'vertical',not flat,hit(adj,('stack','tower','stacked')),hit(adj,('on','onto','atop')),
          r[1]>floor+.5*s,'top'in adj,hit(adj,('under','underneath','beneath')),hit(adj,('lift','higher')),flat,
          hit(adj,('up','down')),hit(adj,('above','atop','vertically','over')),horiz)
    corner=run(g,'corner',hit(motion,('edge','side','boundary')),x and z,'corner'in motion,
            hit(motion,('table','board','surface','screen','grid','map','area')),not has,
            hit(motion,('center','centre','middle')),hit(motion,('next','against','beside','touching')),has,
            hit(motion,('farthest','very','far','end','most','extreme')),has and len(refs)==1,hit(motion,UNITS-{'block','box'}))
    between=run(g,'between',len(refs)>1,'between'in t,'gap'in t,'either'in t,hit(t,('aligned','align')),
        hit(t,('of','to')),hit(t,UNITS-{'block','box'}),'equidistant'in t,'near'in t,'pair'in t,'both'in t)
    evidence=run(g,'offset',hit(t,('towards','toward')),has,hit(t,('edge','face')),hit(t,UNITS-{'block','box'}),
         'gap'in t,hit(t,('touch','touching','adjacent','next')),horiz,z,'exactly'in t,
         hit(t,('middle','halfway','between')),hit(t,('far','farthest')))
    op=1 if has else 4
    if basic:
        if not has:op=4
        if not(x or z):delta=[scale,0,0]
    elif variant!='nocorner' and corner>0:
        op=6
        delta=[float(x),floor,float(z)]
    elif has and variant!='nomid'and between>0 and len(refs)>1:
        op=2
        if 'between'not in t and (x or z)and not hit(t,('middle','equidistant','either')):op=3
    elif has and variant!='flat' and elev>0 and not flat and (not x or 'top'in adj):
        delta=[0,(-s if hit(adj,('under','underneath','beneath'))else s),0]
    elif has:
        if not(x or z):
            if evidence>0:
                dx,dz=q[0]-r[0],q[2]-r[2]
                if abs(dx)>abs(dz):delta[0]=math.copysign(scale,dx)
                else:delta[2]=math.copysign(scale,dz)
            else:op=0
    elif not(x or z):op=6;delta=[0,floor,0]
    if variant=='forget':op=4
    coords=(r,b[k],delta,q)
    words=tuple(tuple(max(-512,min(511,round(v[axis]*128)))for v in coords)for axis in range(3))
    return i,op,words
def direct(cmd):
    i,op,words=cmd
    return [i]+[sum(a*b for a,b in zip(row,OPS[op]))/256 for row in words]
def predict(row,g,variant='field'):
    return direct(plan(row,g,variant))
