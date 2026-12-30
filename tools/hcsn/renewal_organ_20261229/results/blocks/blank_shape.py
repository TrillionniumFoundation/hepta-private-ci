"""Single-scene interpreter for blank cubical boards. No file reads or mutable history.
An X-Z map in units of one edge, Y vertical. Human priors only.
"""
import math,re
from typing import NamedTuple
class Block(NamedTuple):
    j:int;x:float;z:float;y:float
# Integer saliences. A hard family match is taken before ordinal selection.
P=dict(edge=12,near=10,wrong=36,side=3,middle=8,corner=4,line=5,isolated=2,level=20)
AXIS=(1,1)
DIR={'left':(-1,0),'right':(1,0),'up':(0,1),'down':(0,-1),'top':(0,1),'bottom':(0,-1),
     'front':(0,-1),'behind':(0,1),'back':(0,1),'above':(0,1),'below':(0,-1),'under':(0,-1)}
D=dict(zip('zero one two three four five six seven eight nine ten eleven twelve'.split(),range(13)))
O=dict(zip('first second third fourth fifth sixth seventh eighth ninth tenth'.split(),range(1,11)))
NOUN={'block','cube','box','square','piece','brick','one'}
TOWER={'stack','tower','towers','stacked'}
GROUND={'screen','grid','table','board','map','edge','side','half','corner','plane','quadrant'}
CENTER={'middle','center','central','mid'}
SUPER={'closest','farthest','furthest','far','nearest','most','extreme'}
VERBS={'take','move','pick','put','place','slide','remove','grab','select','lift','drag','set','push','shift','choose','position'}
MOTION={'moves','shifts','joins','goes','slides','jumps','hops','travels','moving','lands','becomes','forms','drops','moved','placed'}
MAP={'upper':'top','lower':'bottom','north':'up','south':'down','west':'left','east':'right','forward':'front',
     'higher':'top','lowered':'bottom','highest':'top most','lowest':'bottom most','towards':'toward','stacks':'stack','atop':'on top of',
     'uppermost':'top most','lowermost':'bottom most','upperleft':'top left','upperright':'top right','topleft':'top left','topright':'top right',
     'n':'up','s':'down','w':'left','e':'right','uppermost':'top most','beneath':'under','backward':'back','rear':'back',
     'nw':'up left','sw':'down left','ne':'up right','se':'down right','northwards':'up','southwards':'down','centre':'center','leftward':'left','rightward':'right'}
UNITS={'space','spaces','blocks','unit','units','squares','places','spot','spots','step','steps','width','length','pace','paces'}
def tokens(text):
    words=[]
    for k in re.findall('[a-z]+|[0-9]+(?:[.][0-9]+)?(?:st|nd|rd|th)?|[.,;]',text.casefold()):
        if k[-2:]in ('st','nd','rd','th')and 0<len(k[:-2])<=2 and k[:-2].isdigit()and 1<=int(k[:-2])<=10:k=list(O)[int(k[:-2])-1]
        if k in ('northeast','southeast','southwest','northwest','northeastern','southwestern','northwestern','southeastern'):
            words+=['up'if k.startswith('n')else'down','left'if 'west'in k else'right'];continue
        if k.endswith('most')and k[:-4] in DIR:words.extend([k[:-4],'most']);continue
        words+=MAP.get(k,k).split()
    return words
def cut(w):
    # Salient predicate boundary precedes any local directional disambiguation.
    for i in range(len(w)-2):
        if w[i]in ('comes','came','taken','moved')and w[i+1]=='from'and i>=3:return w[i+2:],w[:i]
    lead=next((j for j,v in enumerate(w)if v in VERBS and (j<2 or v in ('take','pick','select','move','remove','grab'))),-1)
    verb=w[lead]if lead>=0 else None
    if lead>1 and ('it'in w[lead+1:lead+3] or any(k in MOTION for k in w[:lead])):lead=-1
    if lead>=0:
        w=w[lead+1:]
        if verb=='pick'and w[:1]==['up']:w=w[1:]
    for i,v in enumerate(w):
        if i and (v in MOTION or v in VERBS-{'position'} and (i>=2 or w[i-1]in ('.','and'))):
            return w[:i],w[i+1:]
        if i and v in ('so','until')and len(w[:i])>=3:return w[:i],w[i+1:]
    for i,v in enumerate(w):
        if i<2:continue
        before=set(w[:i])
        if not before.intersection(set(DIR)|CENTER|SUPER|set(O)|TOWER|NOUN|{'row','column'}):continue
        if v=='to'and w[i-1]not in ('next','closest','nearest','close','adjacent'):
            if i+2<len(w)and w[i+1]=='the'and w[i+2]in DIR and w[i+3:i+4]==['of'] and not before.intersection(set(DIR)|TOWER|CENTER):continue
            return w[:i],w[i:]
        if v in ('between','onto','atop','into')or w[i:i+3]==['on','top','of'] and before.intersection(set(DIR)|TOWER|set(O)|CENTER):return w[:i],w[i:]
        if v in D or v[:1].isdigit()or v in ('half','about'):
            if i+1<len(w)and w[i+1]in UNITS-{'blocks'}:return w[:i],w[i:]
        if v in ('down','up','above','below','behind','under','diagonally')and before.intersection(set(DIR)|CENTER|TOWER|set(O)):return w[:i],w[i:]
    return w,[]
def sign(w):
    x=z=0
    for v in w:
        if v in DIR:
            a,b=DIR[v];x=x or a;z=z or b
    return x,z
def distance(a,b):return math.hypot(a.x-b.x,a.z-b.z)
def cluster(obs,axis,reverse):
    rows=[]
    for p in sorted(obs,key=axis,reverse=reverse):
        if rows and abs(axis(rows[-1][0])-axis(p))<=.85:rows[-1].append(p)
        else:rows.append([p])
    return rows
def select(w,obs,source=None,depth=0):
    w=[v for v in w if v not in ('the','that','which','is','a','an','hand','very','there')]
    if len(obs)==1:return obs[0]
    names=set(w)
    # A relation over a landmark is composed recursively, excluding that landmark.
    if depth<2:
        for i,k in enumerate(w):
            if k=='top'and (set(w[i+1:])&TOWER):continue
            d=k in DIR
            if not d and k not in ('near','closest','nearest','next','beside','adjacent'):continue
            rel=w[i+1:i+2] in (['of'],['to'])
            if d and not rel and k not in ('above','below','behind','under','front'):continue
            j=i+1+int(rel);tail=w[j:]
            if not set(tail)&(TOWER|NOUN):continue
            if 'corner'in tail and not set(tail)&TOWER and 'block'not in tail[:2]:continue
            anchor=select(tail,obs,source,depth+1)
            dx,dz=sign(w[max(i-1,0):i+1])if d else(0,0)
            pool=[p for p in obs if p!=anchor]
            if names.intersection({'single','lone'})and any(p.y<1 for p in pool):pool=[p for p in pool if p.y<1]
            def relcost(p):
                x,z=p.x-anchor.x,p.z-anchor.z
                along=x*dx+z*dz
                return P['near']*math.hypot(x,z)+(P['wrong']if d and along<.35 else 0)+P['line']*abs(dx*z-dz*x)
            return min(pool,key=relcost)
    pool=obs
    if names&TOWER and any(q.y>1 for q in obs)and not ('single'in names or 'lone'in names):
        pool=[q for q in obs if q.y>1]
        level=next((D[v]for i,v in enumerate(w)if v in D and w[i+1:i+2]in (['blocks'],['tall'],['high'],['story'])and D[v]>1),None)
        if 'tallest'in names:level=max(q.y for q in pool)+.5
        if level and any(p.y+.5==level for p in pool):pool=[p for p in pool if p.y+.5==level]
        w=[v for i,v in enumerate(w)if not(v=='top'and(w[i+1:i+2]==['of']or w[i+1:i+2]==['block']or 'top'not in w[i+1:]and not names&{'corner','left','right','most'}))]
    elif names&{'lone','single','alone','solo','isolated'}:
        pool=[p for p in obs if p.y<1]or pool
    if len(pool)==1:return pool[0]
    ords=[(i,O[v])for i,v in enumerate(w)if v in O]
    count=ords[0][1]if ords else 1
    # Count rows from the north and columns from the west, unless explicitly reversed.
    for noun,axis,direction,positive in [('row',lambda p:p.z,('top','bottom','up','down'),'top'),('column',lambda p:p.x,('left','right'),'right')]:
        if noun not in w:continue
        j=w.index(noun);neighborhood=w[max(0,j-2):j]+w[j+1:j+4]
        desc=next((v for v in neighborhood if v in direction),None)
        rs=cluster(pool,axis,(desc in ('top','up','right'))if desc else noun=='row')
        index=next((n for i,n in ords if 0<j-i<=2),None)
        if desc or index or 'last'in neighborhood or set(neighborhood)&CENTER:
            group=(index-1 if index else len(rs)-1 if 'last'in neighborhood else len(rs)//2 if set(neighborhood)&CENTER else 0)
            pool=rs[min(group,len(rs)-1)]
            if desc:w.remove(desc)
            count=next((n for i,n in ords if j-i>2 or i>j),1)
            if len(pool)==1:return pool[0]
    x,z=sign(w);names=set(w)
    if not x and not z and source and names&{'closest','nearest','next','near','beside'}:return min(pool,key=lambda q:distance(q,source))
    if 'you'in names:z=1 if names&{'farthest','furthest'}else-1
    if not(x or z)and ords:x=-1
    if not(x or z)and 'last'in names:x=1
    mid=bool(names&CENTER)
    def cost(p):
        if x and z:
            value=P['corner']*((5.2*x-p.x)**2+(5.2*z-p.z)**2)
            if w and 'most'in w:value-=P['side']*(p.x*x+p.z*z)
        elif x or z:
            value=-P['edge']*(x*p.x+z*p.z)
            cross=p.z if x else p.x
            if mid:value+=P['middle']*abs(cross)
        else:value=(P['middle']if mid else 1)*math.hypot(p.x,p.z)
        if names&{'lone','alone','isolated'}:value-=P['isolated']*min(distance(p,q)for q in obs if q!=p)
        return value
    return sorted(pool,key=cost)[min(len(pool),count)-1]
def quantity(w):
    for i,v in enumerate(w):
        if v in D or re.fullmatch('[0-9]+(?:[.][0-9]+)?',v):
            if v=='one'and i+1<len(w)and w[i+1]in ('with','from','of'):continue
            n=float(D[v])if v in D else float(v)
            if 0<n<=14:return n+(.5 if 'half'in w and n!=.5 else 0)
    if 'half'in w or 'slightly'in w:return .5
    if 'few'in w:return 2.5
    return None
def offset(w,default=1.05):
    # Repeated displacements separated by 'then' accrue independently.
    if 'then'in w:
        parts=[[]]
        for token in w:
            if token=='then':parts.append([])
            else:parts[-1].append(token)
        return tuple(map(sum,zip(*(offset(u,default)for u in parts))))
    dirs=[(i,DIR[k])for i,k in enumerate(w)if k in DIR]
    dx=dz=0
    for a,(i,(x,z))in enumerate(dirs):
        lo=0 if not a else dirs[a-1][0]+1
        hi=dirs[a+1][0]if a+1<len(dirs)else len(w)
        pre=w[max(lo,i-5):i];post=w[i+1:min(hi,i+5)]
        part=quantity(pre)
        if part is None and ('and'not in post[:1] and 'then'not in post[:1]):part=quantity(post[:post.index('and')]if 'and'in post else post)
        amount=part if part is not None else default
        if x and not dx:dx=x*amount
        if z and not dz:dz=z*amount
    return dx,dz
def action(w,obs,src):
    w=[k for k in w if k not in ('it','the','a','an','that','is','so','this','hand','directly')]
    if not w:return 4,src,src,(0,.5-src.y,0)
    others=[q for q in obs if q!=src]
    names=set(w)
    if not others:return 4,src,src,(0,.5-src.y,0)
    if 'between'in w:
        i=w.index('between');tail=w[i+1:]
        if 'and'in tail:
            k=tail.index('and');u=select(tail[:k],others,src);v=select(tail[k+1:],[q for q in others if q!=u]or others,src)
            return 3,u,v,(0,.5-(u.y+v.y)/2,0)
    for i,k in enumerate(w):
        rest=w[i+1:]
        if k in ('on','onto','atop')and rest and (rest[:2]==['top','of']or rest[0]in NOUN|TOWER or (rest[0]not in ('side','ground','floor')and not set(rest[:4])&GROUND and set(rest[:6])&(TOWER|NOUN)))and 'edge'not in rest[:2]:
            tail=rest[2:]if rest[:2]==['top','of']else rest
            if not set(tail)&(TOWER|NOUN)and set(tail)&GROUND:continue
            u=select(tail,others,src);return 1,u,u,(0,1,0)
    for i,k in enumerate(w):
        if k not in DIR and k not in ('next','beside','adjacent'):continue
        tail=w[i+1:]
        explicit=tail[:1]in (['of'],['to'])
        if explicit:tail=tail[1:]
        if not tail or not set(tail)&(TOWER|NOUN|CENTER|set(O)):continue
        if not explicit and k not in ('above','below','under','behind','front','beside'):continue
        if set(tail[:2])&GROUND and not set(tail)&(TOWER|NOUN):continue
        u=select(tail,others,src)
        dx,dz=offset(w[:i+1])
        if not (dx or dz):dx=1.05 if src.x>=u.x else-1.05
        return 1,u,u,(dx,.5-u.y,dz)
    x,z=sign(w)
    count=quantity(w)
    if ('corner'in names or w[:1]==['to']and x and z and count is None)and not names&UNITS:
        return 6,src,src,(5*x,.5,5*z)
    if names&CENTER and count is None and not(x or z):return 6,src,src,(0,.5,0)
    dx,dz=offset(w)
    tx,tz=src.x+dx,src.z+dz
    if names&TOWER and names&{'create','form','make','forming','stacked','forms','another'}:
        u=min(others,key=lambda p:math.hypot(tx-p.x,tz-p.z));return 1,u,u,(0,1,0)
    return 4,src,src,(dx,.5-src.y,dz)
def _factor(row):
    side=row['side'];seen={}
    for i,(x,y,z)in enumerate(row['board']):
        a=Block(i,AXIS[0]*x/side,AXIS[1]*z/side,y/side)
        key=round(a.x,3),round(a.z,3)
        if key not in seen or seen[key].y<a.y:seen[key]=a
    obs=list(seen.values());left,right=cut(tokens(row['text']))
    src=select(left,obs)
    op,ref,second,d=action(right,obs,src)
    a=row['board'][ref.j];b=row['board'][second.j];q=row['board'][src.j]
    if op==1:base=a
    elif op==3:base=tuple((x+y)/2 for x,y in zip(a,b))
    elif op==4:base=q
    elif op==6:base=(0.,0.,0.)
    else:raise ValueError('unknown operation')
    # Limit intended ground coordinates, folding overflow back into the signed displacement.
    diff=[]
    for k,r in enumerate(d):
        value=r*side
        if k!=1:
            cap=5.35*side
            if base[k]+value>cap:value=cap-base[k]
            if base[k]+value<-cap:value=-cap-base[k]
        diff.append(value)
    if op==3 and not any(diff):op=2
    return src.j,op,(a,b,diff,q),base

def single(row):
    i,_,coords,base=_factor(row)
    return [i]+[x+y for x,y in zip(base,coords[2])]

def raw_plan(row,g):
    """world_parser.plan ABI. g is reserved. Independent manual integer priors P.
    Three axes of four signed Q7 words: anchor, second, displacement, source.
    1 = anchor + displacement, 2 = midpoint, 3 = midpoint plus displacement,
    4 = source + displacement, 6 = absolute (only corners and table center).
    """
    i,op,coords,_=_factor(row)
    words=tuple(tuple(max(-512,min(511,round(v[axis]*128)))for v in coords)for axis in range(3))
    return i,op,words

def _position(cmd):
    _,op,words=cmd
    def calc(a,b,d,q):
        if op==1:return a+d
        if op==2:return (a+b)/2
        if op==3:return (a+b)/2+d
        if op==4:return q+d
        if op==6:return d
        raise ValueError('op')
    return tuple(calc(*v)for v in words)

def blank_plan(row,g):
    """Select a bounded endpoint on a signed lattice with explicit exclusion and support masks.
    Models endpoint geometry only. Not a collision-free path or an authorization to act.
    """
    cmd=raw_plan(row,g)
    i,op,words=cmd
    # Convert board to Q7 units, preserving original sub-code offsets in obstacle tests.
    b=[tuple(128*u for u in point)for point in row['board']]
    e=128*row['side']
    cap=math.floor(5.35*e)
    x,y,z=_position(cmd)
    obstacles=[p for j,p in enumerate(b)if j!=i]
    def legal(x,y,z):
        if max(abs(x),abs(z))>cap:return False
        floor=abs(y-e/2)<=1.0
        support=floor
        for a,h,c in obstacles:
            d=max(abs(a-x),abs(c-z))
            if max(d,abs(h-y))<.9*e:return False
            if d<=1 and abs(h+e-y)<=1:support=True
        return support
    if legal(x,y,z):return cmd
    # The nearest legal floor point is attained on a rectangle boundary or at the projection itself.
    # Integer candidate coordinates are the clipped query and each of the two exclusion sides per obstacle.
    def bound(k):return min(cap,max(-cap,round(k)))
    floor=round(e/2);xs={bound(x),cap,-cap};zs={bound(z),cap,-cap}
    candidates=[]
    for a,h,c in obstacles:
        candidates.append((round(a),round(h+e),round(c)))
        if abs(h-floor)<.9*e:
            for vals,u in ((xs,a),(zs,c)):
                vals.update([math.floor(u-.9*e),math.ceil(u+.9*e)])
    candidates.extend((a,floor,c)for a in xs for c in zs)
    def priority(p):
        a,h,c=p
        return ((x-a)**2+(y-h)**2+(z-c)**2,abs(y-h),a,h,c)
    for p in sorted(candidates,key=priority):
        if legal(*p):
            # Preserve an actual reference. Repair uses source-relative translation.
            out=tuple((a,b0,t-q,q)for(a,b0,d,q),t in zip(words,p))
            if all(-512<=v<=511 for w in out for v in w):return i,4,out
    raise ValueError('no representable legal endpoint')
