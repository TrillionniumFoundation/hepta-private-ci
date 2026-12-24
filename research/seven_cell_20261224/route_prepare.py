"""Compile a read-only fixed decision table and construct both real local partitions."""
from pathlib import Path
import struct
import sys

from lag_native import NA,P,Native
from lag_predict import TRAIN,SIZE
from lag_data import stations
from lag_score import check_outputs,indices
from room_data import check,digest,encode
from site_data import HERE,read,write


def compile_masks(state,api):
    words=struct.unpack("<371I",state)
    parent=words[7:35]
    probabilities=[api.call("niche_word",w,0)>>32 for w in parent]
    base=sum(int(q>=P//2)<<k for k,q in enumerate(probabilities))
    def pack(start):
        code=0
        for i,cell in enumerate(words[start:start+112]):
            side=api.call("lag_shrink",cell,probabilities[i//4])>=P//2
            code|=int(side)<<i
        return code.to_bytes(14,"little")
    return base,pack(259),pack(35)


def prepare(source,root,word,lag,out):
    meta=check_outputs(source,root)
    out.mkdir()
    inputs=bytearray()
    partitions=[bytearray(),bytearray()]
    answers=[bytearray() for _ in range(6)]
    api=Native(word,lag)
    stats={}
    total=0
    for name,signature,v in stations(source):
        check(meta["records"][name]["signature"]==signature,"series")
        state=(root/(name+".state")).read_bytes()
        base,res,lagbits=compile_masks(state,api)
        inputs.extend(struct.pack("<I",base)+res+lagbits+state[7*4:147*4])
        observations=v[TRAIN-1:-1]
        check(len(observations)==10200,"starts")
        inputs.extend(struct.pack("<10200I",*observations))
        expected=(root/(name+".bin")).read_bytes()
        conditional=0
        def code(buf,b):
            return (buf[b//2]>>(4*(b%2)))&15
        for i in range(TRAIN,SIZE-1):
            rates=struct.unpack_from("<7I",expected,(i-TRAIN)*28)
            sides=[int(x>=P//2) for x in rates]
            for j,arm in enumerate((3,2,0,0,0,0)):
                answers[j].append(sides[arm])
            _,b,change,_,level=indices(v[i-1],v[i],i%24)
            conditional+=int(code(lagbits,b) not in (0,15))
            check(sides[0]==(code(lagbits,b)>>(change%4))&1 and
                  sides[2]==(code(res,b)>>(level%4))&1 and sides[3]==(base>>b)&1,"preserved")
            target=v[i+1]
            for arm in [0,1]:
                present=target!=NA and (target>=75000)==arm
                partitions[arm].extend(struct.pack("<4I",total,arm,int(present),target if present else NA))
            total+=1
        stats[name]=dict(nonconstant=sum(code(lagbits,b) not in (0,15) for b in range(28)),
                         conditional=conditional,lag=lagbits.hex(),level=res.hex(),parent=base)
    check(total==122388,"schedule")
    pins={}
    for key,data in [("station",inputs),("low",partitions[0]),("high",partitions[1])]:
        path=out/(key+".bin")
        with path.open("xb") as f:
            f.write(data)
        path.chmod(0o400)
        pins[key]=digest(data)
    result=dict(stats=stats,files=pins,expected=digest(b"".join(answers)),calls=api.report(),
                freeze=digest(encode(meta)))
    write(out/"spec.json",result)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(prepare(*map(Path,sys.argv[1:]))))
