"""Reproduce the frozen cross-rasterizer trial on an in-memory Swing surface."""
from pathlib import Path
from collections import defaultdict
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, features, __version__ as PIL_VERSION
import hashlib
import json
import subprocess
import tempfile
import fonts

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"pixel_cell"
PREV=HERE.parent/"pixel_font"
UP=[OLD/(x+".java") for x in ("Eye","Lens","Lab","Desktop")]
FILES=UP+[PREV/"Glyphs.java", PREV/"RESULTS.json"]
FILES+=[HERE/file for file in ("Transfer.java","fonts.py","run.py","PROTOCOL_ZH.md")]
JAVA=["java","-Djava.awt.headless=true","-Xmx192m"]
ROLES=["keys","echo","both"]
ARMS="RAW PEN GATE ASSIGN OLD_DICT BASE_DICT BASE_NORM".split()
POSES=[("base",1.,0,0),("shift",1.,3,-2),("small",.82,0,0),("large",1.12,-2,2)]
CHARS="0123456789+-/=%.:X?# "
COLS=("n good wrong stores taps clears undo edits seen empty done reset falseDone "
      "missedUndo residual foreignTrials foreignPresses").split()
SINGLE="n correct wrong rejected".split()


def hashes():
    return {"files":{f.relative_to(HERE.parent).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
                     for f in FILES},
            "fonts":fonts.digests(),"pillow":PIL_VERSION,"freetype":features.version("freetype2")}


def render(font,char,scale,dx,dy):
    alpha=Image.new("L",(80,80))
    if char!=" ":
        ImageDraw.Draw(alpha).text((20,20),char,font=font,fill=255)
        bounds=alpha.getbbox()
        if bounds is None:
            raise ValueError("nonblank symbol missing")
        t=alpha.crop(bounds)
        if scale!=1:
            t=t.resize(tuple(max(1,round(n*scale)) for n in t.size),Image.Resampling.LANCZOS)
        x,y=(40-t.width)//2+dx,(40-t.height)//2+dy
        inner=Image.new("L",(38,38))
        inner.paste(t,(x-1,y-1))
    else:
        inner=Image.new("L",(38,38))
    out=Image.new("L",(40,40))
    out.paste(inner,(1,1))
    return out.tobytes()


def packet():
    assert len(CHARS)==21 and CHARS[17]=="X" and CHARS[12]=="/"
    data=bytearray(b"GLYPHS01")
    names=[]
    for name,raw in fonts.read():
        names.append(name)
        font=ImageFont.truetype(BytesIO(raw),27,layout_engine=ImageFont.Layout.BASIC)
        for _,s,dx,dy in POSES:
            for c in CHARS:
                data.extend(render(font,c,s,dx,dy))
    assert len(data)==8+40*40*21*4*10
    return bytes(data),names


def compile_trial(root):
    source=UP[-1].read_text()
    for old,new in [
        ("    private Desktop() {","    static Desktop fontCanvas() {return new Desktop();}\n"
                                   "    private Desktop() {"),
        ("display(g,lab.glyph(cell+5),0,0)","Transfer.display(g,lab.glyph(cell+5),0,0,true)"),
        ("display(g,lab.glyph(1+k),40*k,40)","Transfer.display(g,lab.glyph(1+k),40*k,40,false)")
    ]:
        assert source.count(old)==1
        source=source.replace(old,new)
    desktop=root/"Desktop.java"
    desktop.write_text(source)
    subprocess.run(JAVA+["-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none",
                        "-source","8","-target","8","-Xlint:all,-options,-serial",
                        "-classpath",str(root),"-d",str(root),*map(str,UP[:3]),
                        str(desktop),str(PREV/"Glyphs.java"),str(HERE/"Transfer.java")],
                   cwd=root,check=True)


def bump(bucket,arm,items):
    count=bucket.setdefault(arm,[0]*len(items))
    for i,n in enumerate(items):
        count[i]+=n


def summarize(output,names):
    prior=json.loads((PREV/"RESULTS.json").read_text())
    legacy={h for s in prior["font_digests"].values() for h in s["digit_sha256"]}
    one=defaultdict(lambda:defaultdict(dict))
    tasks=defaultdict(lambda:defaultdict(dict))
    single_data={}
    seen=set()
    glyphs=defaultdict(list)
    same=0
    domain=lambda f:"control" if f<2 else "held"
    for line in output.splitlines():
        row=line.split("\t")
        kind,f,p=row[:3]
        f=int(f)
        p=int(p)
        split=domain(f)
        pose=POSES[p][0]
        key=f"{f}_{pose}"
        if kind=="C":
            i=int(row[3])
            sample=single_data.setdefault(key,{"predictions":[], "scores":[]})
            labels=json.loads(row[4])
            assert len(labels)==len(ARMS) and i==len(sample["predictions"])
            sample["predictions"].append(labels)
            sample["scores"].append([round(float(row[6]),6),round(float(row[7]),6),int(row[8])])
            same+=int(labels[1]==int(row[5]))
            cat="digit" if i<10 else "symbol" if i<20 else "blank"
            if i<10:
                glyphs[split].append(row[9])
            for arm,y in zip(ARMS,labels):
                counts=[1,int(y==i),int(y>=0 and y!=i),int(y<0)]
                bump(one[split][cat],arm,counts)
                bump(one[split][cat+"_"+pose],arm,counts)
        elif kind=="A":
            y=json.loads(row[3])
            single_data[key]["assigned"]=y
            for i,label in enumerate(y):
                bump(one[split]["assigned"],"ASSIGN",
                     [1,int(label==i),int(label>=0 and label!=i),int(label<0)])
        else:
            _,_,_,fault,role,i,a,history,counts,foreign=row
            assert kind=="T" and a in ARMS and 0<=int(i)<8
            code=(key,fault,role,i,a)
            assert code not in seen
            seen.add(code)
            v=json.loads(counts)
            assert len(history)==v[3] and v[10]==1
            value=[1,*v[:11],v[9]-v[0],int(v[2]>v[5]),1-v[8],
                   int(foreign)>0,int(foreign)]
            assert len(value)==len(COLS)
            if fault=="normal":
                role=ROLES[int(role)-1]
                bump(tasks[split][role],a,value)
                bump(tasks[split][role+"_"+pose],a,value)
            else:
                assert p==0 and role=="3"
                bump(tasks[split][fault],a,value)
    assert len(seen)==8960 and len(single_data)==40
    assert all(len(s["predictions"])==21 and len(s["assigned"])==10 for s in single_data.values())
    return dict(arms=ARMS,chars=CHARS,fonts=names,schema=COLS,single_schema=SINGLE,
                singles=one,samples=single_data,tasks=tasks,n_tasks=len(seen),
                glyphs={s:dict(n=len(h),distinct=len(set(h)),overlap_jdk=sum(x in legacy for x in h))
                        for s,h in glyphs.items()},
                held_control_overlap=len(set(glyphs["held"])&set(glyphs["control"])),
                pen_distance_equal=same,
                trace_sha256=hashlib.sha256(output.encode()).hexdigest())


def main():
    lock=(HERE/"FROZEN.json").read_bytes()
    assert hashes()==json.loads(lock)
    digest=hashlib.sha256(lock).digest()
    seed=int.from_bytes(digest[:4],"big")&0x7fffffff
    data,names=packet()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        root=Path(tmp)
        compile_trial(root)
        output=subprocess.check_output(JAVA+["-cp",str(root),"lab.hepta.eye.Transfer",str(seed)],
                                       cwd=root,input=data).decode("ascii")
    report=summarize(output,names)
    report.update(seed=seed,lock_sha256=digest.hex(),packet_sha256=hashlib.sha256(data).hexdigest())
    assert hashes()==json.loads(lock)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
