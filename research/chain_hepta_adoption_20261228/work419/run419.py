"""Controlled local WAL experiment. No forced process termination or external operations."""
from hashlib import sha256
from pathlib import Path
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCES = ("worker419.py","stripe412.py","reader408.py")
INPUT = "1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a"


def check(value, label):
    if not value:
        raise ValueError(label)


def run(root):
    raw = (HERE/"inputs419.json").read_bytes()
    check(sha256(raw).hexdigest() == INPUT, "P414 inputs")
    fixture = json.loads(raw)
    materials = {}
    for f in SOURCES:
        shutil.copyfile(HERE/f, root/f)
        materials[f] = sha256((root/f).read_bytes()).hexdigest()
    db = root/"history.db"
    live, views, events, sizes = {}, {}, [], []

    def spawn(label, mode="read", step=0, filename="history.db"):
        check(label not in live, "child")
        p = subprocess.Popen([sys.executable, "-ISBO", str(root/"worker419.py"), mode, filename, str(step)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=root)
        live[label] = p
        events.append([label,"start",mode,step])
        check(len({child.pid for child in live.values()}) == len(live) <= 3, "distinct processes")

    def close(label, reader=True):
        p = live[label]
        if reader:
            p.stdin.write("stop\n")
        p.stdin.close()
        rc = p.wait()
        check(p.stdout.read() == "" and rc == 0, "normal process exit")
        p.stdout.close()
        del live[label]
        events.append([label,"exit",rc])

    def observe(label, command, event, expected, data=None):
        p = live[label]
        if command:
            p.stdin.write(command+"\n")
            p.stdin.flush()
        elif data:
            p.stdin.write(json.dumps(data)+"\n")
            p.stdin.flush()
        line = p.stdout.readline()
        check(line, "child exited early")
        obj = json.loads(line)
        check(obj.pop("event") == event and set(obj) == set(expected), "step event")
        matched = {}
        for k, value in obj.items():
            seq = value["seq"]
            check(expected[k] == seq and views.setdefault(str(seq),value) == value, "same view")
            matched[k] = seq
        events.append([label,event,matched])

    def read(label, cmd, seq):
        observe(label,cmd,cmd,dict(view=seq))

    def fresh(label, seq):
        spawn(label)
        read(label,"once",seq)
        close(label)

    def record(label):
        values = {}
        for suffix in ["", "-wal", "-shm"]:
            file = root/(db.name+suffix)
            values["db" if not suffix else suffix[1:]] = file.stat().st_size if file.exists() else 0
        sizes.append(dict(when=label,logical_sizes_B=values,active_sessions=sorted(live)))

    try:
        for current in range(1,5):
            old = current-1
            suffix = str(current)
            batch = {"group":fixture["steps"][old]}
            if current == 1:
                batch.update(index=fixture["index"],pins=fixture["pins"])
            for mode, event in [("stage","staged"),("before_pointer","closed_before_pointer"),
                                ("before_commit","closed_before_commit")]:
                writer = mode+suffix
                spawn(writer,mode,current)
                expected = dict(old=old)
                if mode == "stage":
                    expected.update(pending=current)
                observe(writer,None,event,expected,batch if mode=="stage" else None)
                close(writer,False)
                fresh("cold_"+writer,old)
                if current > 1:
                    read("A","repeat",1)
            if current == 1:
                spawn("A")
                read("A","open",0)
            pinned = min(old,1)
            w, b = "publish"+suffix, "B"+suffix
            spawn(w,"publish",current)
            observe(w,None,"history_uncommitted",dict(old=old))
            spawn(b)
            read(b,"once",old)
            read("A","repeat",pinned)
            observe(w,"advance","head_uncommitted",dict(pending=current))
            read(b,"open",old)
            read("A","repeat",pinned)
            observe(w,"commit","published",dict(pending=current))
            close(w,False)
            read("A","repeat",pinned)
            read(b,"repeat",old)
            read(b,"renew",current)
            record("committed"+suffix)
            close(b)
            fresh("cold_publish"+suffix,current)
            read("A","renew" if current==1 else "repeat",1)
        read("A","renew",4)
        close("A")
        record("all_handles_closed")
        fresh("cold_final",4)
        record("after_final_reader")
        check(not live, "no open readers or writer")
        spawn("fold","fold",4)
        observe("fold",None,"folded",dict(view=4))
        close("fold",False)
        record("after_checkpoint")
        check(sizes[-1]["logical_sizes_B"]["wal"] == 0, "completed checkpoint")
        alone = root/"offline"
        alone.mkdir()
        shutil.copyfile(db,alone/db.name)
        check([p.name for p in alone.iterdir()] == [db.name], "only the main file")
        clone = (alone/db.name).read_bytes()
        check(clone == db.read_bytes(), "byte-identical detached database")
        spawn("detached",filename="offline/history.db")
        read("detached","once",4)
        close("detached")
        check((alone/db.name).read_bytes() == clone, "detached main file unchanged")
        check(not live, "all closed")
    finally:
        for p in live.values():
            p.stdin.close()
            p.wait()
            p.stdout.close()
    files = sorted(f.name for f in root.iterdir())
    check(set(files) <= set(SOURCES)|{"offline","history.db","history.db-shm","history.db-wal"}, "isolated directory")
    return dict(python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,input=INPUT,modules=materials,
                events=events,views=views,observed_sizes=sizes,
                detached_before_read=dict(files=1,bytes=len(clone),sha256=sha256(clone).hexdigest()))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        result = run(Path(temp).resolve())
    print(json.dumps(result,sort_keys=True,indent=2))
