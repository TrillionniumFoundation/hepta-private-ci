"""One causally isolated four-event lexical frame per English prompt.

No account, application, mobile bridge or network. This file is an entry point
for the package produced by role_build.py, not the repository source layout.
"""
import argparse
import binascii
from hashlib import sha256
from pathlib import Path
import json
import warnings
import numpy as np
import cell_workbench as cell
import role_head as head
import role_clock as clock
import role_integer as ints
import slot_channel
import home_field
import edit_home
import dialogue_memory as temporal
import dialogue_transition as gate

ROOT=Path(__file__).resolve().parent
NARROW=("AddToPlaylist","BookRestaurant","GetWeather","PlayMusic","RateBook",
        "SearchCreativeWork","SearchScreeningEvent")
check=ints.require


def verify():
    for s in (ROOT/'SHA256SUMS').read_text().splitlines():
        value,k=s.split('  ',1)
        check(sha256((ROOT/k).read_bytes()).hexdigest()==value,"package: "+k)


def pack(raw,top,lines):
    flags,veto=head.observe(lines)
    word=slot_channel.field(lines)
    note=temporal.request(lines)
    # 7 tag bits, 5 pairs (6 label bits + 10 score bits), 30 cues, 7 control bits.
    accum=0x59
    for label,score in top:
        check(0<=label<64 and 0<=score<1024,"rank")
        accum=accum<<16|label<<10|score
    for u in flags:
        accum=accum<<1|u
    accum=accum<<7|veto<<6|int(note)<<5|word
    check(accum.bit_length()==124,"header")
    checksum=binascii.crc_hqx(bytes(raw)+accum.to_bytes(16,'big'),65535)
    accum=accum<<16|checksum
    return raw+[(accum>>(5*i))&31 for i in range(27,-1,-1)]


def unpack(digits):
    check(len(digits)==56 and all(type(v)==int and 0<=v<32 for v in digits),"five-bit domain")
    raw=digits[:28]
    v=sum(x<<(5*(27-i)) for i,x in enumerate(digits[28:]))
    data=v>>16
    check(binascii.crc_hqx(bytes(raw)+data.to_bytes(16,"big"),65535)==v&65535,"frame integrity")
    code,ask,veto=data&31,(data>>5)&1,(data>>6)&1
    data>>=7
    flags=[(data>>i)&1 for i in range(29,-1,-1)]
    data>>=30
    ranks=[((data>>(16*i+10))&63,(data>>(16*i))&1023) for i in range(4,-1,-1)]
    check(data>>80==0x59 and len(set(k for k,_ in ranks))==5 and
          ranks==sorted(ranks,key=lambda t:(-t[1],t[0])),"header or rank order")
    return raw,ranks,flags,veto,ask,code


def project(engine,lines):
    check(0<len(lines)<=128 and all(type(s)==str and 0<len(s.strip()) and len(s)<=1024 for s in lines),
          "nonempty lines, at most 128 prompts of 1024 characters")
    names,vocab,field,default=home_field.build()
    rules=json.loads((ROOT/"home.json").read_text())["terms"]
    x,p,e,_=edit_home.features(lines,names,vocab,field,default,rules)
    scores=edit_home.word_sum(x,engine)
    check(np.array_equal(scores,p+e),"home projection")
    lexical,priority=cell.tc.features(lines,ROOT)
    raw=np.rint(lexical[:,:,:14]*32).astype(np.int64).reshape(-1,28)
    words=[]
    for values,vector,text in zip(raw.tolist(),scores.tolist(),lines):
        top=sorted(enumerate(vector),key=lambda p:(-p[1],p[0]))[:5]
        words.append(pack(values,top,text))
    return words,names,priority


def transfer(engine,words):
    with np.load(ROOT/"stable_clock.npz",allow_pickle=False) as z:
        p={k:z[k] for k in z.files}
    rows=np.array(words,dtype="<i8").reshape(-1,28).tolist()
    data,receipt=clock.propagate(p,engine,rows,ints.run_local)
    return np.array(data).reshape(-1,56).tolist(),receipt


def read(engine,words,priority):
    # From here on there is no text, first-stage scores, or target input.
    result=[]
    for values in words:
        raw,top,flags,veto,ask,code=unpack(values)
        x=tuple(int(v)*(cell.Q//32) for v in raw)+(0,)*4
        with np.load(ROOT/"intent.npz",allow_pickle=False) as z:
            half,combine=z["half"].tolist(),z["combine"].tolist()
        y,_=cell.checked(engine,x,half,cell.ZERO)
        votes,_=cell.checked(engine,y+(0,)*12,combine,cell.ZERO)
        small=int(priority[np.asarray(votes[:7])[priority].argmax()])
        wide=top[0][0]
        (seven,a),(large,b)=head.read(engine,flags,veto,small,wide)
        selected=gate.apply(engine,wide,large)
        # Two unused feedback positions are omitted by the compact release.
        result.append((ask,[small,0,seven,a,wide,0,large,b,code,selected]))
    return result


def analyze(lines,native=False):
    verify()
    warnings.simplefilter("error",RuntimeWarning)
    engine=cell.h.CarryNative() if native else cell.h.CarryAssembly()
    words,names,priority=project(engine,lines)
    data,stats=transfer(engine,words)
    check(data==words,"transport")
    states=read(engine,data,priority)
    streams=list(temporal.run(engine,((i==0,s,a) for i,(s,a) in enumerate(states))))
    turns=[]
    for (ask,a),joint in zip(states,streams):
        roles={k:[NARROW[joint[i*2]],names[joint[i*2+1]]] for i,k in enumerate(temporal.ARMS)}
        turns.append(dict(proposals=roles,request_event=bool(ask),field=slot_channel.decode(a[8]),
                          matched=[bool(a[3]),bool(a[7] and a[6]==a[9])],
                          transition_rejected=a[6]!=a[9],execution=False))
    return dict(turns=turns,numeric=stats,h_calls=engine.calls,engine=engine.backend,
                service_actions=0,admission=False)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description="Offline domain proposals. Use English inputs.")
    ap.add_argument("turn",nargs="+")
    ap.add_argument("--all-arms",action="store_true")
    a=ap.parse_args()
    result=analyze(a.turn)
    if not a.all_arms:
        for turn in result["turns"]:
            turn["proposals"]={k:v for k,v in turn["proposals"].items() if k in ("current","coupled")}
    print(json.dumps(result,indent=2,ensure_ascii=False,sort_keys=True))
