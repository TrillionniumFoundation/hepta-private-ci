"""Independent indexed exact packing of Q24 stochastic matrices, with local replacement."""
from pathlib import Path
import hashlib, importlib.util, json, struct, sys, zlib
Q=1<<24
N=4097
def require(ok):
    if not ok:raise ValueError('invalid local matrix')
def sha(b):return hashlib.sha256(b).hexdigest()
def source():
    path=Path(__file__).with_name('history_supplement_certificate.py')
    require(sha(path.read_bytes())=='3915714da0a52894e4c3275548453dd19cc1a911a8327b8baaa7b420f1d0b625')
    s=importlib.util.spec_from_file_location('analytic_table',path)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m
def zig(x):return 2*x if x>=0 else -1-2*x
def zag(x):return -(x//2)-1 if x%2 else x//2
def sequence(a):
    if max(a)==0:return [(0,2)]
    if min(a)==Q:return [(1,2)]
    d=[y-x for x,y in zip(a,a[1:])]
    w=max(map(zig,d),default=0).bit_length()
    out=[(2,2),(a[0],25),(w,5)]+[(zig(x),w)for x in d]
    if not d:return out
    dd=[y-x for x,y in zip(d,d[1:])]
    u=max(map(zig,dd),default=0).bit_length()
    second=[(3,2),(a[0],25),(zig(d[0]),26),(u,5)]+[(zig(x),u)for x in dd]
    return min((out,second),key=lambda z:sum(w for _,w in z))
def encode(part):
    n=len(part)//4
    require(n>=1 and n*4==len(part))
    def put(t,w):
        nonlocal raw,shift
        require(0<=t<(1<<w))
        raw|=t<<shift
        shift+=w
    raw=shift=0
    for i in range(4):
        core=part[i::4]
        require(all(len(x)==5 and sum(x)==Q and min(x)>=0 for x in core))
        blocks=[sequence(v)for v in zip(*core)]
        j=max(range(5),key=lambda k:sum(w for _,w in blocks[k]))
        put(j,3)
        for k,block in enumerate(blocks):
            if j!=k:
                for t,w in block:put(t,w)
    return raw.to_bytes((shift+7)//8,'little')
def decode(data,n):
    require(1<=n<=128 and len(data)<=10000)
    raw=int.from_bytes(data,'little')
    shift=0
    def read(w):
        nonlocal shift
        x=(raw>>shift)&((1<<w)-1)
        shift+=w
        return x
    rows=[None]*(4*n)
    for i in range(4):
        j=read(3)
        require(j<5)
        a=[[0]*5 for _ in range(n)]
        for k in range(5):
            if k==j:continue
            mode=read(2)
            if mode==0:continue
            if mode==1:
                for row in a:row[k]=Q
                continue
            a[0][k]=read(25)
            if mode==3:
                require(n>=2)
                d=zag(read(26))
                a[1][k]=a[0][k]+d
            w=read(5);require(w<=27)
            for h in range(mode-1,n):
                t=zag(read(w))
                if mode==3:d+=t
                else:d=t
                a[h][k]=a[h-1][k]+d
        for h,row in enumerate(a):
            row[j]=Q-sum(row)
            require(min(row)>=0)
            rows[4*h+i]=tuple(row)
    require((shift+7)//8==len(data) and not(raw>>shift))
    return rows
def assemble(parts,B):
    ptr=[0]
    for p in parts:ptr.append(ptr[-1]+len(p))
    return struct.pack('<4sHH','Q24L'.encode(),B,len(parts))+struct.pack('<%dI'%len(ptr),*ptr)+b''.join(parts)
def build(rows,B):
    require(len(rows)==4*N and 1<=B<=128)
    return assemble([encode(rows[j:j+4*B])for j in range(0,len(rows),4*B)],B)
class Indexed:
    def __init__(self,b):
        tag,self.B,self.count=struct.unpack_from('<4sHH',b)
        require(tag==b'Q24L'and 1<=self.B<=128 and self.count==(N+self.B-1)//self.B)
        self.ptr=struct.unpack_from('<%dI'%(self.count+1),b,8)
        self.bytes=memoryview(b)[8+4*(self.count+1):]
        require(self.ptr[0]==0 and self.ptr[-1]==len(self.bytes) and all(a<b for a,b in zip(self.ptr,self.ptr[1:])))
    def span(self,k):
        require(0<=k<self.count)
        return self.bytes[self.ptr[k]:self.ptr[k+1]]
    def block(self,k):
        return decode(self.span(k),min(self.B,N-k*self.B))
    def materialize(self):
        return [row for k in range(self.count)for row in self.block(k)]
    def node(self,i):
        require(0<=i<N)
        k,j=divmod(i,self.B)
        return self.block(k)[4*j:4*j+4]
    def edit(self,node,origin,source,target,amount):
        require(0<=node<N and 0<=origin<4 and 0<=source<5 and 0<=target<5 and source!=target and amount>=0)
        k,j=divmod(node,self.B)
        rows=self.block(k)
        row=list(rows[4*j+origin])
        require(row[source]>=amount)
        row[source]-=amount;row[target]+=amount
        rows[4*j+origin]=tuple(row)
        parts=[self.span(h)if h!=k else encode(rows)for h in range(self.count)]
        return assemble(parts,self.B)
def study(m,path=None):
    rows=m.integer_rows(m.make_table()[0])[1]
    raw=b''.join(struct.pack('<5I',*r)for r in rows)
    require(sha(raw)=='389fa4c95a11d762f5462461dffbb1b03ede27ec6a109d1d380e8190ae0930d2')
    result={}
    for B in (4,8,16,32,64,128):
        packed=build(rows,B)
        table=Indexed(packed)
        require(rows==table.materialize())
        result[B]=dict(bytes=len(packed),blocks=table.count,
             max_block=max(len(table.span(k))for k in range(table.count)),id=sha(packed))
    B=32
    packed=build(rows,B)
    table=Indexed(packed)
    require(all(table.node(i)==rows[4*i:4*i+4]for i in range(N)))
    node,origin,source,target,amount=2048,1,1,4,Q//4096
    patch=table.edit(node,origin,source,target,amount)
    alt=Indexed(patch)
    require(alt.edit(node,origin,target,source,amount)==packed)
    touched=[i for i in range(table.count) if table.span(i)!=alt.span(i)]
    require(touched==[node//B])
    newrow=alt.materialize()
    require([i for i,(x,y)in enumerate(zip(rows,newrow))if x!=y]==[4*node+origin])
    changed=[]
    for j in range(2*N-1):
        d=-5*Q+j*10*Q//8192
        u=m.transition(rows,d);v=m.transition(newrow,d)
        if u!=v:
            require(all(u[i]==v[i]for i in range(4)if i!=origin))
            amount2=sum(abs(x-y)for x,y in zip(u[origin],v[origin]))
            changed.append((d,amount2))
    require([d for d,_ in changed]==[-20480,0,20480])
    if path is not None:
        with Path(path).open('xb')as f:f.write(packed)
    return dict(raw=len(raw),zlib9=len(zlib.compress(raw,9)),variants=result,chosen_size=B,
       altered_block=touched[0],changes=changed,patch_bytes=len(patch),patch_sha=sha(patch),rollback=True)
if __name__=='__main__':
    require(len(sys.argv)<=2)
    print(json.dumps(study(source(),sys.argv[1]if len(sys.argv)==2 else None),separators=(',',':')))