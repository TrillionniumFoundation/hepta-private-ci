"""Reproducible, isolated Swing experiment. The font sources remain on the local host."""
from collections import Counter,defaultdict
from io import BytesIO
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from PIL import Image,ImageDraw,ImageFilter,ImageFont

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TR=ROOT/"pixel_transfer"
sys.path.insert(0,str(TR))
import run as old
import fonts

CHARACTERS="0123456789+-/=%.:X?#IlOZSB!|*()[]& "
ARMS="PEN GATE NEG GEO DUAL STRICT FORCE SAFE_FORCE".split()
ORIGINAL=ROOT/"pixel_cell"
FILES=[ORIGINAL/(n+".java") for n in ("Eye","Lens","Desktop","Lab")]
FILES+=[ROOT/"pixel_font"/"Glyphs.java",ROOT/"pixel_sparse"/"Sparse.java"]
FILES+=[TR/n for n in ("Transfer.java","run.py","fonts.py","FROZEN.json","RESULTS.json","DISJOINT.json")]
FILES+=[HERE/n for n in ("Reject.java","PROTOCOL_ZH.md","study.py")]
TASK=("n good wrong stores taps clears undo edits seen empty done reset falseDone "
      "missedUndo residual foreignTrials foreignPresses").split()
CANCEL="n fired lateIgnored retired clearSent clearSeen stores undo wrong residual taps".split()
SINGLE="n correct wrong rejected".split()
POS=["base","shift","small","large"]
NEW=["super","rotate","blur","occlude"]


def source_files():
    root=Path("/usr/share/fonts/truetype")
    return [root/"noto/NotoSansMath-Regular.ttf",root/"dejavu/DejaVuMathTeXGyre.ttf",
            fonts.bundled("matplotlib","mpl-data/fonts/ttf/STIXGeneralBol.ttf"),
            fonts.bundled("matplotlib","mpl-data/fonts/ttf/STIXGeneralItalic.ttf")]


def fresh():
    for path in source_files():
        path=path.resolve(strict=True)
        assert str(path).startswith(("/usr/","/opt/"))
        yield path.name,path.read_bytes()


def digest(x):
    return hashlib.sha256(x).hexdigest()


def hashes():
    assert old.hashes()==json.loads((TR/"FROZEN.json").read_bytes())
    return {"files":{p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in FILES},
            "additional":{name:digest(data) for name,data in fresh()}}


def new_glyph(font,character,p):
    if character==" ":
        return bytes(1600)
    img=Image.new("L",(240,240))
    ImageDraw.Draw(img).text((50,40),character,font=font,fill=255)
    if not img.getbbox():
        raise ValueError("Missing glyph")
    ink=img.crop(img.getbbox())
    plane=Image.new("L",(160,160))
    plane.paste(ink,((160-ink.width)//2,(160-ink.height)//2))
    if p==1:
        plane=plane.rotate(13,resample=Image.Resampling.BICUBIC)
    plane=plane.resize((40,40),Image.Resampling.LANCZOS)
    if p==2:
        plane=plane.filter(ImageFilter.GaussianBlur(1.5))
    if p==3:
        ImageDraw.Draw(plane).rectangle((0,18,39,21),fill=0)
    target=Image.new("L",(40,40))
    target.paste(plane.crop((1,1,39,39)),(1,1))
    return target.tobytes()


def packet():
    assert len(CHARACTERS)==35 and CHARACTERS[22]=="O" and CHARACTERS[20]=="I"
    assert CHARACTERS[:20]==old.CHARS[:20]
    prev=json.loads((TR/"RESULTS.json").read_bytes())
    keep=json.loads((TR/"DISJOINT.json").read_bytes())["retained"]
    data,names=old.packet()
    assert digest(data)==prev["packet_sha256"] and len(keep)==7
    body=bytearray(b"REJECT01")
    recorded=[]
    selected=[]
    for f,(name,raw) in enumerate(fonts.read()):
        if f not in keep:
            continue
        selected.append(name)
        font=ImageFont.truetype(BytesIO(raw),27,layout_engine=ImageFont.Layout.BASIC)
        for p,(_,s,x,y) in enumerate(old.POSES):
            for i,c in enumerate(CHARACTERS):
                part=old.render(font,c,s,x,y)
                if i<20 or i==34:
                    offset=8+((4*f+p)*21+(i if i<20 else 20))*1600
                    assert part==data[offset:offset+1600]
                if i<10:
                    recorded.append(part)
                body.extend(part)
    test=[]
    for name,raw in fresh():
        selected.append(name)
        font=ImageFont.truetype(BytesIO(raw),108,layout_engine=ImageFont.Layout.BASIC)
        for p in range(4):
            for i,c in enumerate(CHARACTERS):
                part=new_glyph(font,c,p)
                if i<10:
                    test.append(part)
                body.extend(part)
    assert len(body)==8+11*4*35*1600
    overlap={"new_digit_total":len(test),"new_distinct":len(set(test)),
             "any_old_match":sum(img in set(recorded) for img in test),
             "new_clean_matches":sum(test[i] in set(recorded) for i in range(len(test)) if i%40<10)}
    return bytes(body),selected,overlap


def build(work):
    text=(ORIGINAL/"Desktop.java").read_text()
    for src,dst in [
        ("    private Desktop() {","    static Desktop fontCanvas() {return new Desktop();}\n"
                                   "    private Desktop() {"),
        ("display(g,lab.glyph(cell+5),0,0)","Reject.display(g,lab.glyph(cell+5),0,0,true)"),
        ("display(g,lab.glyph(1+k),40*k,40)","Reject.display(g,lab.glyph(1+k),40*k,40,false)")
    ]:
        assert text.count(src)==1
        text=text.replace(src,dst)
    (work/"Desktop.java").write_text(text)
    base=(ORIGINAL/"Lab.java").read_text()
    anchor="    static int[] trial("
    assert base.count(anchor)==1
    hooks="""    void auditHit(Surface surface,int cell) {
        need(cell>=0 && cell<12);
        outstanding=cell;
        int before=taps;
        surface.press(40*(cell%4)+20,40*(cell/4)+100);
        need(outstanding==-1 && taps==before+1);
    }
    int[] auditTruth(String goal) {
        boolean wrong=stores>0 && (!goal.equals(firstSaved) || stores>1);
        return new int[]{stores,undo,wrong?1:0,(shown.isEmpty() && saved==null)?0:1};
    }
"""
    (work/"Lab.java").write_text(base.replace(anchor,hooks+anchor))
    files=[*FILES[:2],work/"Desktop.java",work/"Lab.java",*FILES[4:7],HERE/"Reject.java"]
    subprocess.run(old.JAVA+["-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none",
                             "-source","8","-target","8","-Xlint:all,-options,-serial",
                             "-classpath",str(work),"-d",str(work),*map(str,files)],
                   cwd=work,check=True)


def accept(passes,a):
    return ((a in ("PEN","FORCE")) or (a=="GATE" and (passes&1)) or
            (a=="NEG" and (passes&2)) or (a=="GEO" and (passes&4)) or
            (a=="DUAL" and passes&6==6) or (a in ("STRICT","SAFE_FORCE") and passes==7))


def parse(text):
    grouped=lambda:defaultdict(lambda:defaultdict(dict))
    totals=grouped()
    joint=grouped()
    errors=grouped()
    tasks=grouped()
    cancels=grouped()
    samples={}
    unique=set()
    traces=0
    interruptions=0
    for line in text.splitlines():
        row=line.split("\t")
        tag=row[0]
        if tag=="N":
            bank=dict(n=int(row[1]),skipped=int(row[2]),weights_sha256=row[3])
            continue
        f=int(row[1])
        group="seen" if f<7 else "new"
        if tag=="K":
            _,_,case,i,arm,sequence,v=row
            key=(tag,f,case,i,arm)
            counts=json.loads(v)
            assert counts[-1]==len(sequence) and len(counts)==len(CANCEL)
            old.bump(cancels[group][case],arm,counts)
            interruptions+=1
        else:
            pose=int(row[2])
            view=(POS if f<7 else NEW)[pose]
            if tag=="C":
                i,y,neg,passes,reasons=map(int,row[3:8])
                key=(tag,f,pose,i)
                category="digit" if i<10 else "familiar" if i<20 else "novel" if i<34 else "blank"
                values=[y,neg,passes,reasons,*(round(float(x),6) for x in row[8:11])]
                samples.setdefault(f"{f}_{view}",[]).append(values)
                mark="invalid" if y<0 else str(passes)
                for cat in (category,category+"_"+view):
                    old.bump(joint[group][cat],mark,[1,int(y==i),int(y>=0 and y!=i)])
                    for arm in ARMS:
                        label=y if accept(passes,arm) else -1
                        old.bump(totals[group][cat],arm,
                                 [1,int(label==i),int(label>=0 and label!=i),int(label<0)])
                if i>=10 and i<34:
                    for arm in ARMS:
                        label=y if accept(passes,arm) else -1
                        if label>=0:
                            k=CHARACTERS[i]+"->"+str(label)
                            errors[group][arm][k]=errors[group][arm].get(k,0)+1
            else:
                assert tag=="T"
                _,_,_,case,role,i,arm,sequence,v,n=row
                key=(tag,f,pose,case,role,i,arm)
                v=json.loads(v)
                assert len(sequence)==v[3] and v[10]==1
                values=[1,*v[:11],v[9]-v[0],int(v[2]>v[5]),1-v[8],int(n)>0,int(n)]
                assert len(values)==len(TASK)
                if case=="normal":
                    name=old.ROLES[int(role)-1]
                    old.bump(tasks[group][name+"_"+view],arm,values)
                else:
                    name=case
                old.bump(tasks[group][name],arm,values)
                traces+=1
        assert key not in unique
        unique.add(key)
    assert traces==13376 and interruptions==4224 and len(unique)==traces+interruptions+1540
    assert len(samples)==44 and all(len(v)==35 for v in samples.values())
    prior=json.loads((TR/"DISJOINT.json").read_bytes())
    old_comparison={}
    for a,b in (("PEN","PEN"),("GATE","GATE"),("FORCE","ASSIGN")):
        old_comparison[a]={name:tasks["seen"][name][a]==prior["tasks"][name][b]
                           for name in ("keys","echo","both","X0","slash1","blank0","swap")}
    return dict(schema=TASK,single_schema=SINGLE,cancel_schema=CANCEL,old_comparison=old_comparison,
                joint_schema=["n","pen_correct","pen_wrong"],chars=CHARACTERS,
                sample_schema=["positive","negative","passes","geometry","top","gap","negative_score"],
                bank=bank,trials=traces,cancel_trials=interruptions,trace_sha256=digest(text.encode()),
                single=totals,joint=joint,confusion=errors,tasks=tasks,cancel=cancels,samples=samples)


def main():
    lock=(HERE/"FROZEN.json").read_bytes()
    assert hashes()==json.loads(lock)
    data,names,overlap=packet()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        root=Path(tmp)
        build(root)
        text=subprocess.check_output(old.JAVA+["-cp",str(root),"lab.hepta.eye.Reject"],cwd=root,
                                     input=data).decode("ascii")
    report=parse(text)
    report.update(lock_sha256=digest(lock),fonts=names,overlap=overlap,packet_sha256=digest(data))
    assert hashes()==json.loads(lock)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
