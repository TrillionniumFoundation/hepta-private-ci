"""A readout-weight gate. No original words or perturbations enter the gate itself."""
from pathlib import Path
from collections import Counter
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bank_core import check,rows,pinned,BANK_PIN,INITIAL,ZERO
from bank_port import Stream,Port
from bank_verify import expected,aliases
TAGS=('B','A','pair')
def anchors(xs):return tuple(xs[j]for j in (26,28,30,32))
class Gate:
    def __init__(self):
        self.weight=(1,0,0)
        self.history=[]
    def observe(self,old):
        # old = three tuples of 35 immutable scores. Only four ports per rail are read.
        before=self.weight.index(1)
        p=anchors(old[2])
        index=next(j for j in range(before,3)if anchors(old[j])==p)
        if index!=before:
            target=tuple(int(j==index)for j in range(3))
            self.history.append(tuple(b-a for a,b in zip(self.weight,target)))
            self.weight=target
        return before,index
    def rollback(self):
        while self.history:
            delta=self.history.pop()
            self.weight=tuple(w-d for w,d in zip(self.weight,delta))
        check(self.weight==(1,0,0),'gate inverse')
def trial(bank,so,elf):
    port=Port(so,elf)
    names,_,_=rows(bank);b=json.loads(pinned(bank,BANK_PIN))
    stream=Stream(port);gate=Gate();edited=[];modes=[];saved=[]
    for d in [0,1,2,3,1,0]:
        errors=[0,0,0,0];roles=Counter()
        for f in range(256):
            w=((f*29)&1023,(f*317+11)&1023,(f*121+699)&1023,1023-f)
            noise=tuple(((d if ((i+3*f)%5)<2 else -d),)*10 for i in range(40))
            mask=(f*3)%32;out=stream.step(w,(f//3)&1,noise,mask)
            base=[out[t][1]for t in TAGS]
            i,j=gate.observe(base)
            roles[TAGS[j]]+=1
            # The reference words are exposed only after the weight update.
            target=expected(b,w);correct=aliases(target,names,mask)
            for k in range(3):errors[k]+=int(base[k]!=target)
            errors[3]+=int(base[j]!=target or out[TAGS[j]][2]!=correct)
            if i!=j:
                change=sum(x!=y for x,y in zip(base[i],base[j]))
                check(change>0 and base[i]!=target and base[j]==target,'strict gain')
                edited.append(dict(epoch=len(modes),frame=f,delta=gate.history[-1],rescued=change))
            check(errors[3]==0,'routing loss')
            if d==2 and not saved and base[0]!=target:saved.extend(base)
        modes.append(dict(d=d,wrong_frames_B_A_pair_gate=errors,chosen=roles))
    check(1<=len(edited)<=2 and len(saved)==3,'missing diagnostic')
    gate.rollback()
    check(saved[0]!=saved[2],'rollback diagnostic')
    previous,chosen=gate.observe(saved)
    check(previous==0 and chosen>0,'must recheck after undo')
    return dict(modes=modes,updates=edited,gate_rechecked_after_rollback=True)
if __name__=='__main__':print(json.dumps(trial(*sys.argv[1:]),sort_keys=True,indent=1))
