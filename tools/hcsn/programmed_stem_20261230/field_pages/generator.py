"""Generate a v9 path walker borrowing three base arrays and four independent row shards."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'field_matrix')]
from program import Program,MAX,FIRST,SECOND,MARK,BITWORDS,OUT
class Paged(Program):
    buf=('directory','rows','targets','d0','d1','d2','d3','scratch')
    scan=Program.common+Program.scan
    shape=dict(Program.shape)
    for part in ('arcs','insert'):
        shape[part]=shape[part]+('zone',)
    for part in ('base','side0','side1'):
        shape[part]=scan+('src',)
    for i in range(4):
        shape['head%d'%i]=scan+('src',)
        shape['test%d'%i]=shape['body%d'%i]=scan+('src','a','b')
        shape['take%d'%i]=scan+('src','entry')
        shape['cmp%d'%i]=scan+('src','a','b','m','entry')
    for part in ('arc','lower','upper','pair','word0','word1','word2','word3','word4'):
        shape[part]=shape['arcs']
    def ctx(self,block):
        self.local={k:(k if block=='init' else block+'_'+k) for k in (*self.buf,*self.shape[block])}
        params=[n+':'+('readbuf' if k in self.buf[:-1] else 'mutbuf' if k=='scratch' else 'u64')
                for k,n in self.local.items()]
        self.block(block+'('+','.join(params)+')')
    def emit_search(self,i):
        # One immutable shard per residue. Header and records in words, rows in uint16.
        buf='d%d'%i
        head,test,body,take,cmp=('head%d'%i,'test%d'%i,'body%d'%i,'take%d'%i,'cmp%d'%i)
        self.ctx(head)
        w=self.local[buf]
        n=self.read(w,0)
        capacity=self.right(self.minus(self.size(w),6),3)
        self.branch(self.cond('lt',n,capacity),self.j(test,a=1,b=self.plus(n,1)))
        self.ctx(test)
        a,b=self.param('a','b')
        self.branch(self.cond('lt',a,b),self.j(body),self.j('base'))
        self.ctx(body)
        a,b,w=self.param('a','b',buf)
        m=self.right(self.plus(a,b),1)
        entry=self.read(w,m)
        key=self.plus(self.times(self.local['src'],32),self.mask(self.local['code'],31))
        self.branch(self.cond('eq',self.right(entry,40),key),self.j(take,entry=entry),
                    self.j(cmp,m=m,entry=entry))
        self.ctx(cmp)
        a,b,m,r=self.param('a','b','m','entry')
        key=self.plus(self.times(self.local['src'],32),self.mask(self.local['code'],31))
        lt=self.cond('lt',self.right(r,40),key)
        self.move(test,a=self.select(lt,self.plus(m,1),a),b=self.select(lt,b,m))
        self.ctx(take)
        w,r=self.param(buf,'entry')
        low=self.mask(r,1048575)
        high=self.mask(self.right(r,20),1048575)
        begin=self.times(4,self.plus(1,self.read(w,0)))
        lim=self.right(self.minus(self.size(w),6),1)
        self.branch(self.intersect(self.cond('ge',low,begin),self.cond('ge',high,low),self.cond('ge',lim,high)),
                    self.j('arcs',lo=low,hi=high,zone=i+1))
    def emit_read(self):
        self.ctx('arc')
        self.branch(self.cond('eq',self.local['zone'],0),self.j('word0'),self.j('pair'))
        self.ctx('pair')
        self.branch(self.cond('lt',self.local['zone'],3),self.j('lower'),self.j('upper'))
        self.ctx('lower')
        self.branch(self.cond('eq',self.local['zone'],1),self.j('word1'),self.j('word2'))
        self.ctx('upper')
        self.branch(self.cond('eq',self.local['zone'],3),self.j('word3'),self.j('word4'))
        for n,word in enumerate(('targets','d0','d1','d2','d3')):
            self.ctx('word%d'%n)
            low,bound,w=self.param('lo','vertices',word)
            dest=self.mask(self.op('buffer.load.u64.le',w,self.conv(self.times(low,2),'usize')),65535)
            self.branch(self.intersect(self.cond('gt',dest,0),self.cond('ge',bound,dest)),self.j('insert',dest=dest))
    def emit(self):
        self.lines[0]='hia-asm.v1 hepta.hia.program.v9 paged_cinema'
        self.push('fn walk(directory:readbuf,rows:readbuf,targets:readbuf,d0:readbuf,d1:readbuf,d2:readbuf,d3:readbuf,scratch:mutbuf,root:u64,code:u64) -> (u32) effects(read,write,trap) entry(init)')
        self.ctx('init')
        a,b,c,d=self.param('directory','rows','targets','scratch')
        root,z=self.param('root','code')
        x,y,t,s=[self.size(q) for q in (a,b,c,d)]
        n=self.minus(self.right(x,3),1)
        nr=self.right(y,3)
        ne=self.right(self.minus(t,6),1)
        v=[self.mask(self.right(z,i*5),31) for i in range(3)]
        good=self.intersect(self.cond('ge',x,16),self.cond('eq',self.mask(x,7),0),
            self.cond('ge',y,8),self.cond('eq',self.mask(y,7),0),
            self.cond('ge',t,8),self.cond('eq',self.mask(t,1),0),
            self.cond('eq',s,self.output_bytes),self.cond('ge',MAX,n),self.cond('ge',n,root),
            self.union(self.cond('eq',z,0),self.cond('gt',root,0)),self.cond('lt',z,32768))
        for name in ('d0','d1','d2','d3'):
            size=self.size(self.local[name])
            good=self.intersect(good,self.cond('ge',size,14),self.cond('eq',self.mask(size,1),0))
        for i,rel in enumerate(v):
            good=self.intersect(good,self.union(self.legal(rel),self.cond('eq',self.right(z,i*5),0)))
        self.branch(good,self.j('start',vertices=n,nr=nr,ne=ne))
        self.begin()
        w,root,z=self.param('scratch','root','code')
        for i in range(11):self.write(w,i,0)
        self.initialize_extra(w)
        self.write(w,FIRST,root)
        self.branch(self.cond('eq',z,0),'ok()',self.j('layer',depth=0,front=FIRST,other=SECOND,active=1))
        self.ctx('layer')
        w,depth,active=self.param('scratch','depth','active')
        self.op('buffer.fill_range',w,self.offset(MARK),self.offset(BITWORDS),self.literal(0,'u8'),kind=None)
        self.write(w,self.plus(depth,8),active)
        self.move('source',index=0,amount=0,arcs=0)
        self.ctx('source')
        w,front,idx,directory,n,nr=self.param('scratch','front','index','directory','vertices','nr')
        src=self.read(w,self.plus(front,idx))
        # src is the input root or a previously checked endpoint.
        self.branch(self.cond('lt',self.mask(src,3),2),self.j('side0',src=src),self.j('side1',src=src))
        for side in range(2):
            self.ctx('side%d'%side)
            self.branch(self.cond('eq',self.mask(self.local['src'],1),0),self.j('head%d'%(2*side)),
                    self.j('head%d'%(2*side+1)))
        for i in range(4):self.emit_search(i)
        self.ctx('base')
        directory,src,nr=self.param('directory','src','nr')
        bounds=self.read(directory,src)
        p=self.mask(bounds,0xffffffff)
        end=self.right(bounds,32)
        self.branch(self.intersect(self.cond('ge',end,p),self.cond('ge',nr,end),
            self.cond('ge',13,self.minus(end,p))),self.j('peek',p=p,end=end))
        self.ctx('peek')
        p,end=self.param('p','end')
        self.branch(self.cond('lt',p,end),self.j('row'),self.j('next'))
        self.ctx('row')
        p,b,z=self.param('p','rows','code')
        r=self.read(b,p)
        self.branch(self.cond('eq',self.right(r,48),self.mask(z,31)),
            self.j('selectrow',z=r),self.j('peek',p=self.plus(p,1)))
        self.ctx('selectrow')
        z,ne=self.param('z','ne')
        lo=self.mask(z,0xffffff)
        hi=self.mask(self.right(z,24),0xffffff)
        self.branch(self.intersect(self.cond('ge',hi,lo),self.cond('ge',ne,hi)),
                    self.j('arcs',lo=lo,hi=hi,zone=0))
        self.ctx('arcs')
        lo,hi=self.param('lo','hi')
        self.branch(self.cond('lt',lo,hi),self.j('arc'),self.j('next'))
        self.emit_read()
        self.ctx('insert')
        root,w,dest,other,k,lo,arcs=self.param('root','scratch','dest','other','amount','lo','arcs')
        cell=self.plus(MARK,self.right(dest,6))
        bit=self.op('int.shl.checked',1,self.mask(dest,63))
        previous=self.read(w,cell)
        fresh=self.intersect(self.cond('eq',self.mask(previous,bit),0),self.cond('gt',self.xor(root,dest),0))
        fresh=self.gate(w,root,dest,fresh)
        self.write(w,cell,self.op('bit.or',previous,bit))
        # Never overwrite a committed output. A duplicate goes into reserved header word 11.
        self.write(w,self.select(fresh,self.plus(other,k),11),dest)
        self.move('arcs',lo=self.plus(lo,1),amount=self.plus(k,self.select(fresh,1,0)),arcs=self.plus(arcs,1))
        self.ctx('next')
        idx,active=self.param('index','active')
        more=self.plus(idx,1)
        self.branch(self.cond('lt',more,active),self.j('source',index=more),self.j('finish'))
        self.ctx('finish')
        w,z,d,f,g,count,arcs=self.param('scratch','code','depth','front','other','amount','arcs')
        self.write(w,0,count)
        self.write(w,1,g)
        self.write(w,self.plus(2,d),count)
        self.write(w,self.plus(5,d),arcs)
        after=self.right(z,5)
        self.branch(self.intersect(self.cond('gt',count,0),self.cond('gt',after,0)),
                    self.j('layer',code=after,depth=self.plus(d,1),front=g,other=f,active=count),'ok()')
        self.block('ok()')
        self.ret(0)
        self.finish()
def generate():
    p=Paged()
    p.emit()
    return ('\n'.join(p.lines)+'\n').encode('ascii')
if __name__=='__main__':
    dest=D/'pages.hepta'
    if dest.exists():assert dest.read_bytes()==generate()
    else:dest.write_bytes(generate())
