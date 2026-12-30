"""Proposals for axis binding. No target data, source index or learned input state."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from world_bind import infer,grid,qty,at,hit,ctx,entities,source,parse,G,measure,DIR,pack,UN,XWORDS,ZWORDS,MARK,count,direct
from world_roles import mask
from safegrid import safegrid
FURNITURE={'table','board','mat','map','surface','field','screen','grid','area'}
OFF={'off','hang','hanging','hangs','partly','halfway','half','overhanging','edgewise'}
LEVEL={'same','as','aligned','align','line','even','level','lined'}
MOVE={'slide','place','put','move','position','align','moving','positioned','placed','set','push','sit','laid'}
LINK={'next','to','below','above','between','from','with','at','on','of','under','against','beside'}
TOUCH={'touch','touching','touches','connects','joins','join','meet','meets','against','aligned','lines','flush','line','facing'}
MIX={'middle','between','equidistant','halfway','centred','centered'}
def q8(x):return round(x*256)/256
def possible(row):
    return row['decoration']!='blank' and row['side']==.1524 and grid(row['board'],row['decoration'])
def lattice(x,z):
    return max(abs(x*6-round(x*6)),abs(z*6-round(z*6)))<.03
def free(row,a):
    return all(j==a[0] or max(abs(u-v) for u,v in zip(a[1:],b))>=.9*row['side']for j,b in enumerate(row['board']))
def axes(w):
    if w in DIR:
        for k,s in zip((0,2),DIR[w]):
            if s:yield k,s
def last(t,words):
    return max((i for i,x in enumerate(t)if x in words),default=-1)
def first(t,words):
    return next((i for i,x in enumerate(t)if x in words),len(t))
def refine(row,cmd):
    old=direct(cmd)
    if row['decoration']=='blank':return old,0,()
    t=parse(row['text'])
    b=row['board'];kind=row['decoration']
    ids=entities(t,kind,len(b))
    if not ids:return old,0,()
    origin,i=source(t,ids,G)
    if i!=old[0]:return old,0,()
    flat=grid(b,kind);s=row['side'];u=(1/6 if flat else s)
    refs=[(j,h)for j,h in ids if i!=h]
    unique=list(dict.fromkeys(h for j,h in refs))
    y=old[2];pt=old[1:];votes=[[],[],[]]
    def offer(k,v,priority,j):votes[k].append((priority,j,v))
    def boundary(k,d,j):return d*(1 if hit(t[max(0,j-4):j+6],OFF)else 5/6)
    start=origin+1
    if refs and refs[0][0]<origin:start=0
    for w in range(start,len(t)):
        if t[w]in MOVE and (w==0 or at(t,w-1)in ('.',',','then','now','and')or 'from'in t[start:w]):
            if any(j>w for j,_ in refs):start=w
    # Read one relation per clause, with distinct anchors in the same instruction.
    for index,(j,h)in enumerate(refs):
        if j<start:continue
        lower=refs[index-1][0]+1 if index else 0
        upper=refs[index+1][0]if index+1<len(refs)else len(t)
        lo=max(start,lower,j-14)
        if j>origin:lo=max(lo,origin+1)
        prefix=t[lo:j]
        trim=last(prefix,{'.',';','then','until','from','now','should'})
        if trim>=0:lo+=trim+1
        if lo>=j:continue
        head=t[lo:j];tail=t[j+1:upper]
        r=b[h]
        if 'from'in head:continue
        if not flat and ('atop'in head or ('top'in head and hit(head,{'on','onto'})and 'corner'not in head)):
            if 'of'in head or 'atop'in head:
                for k in (0,1,2):offer(k,r[k]+(s if k==1 else 0),8,j)
                continue
        if hit(head,MIX) and len(unique)>1:
            nxt=next((p for k,p in refs if k>j and p!=h),None)
            if nxt is not None and 'between'in head:
                for k,other in [(0,{'vertically'}),(2,{'horizontally'})]:
                    if not hit(head,other):offer(k,(r[k]+b[nxt][k])*.5,6,j)
        for k,words in ((0,XWORDS),(2,ZWORDS)):
            a=last(head,words)
            if a<0 or hit(head[a+1:],DIR):continue
            if hit(head,LEVEL) or t[lo+a]in ('column','row','vertically','horizontally'):
                if at(head,a-1)not in ('one','two','half','a','another')or hit(head,LEVEL):
                    offer(k,r[k],7,j)
        dirs=[]
        for jj in range(lo,j):
            x=t[jj];right=at(t,jj+1);left=at(t,jj-1)
            if x not in DIR:continue
            if (x=='up' and (left=='pick'or right in ('against','until','so','the'))) or (x=='right'and right in ('below','under','on','next','over','beside','above','in','against')):continue
            if x=='over' and hit(t[jj+1:j],DIR):continue
            if right in ('of','side','direction','on') and at(t,jj+2)=='the' and hit(ctx(t,jj,2,5),FURNITURE):continue
            for k,v in axes(x):dirs.append((jj,k,v))
        if not flat and old[2]>min(p[1]for p in b)+.5*s and not hit(head,{'corner','side','face'}):continue
        # The target corner after the anchor names the correct contact quadrant.
        if tail and tail[0]=="'s":
            end=min(first(tail,{',','and','then','.'}),6)
            for w in tail[1:end]:
                for k,v in axes(w):offer(k,r[k]+v*u,9,j)
        if not dirs:continue
        end=dirs[-1][0]
        for a,k,v in dirs:
            right=t[a+1:j]
            axis_word=at(t,a-1)
            edges=hit(right[:3],{'edge','edges','corner','corners','side','sides','face'})
            if a<end-3 and not hit(t[a:end],{'and','or'}):continue
            if edges and hit(right,TOUCH):v=-v
            if hit(right,{'from','toward','towards'}) and not hit(right,{'space','spaces','block','length','lengths'}):continue
            n=measure(t,a,ids)
            explicit=n!=1 or hit(ctx(t,a,-6,0),UN) or hit(ctx(t,a,-3,0),{'one','two','three'})
            if 'diagonal'in right and hit(right,UN)and 'between'in tail:n=2
            if hit(head,{'first','next','closest','nearest'})and hit(head,{'empty','open','unoccupied','available'}):
                vect={ax:sign for _,ax,sign in dirs}
                for skip in range(1,12):
                    px=[i,r[0]+u*skip*vect.get(0,0),r[1],r[2]+u*skip*vect.get(2,0)]
                    if free(row,px):n=skip;break
            priority=5 if explicit or edges else 3
            if hit(head,{'aligned','line','same'})and at(t,a+1)in ('edge','side') and hit(tail[:4],{t[a]}):
                offer(k,r[k],7,j)
            elif hit(t[a+1:j],{'next','to','of','in','directly'})or not hit(t[a+1:j],{'on','over','behind'}):
                offer(k,r[k]+v*n*u,priority,j)
        if len(unique)==1 and hit(head,{'straight','directly','exactly','immediately','adjacent'}):
            for k in (0,2):
                if not any(ax==k for _,ax,_ in dirs):offer(k,r[k],2,j)
    if flat and hit(t,FURNITURE):
        for j in range(start,len(t)):
            if t[j]not in DIR:continue
            post=ctx(t,j,1,8);pre=ctx(t,j,-6,0)
            if not hit(post[:5],FURNITURE) and not (hit(post[:3],('edge','side','border','corner'))and hit(pre,OFF)):continue
            if hit(post[:first(post,FURNITURE)],DIR) and not hit(post,('corner','side')):continue
            for k,v in axes(t[j]):
                p=boundary(k,v,j)
                for a in range(j-1,max(start-1,j-9),-1):
                    if t[a]in ('.',',','and'):break
                    if t[a]=='from'or (t[a]in DIR and DIR[t[a]][k//2]==-v):
                        p=v*(5/6-u*measure(t,a,ids))
                        break
                offer(k,p,10,j)
    for k in (0,1,2):
        if votes[k]:pt[k]=max(votes[k])[-1]
        if flat and k!=1:pt[k]=min(1,max(-1,pt[k]))
    alt=[i]+[q8(v)for v in pt]
    bits=mask(bool(votes[0]),bool(votes[2]),len(unique)>1,hit(t,LEVEL),hit(t,MIX),hit(t,FURNITURE),
              hit(t,TOUCH),hit(t,UN-{'box','block','place'}),not free(row,old),free(row,alt),origin>=6)
    return alt,bits,tuple(max(v)[0]if v else 0 for v in votes)
def half_kept(old,new):
    # An extra sufficient guard for the stricter diagnostic radius.
    u=math.floor(old[1]*6);v=math.floor(old[3]*6)
    for a in (u,u+1):
        for b in (v,v+1):
            p=(a/6,.1,b/6)
            if math.dist(old[1:],p)<=.076202 and math.dist(new[1:],p)>.076198:return False
    return True
def propose(row,cmd,kind='safe',gate=safegrid):
    old=direct(cmd)
    if not possible(row):return old,0
    alt,k,_=refine(row,cmd)
    if kind=='raw':return alt,k
    if kind=='snap':
        return [old[0],q8(round(6*old[1])/6),q8(.1),q8(round(6*old[3])/6)],k
    if kind=='anchor':alt=[alt[0],q8(round(6*alt[1])/6),q8(.1),q8(round(6*alt[3])/6)]
    if old==alt:return old,k
    for divisor in ((1,)if kind=='unit'else (1,2,4,8,16,32,64,128,256)):
        new=[old[0]]+[q8(a+(b-a)/divisor)for a,b in zip(old[1:],alt[1:],strict=True)]
        if new==old:break
        if not free(row,new):continue
        if kind not in ('loose','unsafe')and not half_kept(old,new):continue
        if kind!='unsafe'and not gate(old,new):continue
        return new,k
    return old,k
