"""Nine bytes per existing ten-rule behavioral record, outside trial framing."""
from math import prod

from stream_owner import require
from ..student_teacher_sufficient import records as x

S,U,M,F,I,J,L = 1,2,3,4,6,7,8
RADIX = (688,3,11,512,17,17,17,17,257,257,257,257)
LIMIT = prod(RADIX)
WIDTH = 9
require(len(x.codec.KEYS)==RADIX[0] and (LIMIT-1).bit_length()==72,"fixed observation space")


def pack(row):
    require(type(row) is x.Fact,"closed behavioral record")
    overlaps = tuple(row.size[i]+row.net[i]-row.hit(i) for i in range(10))
    flags = (row.size[I] and row.contains(U,I),row.size[I] and row.contains(M,I),
             row.size[J] and row.contains(M,J),row.size[L] and row.contains(U,L),
             row.size[L] and row.contains(I,L),row.size[L] and row.contains(J,L),
             overlaps[I],overlaps[J],overlaps[L])
    require(all(f in (0,1) for f in flags),"singleton")
    bits = sum(int(f)<<i for i,f in enumerate(flags))
    first = (row.exact & -row.exact).bit_length()-1 if row.exact else 10
    fields = (row.state,row.target_class,first,bits,*overlaps[1:5],*row.size[1:5])
    value = 0
    for field,base in zip(fields,RADIX,strict=True):
        require(x.s.number(field,base),"digit")
        value = value*base+field
    return value.to_bytes(WIDTH,"big")


def unpack(task,raw):
    require(type(raw) is bytes and len(raw)==WIDTH,"record length")
    number = int.from_bytes(raw,"big")
    fields = []
    for base in reversed(RADIX):
        number,digit = divmod(number,base)
        fields.append(digit)
    require(number==0,"noncanonical record")
    state,kind,equal,bits,ys,yu,ym,yf,n,u,m,f = reversed(fields)
    b = [(bits>>i)&1 for i in range(9)]
    primitive = (0,S,U,M,F,F if f else U,I,J,L,F if f else J)
    sizes = (0,n,u,m,f,0,int(n>0),int(u>0),int(m>0))
    seen = (0,ys,yu,ym,yf,0,*b[6:])
    cross = {(U,I):b[0],(M,I):b[1],(M,J):b[2],(U,L):b[3],(I,L):b[4],(J,L):b[5],
             (I,J):b[0],(U,J):sizes[J],(M,L):sizes[L],
             (F,I):b[0]*b[1],(F,J):b[2],(F,L):b[3],(U,M):f,(U,F):f,(M,F):f}
    def overlap(i,j):
        a,b = sorted((primitive[i],primitive[j]))
        if not a:
            return 0
        if a==b or a==S:
            return sizes[b]
        return cross[a,b]
    size = tuple(sizes[a] for a in primitive)
    exact = 0 if equal==10 else sum(1<<i for i in range(10) if
                                    size[i]==size[equal]==overlap(i,equal))
    net = tuple(seen[p]-size[i]+int(kind>0 and bool(exact&(1<<i))) for i,p in enumerate(primitive))
    relation = 0
    for shift,(i,j) in enumerate(x.PAIRS):
        common = overlap(i,j)
        relation |= ((common==size[j])+2*(common==size[i]))<<(2*shift)
    return x.Fact(task,state,kind,net,size,exact,relation)
