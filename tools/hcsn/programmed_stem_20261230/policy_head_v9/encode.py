"""Assemble a native v9 edit on active row-major binary32 bytes. No floating arithmetic at run time."""
from pathlib import Path
import sys,hashlib,struct
from fractions import Fraction
BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'policy_native'
def digest(b):return hashlib.sha256(b).hexdigest()
assert digest((OLD/'MANIFEST.json').read_bytes())=='9f81870e04a4de7b12b0437695415f25e07d7372c93a46641eed38ecd59bbd1b'
assert digest((OLD/'emit.py').read_bytes())=='27e730bbdc1a15680a146588702d6608e0ec0569cfcbacdb726d68ee5ac8f5e8'
sys.path.insert(0,str(OLD))
from emit import H
DIAG=13.217207951689742
OTHER=-0.7671590738238636
GAIN=Fraction(128,129)
def magnitude(h):
    assert 1<=h<=16
    return (Fraction(DIAG)+(2*h-17)*Fraction(OTHER))/GAIN
def rounding_table():
    return [struct.unpack('<I',struct.pack('<f',float(magnitude(h))))[0] for h in range(1,17)]
LUT=rounding_table()
HEADER=6
RAW=HEADER
CMP=RAW+1024
ALLOW=CMP+1024
FLIP=ALLOW+128
INPUT=FLIP+128
NEW=4
PREV=NEW+1024
WORDS=PREV+1024
OUTPUT=WORDS+128
class Head(H):
    def lut(self,h):
        value=0
        for j,x in enumerate(LUT,1):
            value=self.select(self.cond('eq',h,j),x,value)
        return value
    def levels(self,column):
        n=self.pop(column)
        return self.lut(n),self.xor(1<<31,self.lut(self.minus(16,n)))
    def lane(self,i,col,p,n):
        test=self.cond('gt',self.mask(self.right(col,i),1),0)
        return self.select(test,p,n)
    def packed(self,i,low,high,a,b,c,d):
        return self.plus(self.lane(i,low,a,b),self.times(self.lane(i,high,c,d),1<<32))
    def code(self):
        self.lines[0]='hia-asm.v1 hepta.hia.program.v9 bipolar_head'
        self.start('head',INPUT,OUTPUT)
        self.block('init(a:readbuf,b:mutbuf)')
        ctx,ver,exp,seq,cap,mode=[self.read('a',i) for i in range(6)]
        ok=self.intersect(self.cond('lt',ctx,2),self.cond('eq',ctx,exp),self.cond('eq',ver,seq),
                          self.cond('lt',mode,2),self.cond('lt',ver,1<<32),self.cond('lt',cap,2049),
                          self.cond('lt',self.plus(ver,mode),1<<32))
        self.write('b',0,ctx)
        self.write('b',1,self.plus(ver,mode))
        self.branch(ok,self.jump('scan','a','b',0,0,0,0,0,0))
        self.block('scan(u:readbuf,v:mutbuf,pair:u64,row:u64,low:u64,high:u64,price:u64,count:u64)')
        offset=self.plus('pair',self.times('row',64))
        raw=self.read('u',self.plus(RAW,offset))
        exp=self.read('u',self.plus(CMP,offset))
        def insert(x,b):
            bit=self.xor(self.mask(self.right(raw,b),1),1)
            return self.plus(x,self.op('int.shl.checked',bit,'row'))
        self.branch(self.cond('eq',raw,exp),
                    self.jump('collect','u','v','pair',self.plus('row',1),insert('low',31),insert('high',63),'price','count'))
        self.block('collect(f:readbuf,g:mutbuf,i:u64,r:u64,a0:u64,a1:u64,cost:u64,n:u64)')
        self.branch(self.cond('lt','r',16),self.jump('scan','f','g','i','r','a0','a1','cost','n'),
                    self.jump('derive','f','g','i','a0','a1','cost','n'))
        self.block('derive(s:readbuf,d:mutbuf,k:u64,y0:u64,y1:u64,c:u64,nc:u64)')
        j=self.times('k',2)
        valid=[]
        mask=[]
        child=[]
        for i in range(2):
            allow=self.read('s',self.plus(j,ALLOW+i))
            change=self.read('s',self.plus(j,FLIP+i))
            valid.append(self.intersect(self.cond('lt',allow,65536),self.cond('eq',self.mask(change,allow),change)))
            mask.append(change)
            encoded=self.xor('y'+str(i),change)
            child.append(encoded)
            self.write('d',self.plus(j,WORDS+i),encoded)
        score=self.plus('c',self.pop(mask[0]),self.pop(mask[1]))
        cc=self.plus('nc',*(self.select(self.cond('gt',m,0),1,0) for m in mask))
        coeff=[q for col in ['y0','y1',*child] for q in self.levels(col)]
        self.branch(self.intersect(*valid),self.jump('store','s','d','k',0,'y0','y1',*child,*coeff,score,cc))
        self.block('store(ss:readbuf,dd:mutbuf,kk:u64,rr:u64,x0:u64,x1:u64,w0:u64,w1:u64,'
                   'p0:u64,m0:u64,p1:u64,m1:u64,p2:u64,m2:u64,p3:u64,m3:u64,fees:u64,na:u64)')
        original=self.packed('rr','x0','x1','p0','m0','p1','m1')
        after=self.packed('rr','w0','w1','p2','m2','p3','m3')
        addr=self.plus('kk',self.times('rr',64))
        current=self.read('ss',self.plus(RAW,addr))
        self.write('dd',self.plus(NEW,addr),after)
        self.write('dd',self.plus(PREV,addr),current)
        args=('ss','dd','kk',self.plus('rr',1),'x0','x1','w0','w1','p0','m0','p1','m1','p2','m2','p3','m3','fees','na')
        self.branch(self.cond('eq',current,original),self.jump('again',*args))
        self.block('again(ls:readbuf,ld:mutbuf,bk:u64,br:u64,l0:u64,l1:u64,l2:u64,l3:u64,'
                   'b0:u64,b1:u64,b2:u64,b3:u64,b4:u64,b5:u64,b6:u64,b7:u64,fee:u64,changed:u64)')
        args=('ls','ld','bk','br','l0','l1','l2','l3','b0','b1','b2','b3','b4','b5','b6','b7','fee','changed')
        self.branch(self.cond('lt','br',16),self.jump('store',*args),
                    self.jump('continue','ls','ld',self.plus('bk',1),'fee','changed'))
        self.block('continue(cs:readbuf,cd:mutbuf,cp:u64,cf:u64,cn:u64)')
        self.branch(self.cond('lt','cp',64),self.jump('scan','cs','cd','cp',0,0,0,'cf','cn'),
                    self.jump('done','cs','cd','cf','cn'))
        self.block('done(ins:readbuf,outs:mutbuf,total:u64,cols:u64)')
        self.write('outs',2,'total')
        self.write('outs',3,'cols')
        limit=self.read('ins',4)
        mode=self.read('ins',5)
        valid=self.union(self.intersect(self.cond('eq',mode,0),self.cond('eq','total',0)),
                         self.intersect(self.cond('eq',mode,1),self.cond('gt','total',0)))
        self.branch(self.intersect(valid,self.cond('ge',limit,'total')),'ok()','refuse()')
        self.block('ok()')
        self.ret(0)
        self.block('refuse()')
        self.ret(2)
        self.finish()
def generate():
    h=Head()
    h.code()
    return ('\n'.join(h.lines)+'\n').encode('ascii')
if __name__=='__main__':
    with (BASE/'head.hepta').open('xb') as f:f.write(generate())
