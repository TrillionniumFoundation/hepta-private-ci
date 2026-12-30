"""Two local processes for a deliberately limited offscreen action protocol.

Role sender owns the outbox. Role consume owns the Qt panel, authority check
and commit. Role observe reopens the panel read-only. All fault injection is
test-only, never part of the model-generated action.
"""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time


def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def db(root, name, ro=False):
    path = root/(name+".sqlite")
    uri = path.resolve().as_uri()+("?mode=ro" if ro else "?mode=rw")
    c = sqlite3.connect(uri,uri=True,timeout=15,isolation_level=None)
    c.execute("PRAGMA query_only=ON" if ro else "PRAGMA synchronous=FULL")
    return c


def emit(msg):
    print(canonical(msg),flush=True)


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def barrier(root, tag):
    if tag:
        check(tag in ("revoke","expire","race_a","race_b"),"unexpected test barrier")
        (root/(tag+".ready")).touch(exist_ok=False)
        deadline = time.monotonic()+15
        while not (root/(tag+".go")).exists():
            check(time.monotonic()<deadline,"test barrier timeout")
            time.sleep(.01)


def send(root, req):
    c = db(root,"outbox")
    fault = req.get("fault","")
    c.execute("BEGIN IMMEDIATE")
    key = req["key"]
    cached = c.execute("SELECT packet,state,receipt FROM outbox WHERE k=?",(key,)).fetchone()
    if "packet" in req:
        packet = req["packet"]
        check(packet["key"]==key,"outbox key")
        raw = canonical(packet)
        if cached and cached[0]!=raw:
            c.rollback()
            return dict(status="outbox_conflict")
        if not cached:
            c.execute("INSERT INTO outbox VALUES (?,?,'pending',NULL)",(key,raw))
    else:
        check(cached,"missing outbox item")
        packet = json.loads(cached[0])
    if fault=="sender_before_prepare_commit":
        os._exit(61)
    c.commit()
    if fault=="sender_after_prepare_commit":
        os._exit(62)
    if cached and cached[1] in ("done","uncertain","refused") and not req.get("repeat"):
        return dict(status="cached_"+cached[1],receipt=json.loads(cached[2]))
    # Only the digit/undo packet crosses the action interface. Test scheduling
    # and process-death switches are a separate harness channel.
    payload = dict(packet=packet,fault=fault,barrier=req.get("barrier",""))
    p = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"consume",str(root)],
                       input=canonical(payload),capture_output=True,text=True,timeout=25)
    if p.returncode in (71,72,80,81):
        return dict(status="lost_ack",consumer_exit=p.returncode)
    check(p.returncode==0,"consumer failed "+p.stderr[-800:])
    response = json.loads(p.stdout)
    check(response["pid"]!=os.getpid(),"independent process required")
    if fault=="sender_before_ack_commit":
        os._exit(63)
    status = response["status"]
    state = {"committed":"done","replayed":"done","uncertain":"uncertain",
             "deferred":"pending"}.get(status,"refused")
    receipt = response.get("receipt",dict(reason=status))
    if state=="done":
        check(receipt["request"]==digest(packet) and receipt["key"]==key,"receipt identity")
    c.execute("BEGIN IMMEDIATE")
    previous = c.execute("SELECT state,receipt FROM outbox WHERE k=?",(key,)).fetchone()
    if previous[0]=="done":
        check(state=="done" and previous[1]==canonical(receipt),"divergent duplicated response")
    else:
        c.execute("UPDATE outbox SET state=?,receipt=? WHERE k=?",(state,canonical(receipt),key))
    c.commit()
    if fault=="sender_after_ack_commit":
        os._exit(64)
    return dict(status=status,receipt=receipt,qt_clicks=response["clicks"],
                separate_process=True,transport="local pipe")


class Panel:
    def __init__(self, root, value, row_index, touch):
        check(os.environ.get("QT_QPA_PLATFORM")=="offscreen","offscreen only")
        import qt_panel as qt
        self.qt = qt
        self.touch = touch
        self.pane = qt.W.QWidget()
        layout = qt.W.QGridLayout(self.pane)
        picture,prompt,self.seen,self.output = [qt.W.QLabel() for _ in range(4)]
        for i,w in enumerate((prompt,picture,self.seen,self.output)):
            layout.addWidget(w,i,0,1,5)
        self.output.setText(value)
        self.buttons = []
        self.clicks = 0
        fixture = json.loads((root/"fixtures.json").read_text())[row_index]
        for i,digit in enumerate(fixture["order"]):
            button = qt.W.QPushButton(str(digit))
            layout.addWidget(button,4+i//5,i%5)
            button.clicked.connect(lambda _,b=button:self.choose(b.text()))
            self.buttons.append(button)
        self.apply = qt.W.QPushButton("Apply")
        self.undo = qt.W.QPushButton("Undo")
        layout.addWidget(self.apply,6,0,1,3)
        layout.addWidget(self.undo,6,3,1,2)
        self.apply.clicked.connect(lambda:self.set_output(self.seen.text()))
        self.undo.clicked.connect(lambda:self.set_output(self.prior))
        prompt.setText(fixture["word"])
        buf = bytes(fixture["image"])
        img = qt.QtGui.QImage(buf,8,8,8,qt.QtGui.QImage.Format_Grayscale8).copy()
        picture.setPixmap(qt.QtGui.QPixmap.fromImage(img))
        picture.setProperty("sound",fixture["sound"])
        self.pane.resize(460 if touch else 930,430)
        self.pane.show()
        qt.app.processEvents()
        v = picture.pixmap().toImage()
        self.obs = dict(image=[v.pixelColor(i%8,i//8).red() for i in range(64)],
                        word=prompt.text(),sound=picture.property("sound"),
                        order=[int(b.text()) for b in self.buttons])

    def choose(self, text):
        self.clicks += 1
        self.seen.setText(text)

    def set_output(self, text):
        self.clicks += 1
        self.output.setText(text)

    def apply_request(self, p, prior):
        if p["op"]=="undo":
            self.prior = prior
            self.qt.act(self.undo,self.touch)
            check(self.clicks==1 and self.output.text()==prior,"Qt undo")
        else:
            matches = [w for w in self.buttons if w.text()==p["digit"]]
            check(len(matches)==1,"nonunique digit")
            self.qt.act(matches[0],self.touch)
            self.qt.act(self.apply,self.touch)
            check(self.clicks==2 and self.output.text()==p["digit"],"Qt apply")
        return self.output.text()


def admissible(p):
    return (type(p) is dict and set(p)=={"key","op","digit","row","obs","touch","version","target"}
            and type(p["key"]) is str and 0<len(p["key"])<=64
            and type(p["version"]) is int and p["version"]>=0
            and type(p["row"]) is int and 0<=p["row"]<4 and type(p["touch"]) is bool
            and type(p["obs"]) is str and len(p["obs"])==64
            and ((p["op"]=="apply" and type(p["digit"]) is str and len(p["digit"])==1
                  and p["digit"] in "0123456789" and p["target"]=="")
                 or (p["op"]=="undo" and p["digit"]=="" and type(p["target"]) is str
                     and bool(p["target"]))))


def grant(c, key, identity):
    row = c.execute("SELECT identity,opens,expires,revoked FROM grants WHERE k=?",(key,)).fetchone()
    at = time.monotonic_ns()
    if row is None or row[0]!=identity:
        return "unauthorized"
    if row[3]:
        return "revoked"
    if at<row[1]:
        return "deferred"
    if at>=row[2]:
        return "expired"
    return None


def receive(root, req):
    p = req["packet"]
    fault = req.get("fault","")
    def reply(status, clicks=0, **fields):
        return dict(status=status,clicks=clicks,pid=os.getpid(),**fields)
    if not admissible(p):
        return reply("invalid")
    key, identity = p["key"],digest(p)
    c = db(root,"panel")
    # The barrier is before the writer lock, so revocation can actually occur
    # in a different process while the request is in flight.
    barrier(root,req.get("barrier",""))
    c.execute("BEGIN IMMEDIATE")
    def reject(status):
        c.rollback()
        return reply(status)
    old = c.execute("SELECT identity,receipt FROM history WHERE k=?",(key,)).fetchone()
    if old is not None:
        c.rollback()
        if old[0]!=identity:
            return reply("key_conflict")
        return reply("replayed",receipt=json.loads(old[1]))
    if c.execute("SELECT count(*) FROM uncertain").fetchone()[0]:
        return reject("uncertain")
    denied = grant(c,key,identity)
    if denied:
        return reject(denied)
    version,value,active = c.execute("SELECT version,value,active FROM panel").fetchone()
    if version!=p["version"]:
        return reject("stale_version")
    prior = ""
    if p["op"]=="undo":
        previous = c.execute("SELECT receipt FROM history WHERE k=?",(p["target"],)).fetchone()
        if p["target"]!=active or not previous:
            return reject("not_current")
        previous = json.loads(previous[0])
        if previous["op"]!="apply" or previous["value"]!=value:
            return reject("not_current")
        prior = previous["before"]
        next_active = previous["before_active"]
    else:
        next_active = key
    panel = Panel(root,value,p["row"],p["touch"])
    if digest(panel.obs)!=p["obs"]:
        return reject("stale_observation")
    denied = grant(c,key,identity)
    if denied:
        return reject(denied)
    if fault in ("blind_before","blind_after"):
        # The recovery protocol cannot query the separate opaque sink.
        # This path only injects a counterexample in an isolated test world.
        c.execute("INSERT INTO uncertain VALUES (?,?)",(key,identity))
        c.commit()
        if fault=="blind_before":
            os._exit(80)
        value2 = panel.apply_request(p,prior)
        sink = db(root,"opaque")
        sink.execute("INSERT INTO delivered VALUES (?)",(value2,))
        os._exit(80)  # same lost acknowledgement in both worlds
    value2 = panel.apply_request(p,prior)
    receipt = dict(key=key,request=identity,version=version+1,before=value,value=value2,
                   op=p["op"],target=p["target"],before_active=active,active=next_active,
                   touch=p["touch"],clicks=panel.clicks)
    c.execute("INSERT INTO history VALUES (?,?,?,?)",(key,identity,version+1,canonical(receipt)))
    c.execute("UPDATE panel SET version=?,value=?,active=?",(version+1,value2,next_active))
    denied = grant(c,key,identity)
    if denied:
        c.rollback()
        return reply(denied,panel.clicks)
    if fault=="consumer_before_commit":
        os._exit(71)
    c.commit()
    if fault=="consumer_after_commit":
        os._exit(72)
    return reply("committed",panel.clicks,receipt=receipt)


def observe(root, request):
    c = db(root,"panel",True)
    ver,value,active = c.execute("SELECT version,value,active FROM panel").fetchone()
    panel = Panel(root,value,request["row"],request["touch"])
    check(panel.output.text()==value and panel.clicks==0,"observer changed panel")
    return dict(version=ver,display=panel.output.text(),active=active,observation=panel.obs,
                qt=panel.qt.QtCore.qVersion(),platform=panel.qt.app.platformName(),clicks=0)


if __name__=="__main__":
    role,folder = sys.argv[1:]
    req = json.load(sys.stdin)
    emit({"sender":send,"consume":receive,"observe":observe}[role](Path(folder),req))
