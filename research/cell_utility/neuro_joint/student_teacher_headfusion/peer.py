"""Only the authorized local transcript for one sender is loaded by this process."""
from pathlib import Path
import json
from socket import socket
import sys
from time import process_time_ns

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"student_teacher_treecert"))
import wire as w


def reply(index,channel,source,fixture):
    unit=(w.N*4,w.GRAM.size)[source]
    w.check(fixture and len(fixture)%unit==0)
    up=w.Link(channel,False)
    channel.sendall(b"R")
    offset=last=0
    cpu=process_time_ns()
    while True:
        command,body,mask=up.receive()
        w.check(not body and mask==0)
        if command==w.STOP:
            w.check(offset==len(fixture))
            break
        op,version,kind,slot,donor,who,fault=command
        w.check(op==w.CACHED and version>last and kind==source and who==index and not fault)
        w.check(slot==(0 if last else w.VOID) and donor==0 and offset+unit<=len(fixture))
        up.send(command,fixture[offset:offset+unit],w.bit(index))
        offset+=unit
        last=version
    return dict(input=offset,bills=up.totals,send=process_time_ns()-cpu)


if __name__=="__main__":
    i,fd,method=map(int,sys.argv[1:])
    with socket(fileno=fd) as channel:
        channel.settimeout(90)
        print(json.dumps(reply(i,channel,method,sys.stdin.buffer.read()),sort_keys=True))
