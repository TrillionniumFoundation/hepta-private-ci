"""Only the dedicated calculator and X.Org text editor on a private X server."""
from live import *
from reader import LCD,pointer_over
import subprocess
REPORT=Path("report.txt")
EDIT="/usr/bin/xedit"


@contextmanager
def editor():
    private()
    check(not REPORT.exists() and "xedit" not in tree().lower(),"empty workspace")
    with REPORT.open("xb"):
        pass
    e=subprocess.Popen([EDIT,"-geometry","550x480+350+60","-xrm","*enableBackups: False",REPORT.name],
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            check(e.poll() is None,"editor stopped")
            if "xedit" in tree().lower():
                break
            time.sleep(.025)
        time.sleep(.15)
        yield e
    finally:
        if e.poll() is None:
            e.terminate()
        try:
            e.wait(timeout=3)
        except subprocess.TimeoutExpired:
            e.kill()
            e.wait(timeout=2)



class Surface:
    def __init__(self,p,e):
        self.p=p
        self.e=e
        self.actions=[]
        lines=tree().splitlines()
        check(sum('("xedit" "Xedit")' in l for l in lines)==1,"single xedit")
        def locate(desc):
            ids=[int(l.split()[0],16) for l in lines if l.endswith(desc)]
            check(len(ids)==1,"known layout")
            return ids[0]
        self.root=locate('"Xedit")  550x480+350+60  +350+60')
        self.text=locate("550x372+0+19  +351+169")
        self.save=locate("36x18+37+0  +388+61")
        self.focus=sig(ct.CDLL("libX11.so.6"),"XSetInputFocus",I,V,W,I,W)
        self.get_focus=sig(ct.CDLL("libX11.so.6"),"XGetInputFocus",I,V,V,V)
        self.click("focus")
        self.focus(self.p.d,self.root,1,0)
        p.sync(p.d,0)

    def bound(self,x,y,leaf):
        private()
        p=self.p
        check(self.e.poll() is None and p.proc.poll() is None,"both running")
        check(351<=x<901 and 61<=y<541 and leaf in (self.text,self.save),"editor subtree")
        current=p.root
        for depth in range(10):
            a,b=I(),I()
            child=W()
            check(p.where(p.d,p.root,current,x,y,ct.byref(a),ct.byref(b),ct.byref(child)),"translation")
            if depth==0:
                check(child.value==self.root,"editor identity")
            if not child.value:
                check(current==leaf,"widget identity")
                return
            current=child.value
        raise ValueError("unexpected layout")

    def click(self,role):
        x,y,btn,leaf={"focus":(405,195,1,self.text),"paste":(405,195,2,self.text),
                      "save":(406,70,1,self.save)}[role]
        self.bound(x,y,leaf)
        p=self.p
        check(p.motion(p.d,0,x,y,0),"pointer")
        check(p.button(p.d,btn,1,0) and p.button(p.d,btn,0,0),"press and release")
        p.sync(p.d,0)
        self.actions.append(role)
        time.sleep(.08)

    def undo(self):
        self.bound(405,195,self.text)
        target=W()
        revert=I()
        check(self.get_focus(self.p.d,ct.byref(target),ct.byref(revert)) and target.value==self.root,"editor focus")
        quiet(["/usr/bin/xdotool","key","ctrl+x","u"])
        self.actions.append("undo")
        time.sleep(.085)


def read_disk():
    private()
    check(REPORT.is_file() and not REPORT.is_symlink() and REPORT.stat().st_size<=64,"report file")
    return REPORT.read_text("ascii")


def smoke(p,lcd,e):
    board=Surface(p,e)
    values=[]
    for k in ["AC","2","+","3","="]:
        p.press(k)
        check(pointer_over(p,p.keys[k]),"key")
        values.append(lcd.read(p))
    board.click("paste")
    states=[read_disk()]
    board.click("save")
    states.append(read_disk())
    board.undo()
    board.click("save")
    states.append(read_disk())
    p.press("AC")
    values.append(lcd.read(p))
    return dict(xcalc=values,actions=board.actions,disk=states)




def owner_selection(p):
    owner=sig(ct.CDLL("libX11.so.6"),"XGetSelectionOwner",W,V,W)(p.d,1)
    s=quiet(["/usr/bin/xclip","-selection","primary","-out"],2).decode("ascii").strip()
    check(re.fullmatch(r"-?[0-9]+",s),"decimal primary")
    return s,owner==p.lcd[1],owner==p.window[1]


def proof_of_disk():
    private()
    out=quiet(["/usr/bin/python3","-I","-B",str(HERE/"check_file.py")]).strip()
    return "" if out==b"empty" else bytes.fromhex(out.decode("ascii")).decode("ascii")


def experiment(p,lcd,e,q,arm,fault,guard):
    from controller import Cell
    board=Surface(p,e)
    cell=Cell(arm)
    start=p.presses
    trace=[]
    def key(k):
        p.press(k)
        check(pointer_over(p,p.keys[k]),"physical key")
        n=lcd.read(p)
        trace.append([k,n])
        return n
    def verify(a,op,b,value):
        if op=="/":
            return b>0 and (value*b if arm=="direct" else cell.mul(value,b))==a
        return cell.signature(a,b)["+-*".index(op)]==value
    # No user or task string is typed into the editor.
    seq,branches=cell.parser.parse(q)
    parts=re.fullmatch(r"([0-9]{1,2})([+*/-])([0-9]{1,2})=",seq)
    check(parts is not None,"small operands")
    left,op,right=parts.groups()
    check(key("AC")==0,"initial clear")
    seen=[]
    for k in seq:
        seen.append(key("-" if k=="+" and fault=="wrong_op" else k))
    value=seen[-1]
    semantic=verify(int(left),op,int(right),value)
    path=None
    if branches:
        cut,t,f=branches
        chosen=cell.parser.condition(value,cut)
        s=t if chosen else f
        path=[value,chosen]
        subtotal=value
        for k in s+"=":
            value=key(k)
        semantic=semantic and verify(subtotal,s[0],int(s[1:]),value)
    if fault=="changed_before":
        key("AC")
    selected,child,window=owner_selection(p)
    selection_ok=(selected==str(value) and (child or window))
    allow=not guard or (selection_ok and semantic)
    before=proof_of_disk()
    check(before=="","fresh file")
    if allow:
        if fault=="changed_after":
            key("AC")
        if fault!="no_paste":
            board.click("paste")
        if fault=="duplicate":
            board.click("paste")
        staged=proof_of_disk()
        if fault!="no_save":
            board.click("save")
        written=proof_of_disk()
        # Return the saved value only when the file agrees exactly with the live observation.
        confirmed=(written==str(value))
        if fault!="no_undo":
            board.undo()
        board.click("save")
        restored=proof_of_disk()
        extra=[]
        if restored:
            board.undo()
            board.click("save")
            extra.append(proof_of_disk())
    else:
        staged=written=restored=proof_of_disk()
        confirmed=False
        extra=[]
    check(key("AC")==0,"final clear")
    return dict(arm=arm,fault=fault,guard=guard,trace=trace,branch=path,value=value,semantic=semantic,
                selected=selected,selection_ok=selection_ok,calculator_owns=(child or window),
                attempted=allow,before=before,staged=staged,written=written,confirmed=confirmed,
                restored=restored,extra=extra,events=board.actions,source_clicks=p.presses-start,
                calls=cell.parser.calls+cell.calls)


def study(p,lcd):
    from goals_relay import prompts
    goals=prompts()
    plan=[(i,a,"clean",True) for i in range(len(goals)) for a in (("direct","hia") if i%2==0 else ("hia","direct"))]
    plan.extend((0,"hia",fault,guard) for fault,guard in (
        ("wrong_op",False),("wrong_op",True),("changed_before",False),("changed_before",True),
        ("changed_after",True),("no_paste",True),("duplicate",True),("no_save",True),("no_undo",True)))
    runs=[]
    for j,(i,arm,fault,guard) in enumerate(plan):
        with editor() as e:
            run=experiment(p,lcd,e,goals[i],arm,fault,guard)
        run["disk_after_close"]=proof_of_disk()
        run["item"]=i
        runs.append(run)
        # Preserve the closed artifact within the short-lived experiment workspace.
        REPORT.rename(f"closed-{j:02d}.txt")
    return dict(code=lcd.fingerprint,source_clicks=p.presses,reads=lcd.n,runs=runs)


def main(mode):
    with session() as p:
        lcd=LCD(p)
        if mode=="study":
            return study(p,lcd)
        with editor() as e:
            if mode=="layout":
                return {"windows":tree()}
            return smoke(p,lcd,e)
