"""HCSN output to one disposable Tk form. No user desktop or app input.

The host fixture owns the X server and constructs the target. The model
supplies a proposal only. The fixture independently verifies the content and
supplies its own single-purpose allowance for digits on this form only.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tkinter as tk

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from compiled_use import propose, verify

def check(ok):
    if not ok:
        raise ValueError("digit form precondition failed")


def binary(a,b,minus):
    # Two one-hot inputs -> 100 affine ReLU conjunctions -> ten sum or difference scores.
    left=[int(i==a) for i in range(10)]
    right=[int(i==b) for i in range(10)]
    scores=[0]*10
    for i in range(10):
        for j in range(10):
            scores[(i-j if minus else i+j)%10]+=max(0,left[i]+right[j]-1)
    check(sum(scores)==1)
    return scores.index(1)


def command(args,data=None,limit=15):
    return subprocess.run(args,input=data,check=True,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,timeout=limit).stdout


def predict(payload,android):
    if android:
        # adb already authorized on a lab device. No APK or app interaction.
        sh="""set -eu
umask 077
d=$(mktemp -d /data/local/tmp/hepta-form.XXXXXXXX)
trap 'rm -f "$d"/classes.dex; rmdir "$d"' EXIT
dd bs=1 count=5104 of="$d"/classes.dex 2>/dev/null
chmod 400 "$d"/classes.dex
CLASSPATH="$d"/classes.dex app_process /system/bin PenDevice"""
        dex=Path("classes.dex").read_bytes()
        check(len(dex)==5104 and sha256(dex).hexdigest()==
              "803951f0d2c0d73012ae36481c60c1d2896a8b1cc861d32344fd11cd84c8a94e")
        output=command(["adb","shell","-T",sh],dex+payload,40)
    else:
        output=command(["java","-cp",".","PenDevice"],payload)
    n,h,_,p=output.decode("ascii").strip().split()
    digits=bytes.fromhex(p)
    check(int(n)==len(digits)==20 and max(digits)<10 and h==sha256(digits).hexdigest())
    return digits


def message(pair,minus):
    a,b=pair
    return str(binary(a,b,minus))


def main(android):
    check("xvfb-run" in os.getenv("XAUTHORITY","") and os.getenv("DISPLAY","").startswith(":"))
    raw=Path('pen.hpc').read_bytes()
    check(sha256(raw).hexdigest()=="91d78522a1090e07711440276c30c776c1815f3541b5d658c4b093758976dfba")
    order=list(range(3498))
    random.Random(301226).shuffle(order)
    order=order[:20]
    cut=len(raw)-3498*16
    packet=raw[:4]+(20).to_bytes(4,'big')+raw[8:cut]+b''.join(
        raw[cut+i*16:cut+(i+1)*16] for i in order)
    digits=predict(packet,android)
    root=tk.Tk()
    root.title("Hepta local arithmetic")
    label=tk.Label(root)
    label.pack()
    field=tk.Entry(root,width=4)
    field.pack()
    submitted=[]
    field.bind("<Return>",lambda _:submitted.append(field.get()))
    output=[]
    errors=[]
    repeated=0
    rejected=0
    for i in range(10):
        pair=digits[i*2:i*2+2]
        minus=(i*9+pair[0])%3==1
        label.configure(text="subtract" if minus else "add")
        root.update()
        # The ACT cell reads the task from its own form, no ground truth.
        read_op=label.cget("text")
        check(read_op in ["subtract","add"])
        token=sha256(b"lab/digit/Tk/v1"+i.to_bytes(2,"big")+pair+read_op.encode()).digest()
        candidate=propose([("TypeText",message(pair,read_op=="subtract"))],i+1,token,4)
        check(candidate.authority=="DENY_ALL")
        for generation,allowed in ((i+2,4),(i+1,0)):
            try:
                verify(candidate,generation,token,allowed)
            except ValueError:
                rejected+=1
            else:
                raise RuntimeError("stale or masked action accepted")
        ((kind,text),)=verify(candidate,i+1,token,4)
        # The host recomputes only the operator on predictions. It cannot
        # confirm the actual identity of the handwritten digits.
        expect=(pair[0]+(-1 if minus else 1)*pair[1])%10
        check(kind=="TypeText" and text==str(expect))
        for attempt in range(2):
            field.delete(0,"end")
            field.focus_force()
            root.update()
            check(root.focus_get()==field and field.get()=="")
            command(["xdotool","type","--delay","5",text])
            root.update()
            if i==3 and attempt==0:
                field.delete(0,"end") # one deterministic dropped keystroke
            if field.get()!=text:
                errors.append(i)
                repeated+=1
                continue
            command(["xdotool","key","Return"])
            root.update()
            check(len(submitted)==i+1 and submitted[i]==text)
            break
        else:
            raise RuntimeError("lab effect budget exhausted")
        output.append([i,read_op,submitted[i]])
    root.destroy()
    check(len(submitted)==10 and rejected==20 and errors==[3])
    print(json.dumps(dict(order=order,packet_sha256=sha256(packet).hexdigest(),
        predictions=list(digits),platform="Android+Linux" if android else "JVM+Linux",
        outputs=output,negative_cases=rejected,observed_drops=errors,retries=repeated,
        accepted=len(submitted),host="local Xvfb/Tk only",external_effects=0,
        android_ui=False,authority="DENY_ALL"),sort_keys=True))


if __name__=="__main__":
    check(sys.argv[1:] in ([],["--android"]))
    main(bool(sys.argv[1:]))
