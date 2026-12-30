"""Use only private X11 windows. No command or argument comes from a user."""
from isolate import HERE,BINARY,quiet,application,tree,check,private
import hashlib,json,os,re,time
from pathlib import Path
from collections import Counter

FILE=Path("/etc/X11/app-defaults/XCalc")
MAN=Path("/usr/share/man/man1/xcalc.1.gz")
def sha(b):
    return hashlib.sha256(b).hexdigest()


def parse(screen):
    check(screen.count('("xcalc" "XCalc")')==1,"one calculator")
    pat=r"^(\s+)(0x[0-9a-f]+) .+?\s+([0-9]+)x([0-9]+)[+-]\d+[+-]\d+\s+\+(\d+)\+(\d+)\s*$"
    lines=[]
    for line in screen.splitlines():
        m=re.match(pat,line)
        if m:
            level,lenid,w,h,x,y=m.groups()
            lines.append((len(level),int(lenid,16),int(w),int(h),int(x),int(y)))
    check(len(lines)==69,"expected XCalc 1.1.2 tree")
    count=Counter(a[0] for a in lines)
    buttons=[a for a in lines if count[a[0]]==56]
    labels=[a for a in lines if count[a[0]]==10]
    check(len(labels)==10 and len(buttons)==56,"calculator roles")
    lcd=max(labels,key=lambda v:v[2])
    buttons=sorted(sorted(buttons,key=lambda v:v[2])[:55],key=lambda v:(v[5],v[4]))
    check(len({a[4] for a in buttons})==5 and len({a[5] for a in buttons})==11,"5 by 11")
    return lines[0],lcd,buttons


def role_map():
    body=FILE.read_text()
    labels={int(i):s for i,s in re.findall(r"^XCalc\*ti\.button(\d+)\.label:\s*([^\s]+)",body,re.M)}
    check(set(labels)==set(range(1,56)),"key declarations")
    idx={s:i-1 for i,s in labels.items() if s in list("0123456789+-*=()")+["AC","CE/C"]}
    check(len(idx)==18 and labels[35]==r"\270" and
          re.search(r"^XCalc\*ti\.button35\.translations:.*divide\(\)",body,re.M),"finite buttons")
    idx["/"]=34
    return idx


def point(w):
    return w[4]+w[2]//2,w[5]+w[3]//2


class Pilot:
    def __init__(self,proc):
        private()
        self.proc=proc
        self.layout=parse(tree())
        self.window,self.lcd,buttons=self.layout
        self.keys={k:buttons[j] for k,j in role_map().items()}
        self.presses=0

    def click(self,w):
        private()
        check(self.proc.poll() is None and self.layout==parse(tree()),"session changed")
        check(w==self.lcd or w in self.keys.values(),"scope")
        x,y=point(w)
        quiet(["/usr/bin/xdotool","mousemove",str(x),str(y),"mousedown","1","mouseup","1"])
        self.presses+=1
        time.sleep(.025)

    def press(self,k):
        self.click(self.keys[k])

    def selection(self):
        self.click(self.lcd)
        s=quiet(["/usr/bin/xclip","-selection","primary","-out"],2).decode("ascii").strip()
        check(re.fullmatch(r"[+-]?\d+\.?",s),"not numeric")
        return s


def smoke():
    with application() as proc:
        p=Pilot(proc)
        values=[]
        for op in ("AC","2","+","3","=","AC"):
            p.press(op)
            values.append(p.selection())
        check([int(s.rstrip(".")) for s in values]==[0,2,2,3,5,0],"live result")
        return dict(version=quiet([BINARY,"-version"]).decode().strip(),mode="TI",keys=["AC","2","+","3","=","AC"],
                    observed=values,left_clicks=p.presses,button_count=len(p.layout[2]),width=p.window[2],height=p.window[3],
                    sha256={p.name:sha(p.read_bytes()) for p in (Path(BINARY),MAN,FILE)})


def probe():
    from live import explore
    return explore()
