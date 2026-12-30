"""HIA v9 assembly for Bellman aggregation and transactional edit. No external imports."""
TAG=1<<48
LIMIT=1<<26
MAX=352
INF=1<<55
TOOLS=('choose','rewrite')
class H:
    def __init__(self):
        self.lines=['hia-asm.v1 hepta.hia.program.v9 guarded_policy']
        self.n=0
    def symbol(self):
        self.n+=1
        return 'v%d'%self.n
    def push(self,line):
        self.lines.append(line)
    def literal(self,x,kind='u64'):
        if isinstance(x,str):return x
        assert type(x)==int and x>=0
        if (x,kind) not in self.cache:
            name=self.symbol()
            self.cache[x,kind]=name
            self.push('  '+name+':'+kind+' = const() {"value":'+str(x)+'}')
        return self.cache[x,kind]
    def op(self,op,*args,kind='u64',attr=''):
        a=','.join(self.literal(x) for x in args)
        name=self.symbol() if kind else '_'
        self.push('  '+name+(':'+kind if kind else '')+' = '+op+'('+a+')'+attr)
        return name
    def block(self,name):
        self.cache={}
        self.push('block '+name)
    def cond(self,name,a,b):
        return self.op('compare.'+name,a,b,kind='bool')
    def intersect(self,*xs):
        x=xs[0]
        for y in xs[1:]:x=self.op('bool.and',x,y,kind='bool')
        return x
    def union(self,a,b):return self.op('bool.or',a,b,kind='bool')
    def select(self,x,y,z):return self.op('select',x,y,z)
    def plus(self,*xs):
        v=xs[0]
        for w in xs[1:]:v=self.op('int.add.wrap',v,w)
        return v
    def minus(self,x,y):return self.op('int.sub.wrap',x,y)
    def times(self,x,y):return self.op('int.mul.wrap',x,y)
    def mask(self,x,y):return self.op('bit.and',x,y)
    def xor(self,x,y):return self.op('bit.xor',x,y)
    def right(self,x,y):return self.op('int.shr.checked',x,y)
    def conv(self,x,kind):return self.op('int.cast',x,kind=kind,attr=' {"mode":"wrap"}')
    def offset(self,i):
        if type(i)==int:return self.literal(i*8,'usize')
        return self.conv(self.times(8,i),'usize')
    def read(self,buf,i):return self.op('buffer.load.u64.le',buf,self.offset(i))
    def write(self,buf,i,x):self.op('buffer.store.u64.le',buf,self.offset(i),x,kind=None)
    def jump(self,name,*args):
        return name+'('+','.join(self.literal(x) for x in args)+')'
    def branch(self,test,yes,no='bad()'):self.push('  branch '+test+' '+yes+' '+no)
    def ret(self,n):self.push('  ret('+self.literal(n,'u32')+')')
    def start(self,name,x,y):
        self.push('fn '+name+'(src:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(size)')
        self.block('size(src:readbuf,dst:mutbuf)')
        lens=[self.conv(self.op('buffer.len',v,kind='usize'),'u64') for v in ('src','dst')]
        self.branch(self.intersect(*(self.cond('eq',z,8*n) for z,n in zip(lens,(x,y)))),self.jump('init','src','dst'))
    def finish(self):
        self.block('bad()')
        self.ret(1)
        self.push('end')
    def unpack(self,z):
        # Zero means infeasible. All other values carry exactly one tag.
        clean=self.mask(self.right(z,42),63)
        total=self.mask(self.right(z,32),1023)
        cost=self.mask(z,(1<<32)-1)
        bounds=self.intersect(self.cond('eq',self.right(z,48),1),self.cond('lt',clean,17),
                    self.cond('ge',total,clean),self.cond('lt',total,MAX+1),self.cond('lt',cost,LIMIT))
        return self.union(self.cond('eq',z,0),bounds),clean,total,cost
    def choose(self):
        self.start('choose',33,5)
        self.block('init(a:readbuf,b:mutbuf)')
        w=self.read('a',0)
        ok=self.intersect(self.cond('lt',w,1<<20),self.cond('eq',self.read('a',2),TAG))
        self.branch(ok,self.jump('visit','a','b',w,0,INF,0,16,0,0))
        self.block('visit(u:readbuf,v:mutbuf,mass:u64,index:u64,best:u64,kept:u64,action:u64,count:u64,ties:u64)')
        at=self.times('index',2)
        left=self.read('u',self.plus(at,1))
        right=self.read('u',self.plus(at,2))
        l,lc,lt,lp=self.unpack(left)
        r,rc,rt,rp=self.unpack(right)
        eligible=self.intersect(self.cond('gt',left,0),self.cond('gt',right,0))
        c=self.plus(lc,rc)
        n=self.plus(lt,rt)
        p=self.plus(lp,rp,self.select(self.cond('eq','index',0),0,'mass'))
        bounds=self.intersect(self.cond('lt',c,17),self.cond('lt',n,MAX+1),self.cond('lt',p,LIMIT))
        good=self.intersect(l,r,self.union(self.cond('eq',self.select(eligible,1,0),0),bounds))
        key=self.plus(self.times(self.plus(self.times(self.minus(16,c),MAX+1),self.minus(MAX,n)),LIMIT),p)
        better=self.intersect(eligible,self.cond('lt',key,'best'))
        equal=self.intersect(eligible,self.cond('eq',key,'best'))
        score=self.plus(TAG,self.times(c,1<<42),self.times(n,1<<32),p)
        val=self.select(better,key,'best')
        snap=self.select(better,score,'kept')
        act=self.select(better,'index','action')
        num=self.plus('count',self.select(eligible,1,0))
        tied=self.select(better,1,self.plus('ties',self.select(equal,1,0)))
        self.branch(good,self.jump('next','u','v','mass',self.plus('index',1),val,snap,act,num,tied))
        self.block('next(f:readbuf,g:mutbuf,fee:u64,j:u64,b0:u64,k0:u64,a0:u64,c0:u64,t0:u64)')
        self.branch(self.cond('lt','j',16),self.jump('visit','f','g','fee','j','b0','k0','a0','c0','t0'),
                    self.jump('out','g','b0','k0','a0','c0','t0'))
        self.block('out(s:mutbuf,loss:u64,chosen:u64,idx:u64,valid:u64,nmatch:u64)')
        for i,x in enumerate(('chosen','idx','valid','nmatch','loss')):self.write('s',i,x)
        self.ret(0)
        self.finish()
    def least(self,used):
        idx=15
        for t in reversed(range(15)):
            idx=self.select(self.cond('gt',self.mask(used,1<<t),0),t,idx)
        return idx
    def pop(self,v):
        z=self.minus(v,self.mask(self.right(v,1),0x5555))
        z=self.plus(self.mask(z,0x3333),self.mask(self.right(z,2),0x3333))
        z=self.mask(self.plus(z,self.right(z,4)),0x0f0f)
        return self.mask(self.plus(z,self.right(z,8)),31)
    def rewrite(self):
        self.start('rewrite',386,258)
        self.block('init(a:readbuf,b:mutbuf)')
        restore=self.read('a',0)
        budget=self.read('a',1)
        self.branch(self.intersect(self.cond('lt',restore,2),self.cond('lt',budget,2049)),
                    self.jump('apply','a','b',restore,budget,0,0,0))
        self.block('apply(u:readbuf,v:mutbuf,raw:u64,cap:u64,i:u64,price:u64,cols:u64)')
        before=self.read('u',self.plus('i',2))
        expected=self.read('u',self.plus('i',130))
        token=self.read('u',self.plus('i',258))
        kind=self.right(token,20)
        data=self.mask(token,(1<<20)-1)
        used=self.right(data,4)
        q=self.mask(data,15)
        ask=self.cond('eq',kind,1)
        flag=self.op('int.shl.checked',1,q)
        again=self.cond('gt',self.mask(used,flag),0)
        fresh=self.least(self.xor(used,32767))
        seen=self.least(used)
        request=self.select(again,self.plus(256,self.times(q,16),fresh),self.plus(q,self.times(seen,16)))
        node=self.select(self.cond('eq',data,32),16639,
                  self.plus(24831,self.times(512,self.mask(data,15)),self.times(32768,self.right(data,4))))
        fresh_ok=self.intersect(ask,self.cond('lt',used,32767),self.cond('lt',q,15))
        end_ok=self.intersect(self.cond('eq',kind,2),self.cond('lt',data,33))
        normal=self.intersect(self.cond('eq','raw',0),
                   self.union(self.cond('eq',token,0),self.union(fresh_ok,end_ok)))
        backup=self.intersect(self.cond('eq','raw',1),self.cond('lt',token,65536))
        ok=self.intersect(self.cond('lt',before,65536),self.cond('eq',before,expected),self.union(normal,backup))
        command=self.select(self.cond('eq',kind,0),data,self.select(ask,request,node))
        bits=self.pop(self.xor(before,command))
        self.write('v',self.plus('i',2),command)
        self.write('v',self.plus('i',130),before)
        self.branch(ok,self.jump('advance','u','v','raw','cap',self.plus('i',1),self.plus('price',bits),
                     self.plus('cols',self.select(self.cond('gt',bits,0),1,0))))
        self.block('advance(f:readbuf,g:mutbuf,r0:u64,limit:u64,n:u64,sum:u64,ncols:u64)')
        self.branch(self.cond('lt','n',128),self.jump('apply','f','g','r0','limit','n','sum','ncols'),
                    self.jump('test','g','limit','sum','ncols'))
        self.block('test(s:mutbuf,k:u64,total:u64,changes:u64)')
        self.write('s',0,'total')
        self.write('s',1,'changes')
        self.branch(self.cond('ge','k','total'),'accept()','decline()')
        self.block('accept()')
        self.ret(0)
        self.block('decline()')
        self.ret(2)
        self.finish()
def generate():
    h=H()
    h.choose()
    h.rewrite()
    return ('\n'.join(h.lines)+'\n').encode('ascii')
if __name__=='__main__':
    from pathlib import Path
    with Path(__file__).with_name('policy.hepta').open('xb') as f:f.write(generate())
