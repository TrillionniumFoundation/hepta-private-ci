"""Source-only exact word utilities; importing this module performs no data work."""
import struct

MASK64=(1<<64)-1
MAG64=(1<<63)-1
EXP64=0x7ff0000000000000

def need(ok,message):
    if not ok:raise ValueError(message)

def u64(raw):
    need(type(raw) is bytes and len(raw)==8,"one original binary64 word")
    return int.from_bytes(raw,"little")

def finite(word):
    return type(word) is int and 0<=word<=MASK64 and (word&EXP64)!=EXP64

def numeric_key(word):
    need(finite(word),"finite binary64 comparison word")
    if (word&MAG64)==0:word=0
    return ((~word)&MASK64) if (word>>63) else (word|(1<<63))

def compare(a,b):
    x,y=numeric_key(a),numeric_key(b)
    return (x>y)-(x<y)

def encode_original_number(value,counters):
    need(type(value) in (int,float),"original JSON numeric type")
    raw=struct.pack("<d",value);word=u64(raw)
    need(finite(word),"finite original JSON-to-binary64 word")
    if type(value) is int:
        n,d=struct.unpack("<d",raw)[0].as_integer_ratio()
        need(d==1 and n==value,"integer remains exact in original binary64 semantics")
    counters["original_numeric_words_encoded"]+=1
    return word

def nonnegative(word):
    need(finite(word),"finite nonnegative test word")
    return not(word>>63) or (word&MAG64)==0

def positive(word):
    need(finite(word),"finite strict-positive test word")
    return not(word>>63) and (word&MAG64)!=0

def first_legal(words,mask,counters):
    need(type(words) in (list,tuple) and len(words)==6,"complete six scores")
    need(type(mask) is int and 1<=mask<=63,"nonempty original legal mask")
    need(all(finite(w) for w in words),"all six finite output words")
    best=None
    for a in range(6):
        if not(mask&(1<<a)):continue
        if best is None:best=a
        else:
            counters["host_score_comparisons"]+=1
            if compare(words[a],words[best])>0:best=a
    counters["host_argmax_rows"]+=1
    return best

def exact_f32_lift(word):
    need(type(word) is int and 0<=word<(1<<32),"one fixed F32 endpoint word")
    sign=(word>>31)<<63;e=(word>>23)&255;f=word&((1<<23)-1)
    need(e!=255,"finite F32 endpoint")
    if e==0:
        if f==0:return sign
        k=f.bit_length()-1
        return sign|((k+874)<<52)|((f-(1<<k))<<(52-k))
    return sign|((e+896)<<52)|(f<<29)

def head_words_from_model(model):
    need(type(model) is dict and type(model.get("network")) is dict,"full original model")
    net=model["network"]
    need(len(net["w2"])==4 and len(net["b2"])==4 and all(len(r)==48 for r in net["w2"]),"original four 48+bias heads")
    return b"".join(struct.pack("<d",v) for a in range(4) for v in net["w2"][a]+[net["b2"][a]])

def model_numeric_words(model):
    net=model["network"]
    need(len(net["w1"])==48 and all(len(r)==85 for r in net["w1"]) and len(net["b1"])==48,"original 85-to-48 body")
    raw=b"".join(struct.pack("<d",v) for row in net["w1"] for v in row)
    raw+=b"".join(struct.pack("<d",v) for v in net["b1"])
    raw+=head_words_from_model(model)
    need(len(raw)==4324*8,"complete4324 numeric model words")
    need(all(finite(u64(raw[j:j+8])) for j in range(0,len(raw),8)),"all finite full model words")
    return raw

