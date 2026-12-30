"""Read the visible editor selection rather than trusting a paste request."""
from bridge import *


def current(p):
    private()
    return sig(ct.CDLL("libX11.so.6"),"XGetSelectionOwner",W,V,W)(p.d,1)


def selected(board):
    p=board.p
    time.sleep(.5)
    # Select the single, bounded line in the editor with a real left drag.
    for x in (366,860):
        board.bound(x,176,board.text)
    check(p.motion(p.d,0,366,176,0),"drag start")
    check(p.button(p.d,1,1,0),"left down")
    try:
        for x in (388,450,630,860):
            board.bound(x,176,board.text)
            check(p.motion(p.d,0,x,176,0),"drag")
    finally:
        check(p.button(p.d,1,0,0),"left up")
        p.sync(p.d,0)
    board.actions.append("inspect")
    time.sleep(.075)
    owner=current(p)
    if not owner:
        return None,False,False
    text=quiet(["/usr/bin/xclip","-selection","primary","-out"],2)
    check(len(text)<=64,"bounded editor selection")
    return text.decode("ascii"),owner==board.text,owner==board.root


def probe(p,lcd):
    out=[]
    for j,sequence in enumerate(("71+96=","71-96=","2+3=","")):
        with editor() as e:
            board=Surface(p,e)
            for k in ["AC",*sequence]:
                p.press(k)
                lcd.read(p)
            if sequence:
                board.click("paste")
            seen=selected(board)
            board.click("save")
            disk=proof_of_disk()
            board.click("focus")
            p.press("AC")
            lcd.read(p)
            board.click("paste")
            board.click("save")
            changed=proof_of_disk()
            board.undo()
            board.click("save")
            recovered=proof_of_disk()
            out.append([seen,disk,changed,recovered])
        REPORT.rename(f"probe-{j}.txt")
    return out



def experiment(p,lcd,e,q,arm,fault,prior):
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
    from publication import SINK,prepare,publish,read_current,retract,identity
    origin,child,window=owner_selection(p)
    source_ok=semantic and origin==str(value) and (child or window)
    check(proof_of_disk()=="" and read_current() is None,"fresh stage and empty slot")
    attempts=0
    def append_zero():
        board.click("focus")
        key("AC")
        board.click("paste")
        board.click("save")
    buffer=None
    editor_owned=False
    allowed=False
    written=""
    published=None
    reason="source"
    first=None
    later=None
    stage_now=None
    token=None
    competitor=None
    if source_ok:
        if fault=="changed_after":
            key("AC")
        if fault!="no_paste":
            board.click("paste")
            attempts+=1
        if fault=="duplicate":
            board.click("paste")
            attempts+=1
        buffer,owned_by_text,owned_by_root=selected(board)
        editor_owned=owned_by_text and not owned_by_root
        allowed=editor_owned and buffer==origin
        check(proof_of_disk()=="","buffer must not imply commit")
        reason="buffer"
        if allowed:
            if fault=="after_buffer":
                append_zero()
                attempts+=1
            elif fault!="no_save":
                board.click("save")
            written=proof_of_disk()
            reason="stage"
            if written==buffer:
                # Copy ONLY the independently reopened bytes, before any late mutation.
                if fault=="path_only":
                    candidate=(REPORT,identity(REPORT.lstat()))
                else:
                    candidate=prepare(written)
                if fault in ("after_stage","path_only"):
                    append_zero()
                    attempts+=1
                stage_now=proof_of_disk()
                if fault=="occupied":
                    check(prior is not None and prior!=written,"earlier app artifact")
                    competitor=publish(prepare(prior,prior=True))
                token=publish(candidate)
                first=read_current()
                if token is None:
                    reason="occupied"
                    check(competitor and first==prior,"preserve earlier file")
                else:
                    reason="delivered" if first==written else "delivery mismatch"
                    published=first
                    if fault=="after_link":
                        append_zero()
                        attempts+=1
                        stage_now=proof_of_disk()
                later=read_current()
    # Withdraw only our own new object. Existing-slot cleanup is a separate test teardown.
    if token is not None:
        retract(token)
    if competitor is not None:
        check(later==prior,"no overwrite")
        retract(competitor)
    check(read_current() is None,"empty slot at teardown")
    undo=[]
    if attempts:
        for _ in range(min(2,attempts)):
            board.undo()
            board.click("save")
            undo.append(proof_of_disk())
            if not undo[-1]:
                break
    clear=proof_of_disk()
    check(key("AC")==0,"calculator reset")
    return dict(arm=arm,fault=fault,trace=trace,value=value,branch=path,semantic=semantic,source_ok=source_ok,
                origin=origin,buffer=buffer,editor_owned=editor_owned,allowed=allowed,
                written=written,stage_now=stage_now,first=first,later=later,published=published,
                reason=reason,undo=undo,cleared=clear,events=board.actions,source_clicks=p.presses-start,
                calls=cell.parser.calls+cell.calls)


def study(p,lcd):
    from goals_relay import prompts
    from publication import SINK
    goals=prompts()
    plan=[(i,a,"clean") for i in range(6) for a in (("direct","hia") if i%2==0 else ("hia","direct"))]
    plan.extend((0,"hia",f) for f in ("wrong_op","changed_before","changed_after","no_paste","duplicate",
                              "after_buffer","no_save","after_stage","after_link","occupied","path_only"))
    runs=[]
    prior=None
    for j,(i,arm,fault) in enumerate(plan):
        SINK.mkdir(mode=0o700)
        with editor() as e:
            run=experiment(p,lcd,e,goals[i],arm,fault,prior)
        if i==1 and arm=="hia" and run["reason"]=="delivered":
            prior=run["published"]
        run["closed"]=proof_of_disk()
        run["item"]=i
        runs.append(run)
        SINK.rmdir()
        REPORT.rename(f"closed-{j:02d}.txt")
    return dict(code=lcd.fingerprint,source_clicks=p.presses,reads=lcd.n,runs=runs)


def main(mode):
    with session() as p:
        lcd=LCD(p)
        if mode=="probe":
            return probe(p,lcd)
        check(mode=="study","study")
        return study(p,lcd)
