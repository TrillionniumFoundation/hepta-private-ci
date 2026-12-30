from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_context import Context,frames,check,file,ROOT,geometry,np,json
from film_seek import unit
def cost(a,b):
    if len(a)*len(b)==0:return np.float32(.7)*np.float32(len(a)+len(b))
    row=np.full(len(b)+1,1e8,dtype='f4')
    row[0]=0
    for x in a:
        r=np.full_like(row,1e8)
        for i,y in enumerate(b,1):
            g=(x*y).reshape(5,4).sum(0)
            step=max(0,np.float32(1)-((g[0]+g[1])+(g[2]+g[3])))
            r[i]=min(row[i-1],row[i]+np.float32(.14),r[i-1]+np.float32(.14))+step
        row=r
    return row[-1]
def test():
    rng=np.random.default_rng(4731)
    a=[rng.standard_normal((i,20),dtype='f4')for i in (7,15,23,63,90)]
    b=[rng.standard_normal((i,20),dtype='f4')for i in (3,5,25,70)]
    L=np.array([[0,2,3] for x in a])
    U=np.array([[len(x),len(x)-2,5] for x in a])
    B=np.array([[1] for x in b])
    E=np.array([[min(len(x),16)]for x in b])
    C=Context(2)
    tested=0
    for scale in (1,2,3):
        for pad in (0,2):
            z=C.costs(a,b,(L,U),(B,E),scale,pad)
            v,o=frames(a,scale)
            w,p=frames(b,scale)
            for i,(u,s,t,q) in enumerate(geometry(o,(L,U),scale,pad)):
                for j,(d,e,f,g) in enumerate(geometry(p,(B,E),scale,pad)):
                    value=cost(v[u:s],w[d:e])+cost(v[t:q],w[f:g])
                    n=s-u+q-t+e-d+g-f
                    ref=np.float32(2*value/n if n else 2)
                    check(ref==z.reshape(-1,len(b))[i,j],'trace')
                    tested+=1
    return dict(tested=tested,kernel=file(C.kernel),source=file(ROOT/'film_context.py'))
if __name__=='__main__':print(json.dumps(test(),sort_keys=True,indent=1))
