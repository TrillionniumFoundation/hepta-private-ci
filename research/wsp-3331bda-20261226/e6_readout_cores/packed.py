"""Round sparse cut multipliers only after rechecking strict rational negativity."""
from adaptive import *
from base64 import b85encode
from lzma import compress

def code(buf,x):
    assert type(x) is int and x>=0
    while x>=128:
        buf.append(128|(x&127))
        x>>=7
    buf.append(x)

class Packed(Adaptive):
    def __init__(self,*args):
        super().__init__(*args)
        self.buffer=bytearray()
        self.terms=0
        self.shifts=Counter()
    def compress_proof(self,g,steps,r):
        tasks=[self.tasks[i] for i in g]
        for bits in (9,12,16,21,30,40):
            shift=40-bits
            reduced=[]
            for group in steps:
                terms=[]
                for j,w in sorted(group):
                    v=((w+((1<<shift)//2))>>shift)<<shift
                    if v>0:terms.append([j,v])
                reduced.append(terms)
            if not all(reduced):
                continue
            value=confirm(tasks,reduced)
            if value is not None and value<0:
                self.shift=shift
                self.shifts[bits]+=1
                return reduced,value
        raise AssertionError('original exact cut did not replay')
    def emit(self,value):
        if type(value) is int:
            code(self.buffer,1+value)
            return
        code(self.buffer,0)
        code(self.buffer,len(value))
        code(self.buffer,self.shift)
        for terms in value:
            code(self.buffer,len(terms))
            prev=0
            for j,w in terms:
                code(self.buffer,j-prev)
                prev=j
                code(self.buffer,w>>self.shift)
                self.terms+=1

def write(tree,report):
    encoded=b85encode(compress(bytes(tree.buffer),preset=5))
    chunks=[encoded[k:k+75000] for k in range(0,len(encoded),75000)]
    report.update(encoded=sha256(encoded).hexdigest(),parts=len(chunks),
                  bytes=len(encoded),terms=tree.terms)
    print('storage',len(tree.buffer),len(encoded),len(chunks),tree.terms,tree.shifts,flush=True)
    for i,block in enumerate(chunks):
        with (OUT/('proof%02d.txt'%i)).open('xb') as f:
            f.write(block+b'\n')
    save('packed.json',report,'run')

if __name__=='__main__':
    tasks,_=data()
    tree=Packed(tasks,23500,5,0)
    result=tree.go()
    print('finish',result['negative'],len(result['tasks']),result['stats'],
          result['digest'],(clock()-tree.start)*1.e-9,flush=True)
    if result['negative']:
        write(tree,result)
