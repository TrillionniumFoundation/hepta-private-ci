"""Observer-side peer. Issue identities, then settle each realized action separately."""
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryFile

from cache_owner import WORD
from cache_tasks import ARCHIVE,PRICE,encoded,ref,require,sample,tasks
from quarter_bare import mapped
from sensor_routes import LOCK,MODES,split,thresholds


def assign(path,native,mode):
    require(mode in MODES,"unknown partition")
    a,b,c = [tasks(path,k)[0] for k in "ABC"]
    cuts = thresholds(mode,[(i,t.x) for i,group in enumerate(a) for t in group])
    fds = []
    try:
        bit = mapped(native,LOCK,"sensor",fds)["sensor_bit"]
        groups = [split(mode,cuts,rows,bit) for rows in (a,b,c)]
    finally:
        while fds:
            os.close(fds.pop())
    return [sample(x,3)+sample(y,5)+z[:1] for x,y,z in zip(*groups,strict=True)]


def serve(socket_name,panels):
    keys = [[ref(t) for t in rows] for rows in panels]
    require(len({h for row in keys for h in row})==72,"unique tasks")
    transcript = sha256()
    summaries = []
    hits,losses,reads = [0]*3,[0]*3,[0]*3
    counts = [0]*3
    roles = [["train","train"]]*3+[["candidate","parent"]]*5+[["use"]]
    with TemporaryFile() as paid, socket.socket(socket.AF_UNIX) as server:
        for rows in panels:
            for t in rows:
                paid.write(WORD.pack(t.y))
        paid.flush()
        server.settimeout(450)
        server.bind(socket_name)
        try:
            server.listen(1)
            print("ready",file=sys.stderr,flush=True)
            for slot,rows in enumerate(panels):
                conn,_ = server.accept()
                with conn,conn.makefile("rwb") as stream:
                    conn.settimeout(90)
                    def receive():
                        data = stream.readline(256)
                        require(data.endswith(b"\n") and len(data)<256,"line")
                        transcript.update(data)
                        return data[:-1].decode("ascii")
                    def send(payload):
                        data = encoded(payload)
                        transcript.update(data)
                        stream.write(data)
                        stream.flush()
                    require(receive()==f"I {slot}","assignment")
                    send(keys[slot])
                    report = []
                    for j,(task,part) in enumerate(zip(rows,roles,strict=True)):
                        stage = int(j>=3)+int(j==8)
                        for side in part:
                            line = receive()
                            word = line.rsplit(" ",1)[-1]
                            require(word in ("read","abstain") and
                                    line==f"S {slot} {j} {keys[slot][j]} {side} {word}","action identity")
                            flag = int(word=="read")
                            if flag:
                                value = WORD.unpack(os.pread(paid.fileno(),4,4*(slot*9+j)))[0]
                                require(value==task.y,"paid response")
                                reads[stage] += 1
                            error = abs(task.y-task.x)
                            correct = int(flag==(error>PRICE))
                            counts[stage] += 1
                            hits[stage] += correct
                            losses[stage] += PRICE if flag else error
                            report.append([flag,correct])
                            send([line,str(correct)])
                    # Only acknowledge what actually ran. Never send the expected action.
                    footer = receive()
                    parts = footer.split(" ")
                    require(len(parts)==6 and parts[3] in ("6","7"),"receipt count")
                    require(footer==f"R {slot} {word} {parts[3]} 34 {correct}","cold observation")
                    send(["recorded"])
                    require(stream.read(1)==b"","unexpected score request")
                    summaries.append(dict(slot=slot,events=report,receipts=int(parts[3])))
        finally:
            os.unlink(socket_name)
    return dict(assignment=sha256(encoded(keys)).hexdigest(),calls=counts,hits=hits,
                loss=losses,reads=reads,bytes=4*sum(reads),transcript=transcript.hexdigest(),
                slots=summaries)


if __name__=="__main__":
    os.umask(0o077)
    src,address,kernel,mode = sys.argv[1:]
    result = serve(address,assign(Path(src),Path(kernel),mode))
    print(json.dumps(dict(archive=ARCHIVE,mode=mode,**result),sort_keys=True,separators=(",",":")))
