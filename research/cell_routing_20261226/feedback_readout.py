"""HMCELL3 numerical feedback readout, not a permission, dispatch or reward API."""
from struct import pack,unpack,unpack_from
from native_entry import WordMachine

S=4096
Q=S*S
RAW=b"HMFDR001"
STRICT=b"HMFDA001"
MAGIC=b"HMCELL3\x00"


def artifact(h,k,weights):
    return pack("<8sHHHHII",MAGIC,1,8,h,k,S,len(weights))+pack(f"<{len(weights)}h",*weights)


def wire(model,state,mode=STRICT):
    return pack("<8s8Q",mode,*state)+model


def capacity(h,k):
    return 8*(22+k),8*(16+2*h)


def clip(x,limit):
    return max(-limit,min(limit,x))


def readback(data,k):
    seq=unpack(f"<{22+k}q",data)
    return dict(words=list(seq[:8]),logits=list(seq[8:8+k]),drive=list(seq[8+k:12+k]),
                gain=list(seq[12+k:16+k]),noise=list(seq[16+k:20+k]),bits=seq[-2],
                eligible=seq[-1])


def reference(data,out,work):
    if len(data)<96:
        return 1,None
    mode,*state=unpack_from("<8s8Q",data)
    magic,version,dim,h,k,scale,count=unpack_from("<8sHHHHII",data,72)
    if (mode not in (RAW,STRICT) or magic!=MAGIC or version!=1 or dim!=8 or
            not 1<=h<=1024 or not 4<=k<=32 or scale!=S):
        return 2,None
    a,b=capacity(h,k)
    if count!=9*h+(h+1)*k or len(data)!=96+2*count or out<a or work<b:
        return 1,None
    if max(state)>Q:
        return 2,None
    model=unpack_from(f"<{count}h",data,96)
    v=model[9*h:]
    weights=[model[j:j+h] for j in range(0,9*h,h)]
    heads=[v[j:j+k] for j in range(0,len(v),k)]
    lengths=[sum(abs(x) for x in column) for column in zip(*weights[:8],strict=True)]
    g=[]
    n=[]
    for column in list(zip(*heads[:-1],strict=True))[:4]:
        g.append(sum(abs(x)*u for x,u in zip(column,lengths,strict=True)))
        n.append(sum(abs(x)*(S+u) for x,u in zip(column,lengths,strict=True)))
    legal=int(max(g)<=Q and max(n)<=2*Q)
    if not legal and mode==STRICT:
        return 3,None
    words=[(2*x-Q+S//2)//S for x in state]
    def affine(rows,input_words):
        extended=[*input_words,S]
        return [sum(b*z for b,z in zip(extended,line,strict=True))
                for line in zip(*rows,strict=True)]
    hidden=[clip((x+S//2)//S,S) for x in affine(weights,words)]
    logits=affine(heads,hidden)
    drives=[clip(z,Q) for z in logits[:4]]
    bits=sum(1<<j for j,z in enumerate(logits) if z>=0)
    return 0,pack(f"<{22+k}q",*words,*logits,*drives,*g,*n,bits,legal)


class Readout(WordMachine):
    image="7278864825f7ed959e1cf445998823b2341dba89074cd2d45376d8df9fc022f4"

    def evaluate(self,model,state,mode=STRICT):
        h,k=unpack_from("<HH",model,12)
        length,scratch=capacity(h,k)
        code,payload=self.invoke(wire(model,state,mode),length,scratch)
        if code:
            raise ValueError(f"HMCELL3 numerical refusal {code}")
        return readback(payload,k)
