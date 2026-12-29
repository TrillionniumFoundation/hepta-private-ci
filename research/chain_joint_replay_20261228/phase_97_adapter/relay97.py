"""Test harness glue. No command line, process launch, socket or production client."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import stat
import time

_D13_CLIENT = "fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9"
_D13_MANIFEST = "5c1cff9c48852a7f42d7e69a7dc7545f3d31579b4486a53d208a7cca184a1308"
_D13_CONFIG = "587164e594fbd9e10024e563671529886934c4c227035c72268cbd852327a002"
_D13_PACKET = "53279b321e4a1db820fec95b59daaadc720f9369a1ef27aee3c6bab34d51ad21"
_D13_REF = "38afba218685f3641feb64c8e50e1819876de1a1971134993514fa2991189422"
_D13_BLOCK = "1db59e0f4ad4cebbbad427ddad9474b840a112b227d0bc2bb13b041c8dddd1ef"
_D13_STATUS = "b2822a442f6eb705c444cd959d939933687f2f6c8e4d237f29a653742ac6f8f6"
_D13_EXPECT = (
    (1663,"a5322b71679bfde94cd6dad0433904db17e2ef832376a4857137a6abcbc11c20"),
    (1719,"803d319037077f9cd420313a592fdaaee4715410441bfaa7ca0390bebdfa05c2"),
    (1904,_D13_STATUS),(1904,_D13_STATUS),(1904,_D13_STATUS),
)


def _d13_check(ok, stage):
    if not ok:
        raise ValueError("B04 controlled local fixture: "+stage)


def _d13_sha(data):
    return sha256(data).hexdigest()


def _d13_note(label, tag, data):
    return _d13_sha(label+b"\0"+tag+data).encode("ascii")


def _d13_dir(path):
    s=path.lstat()
    _d13_check(path.is_absolute() and path.resolve(strict=True)==path and
               stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==0o700,
               "private directory")


def _d13_new(root, name, data):
    _d13_dir(root)
    temporary=root/("."+name+".partial")
    with os.fdopen(os.open(temporary, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600),"wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    os.link(temporary,root/name)
    temporary.unlink()


def _d13_fixed(path,digest,n=None):
    _d13_check(stat.S_ISREG(path.lstat().st_mode),"regular file")
    if n is not None:
        _d13_check(path.stat().st_size==n,"input length")
    _d13_check(_d13_sha(path.read_bytes())==digest,"fixture identity")


def prepare(tmp,fixture,cli):
    """Use a fresh owner-private TMPDIR and the pinned 660e56d public inputs."""
    tmp,fixture,cli=map(Path,(tmp,fixture,cli))
    _d13_dir(tmp)
    _d13_fixed(cli,_D13_CLIENT)
    _d13_fixed(fixture/"manifest.json",_D13_MANIFEST,1507)
    _d13_fixed(fixture/"application.json",_D13_CONFIG)
    _d13_fixed(fixture/"task"/"packet.bin",_D13_PACKET,57412)
    root=tmp/"b04-chain-v1"
    root.mkdir(mode=0o700)
    tag=secrets.token_hex(32).encode("ascii")  # public, per-run correlation only
    _d13_new(root,"opt-in",tag)
    return (root,tag)


def _d13_wait(root,name,alive):
    path=root/name
    while True:
        _d13_check(alive(),"test exited before "+name)
        if path.exists():
            s=path.lstat()
            _d13_check(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and
                       stat.S_IMODE(s.st_mode)==0o600 and s.st_size<=64,"signal file")
            if s.st_size==64:
                return path.read_bytes()
        time.sleep(0.025)


def relay(session,call,alive):
    """call(action) runs the already pinned public task CLI against the fresh local receiver.
    It must require success and return the exact stdout bytes including the final LF.
    alive() must report whether the explicitly selected test process is still running.
    """
    root,tag=session
    _d13_dir(root)
    issued=_d13_wait(root,"request.ready",alive)
    _d13_fixed(root/"reference.json",_D13_REF,474)
    wire=(root/"reference.json").read_bytes()
    ref=json.loads(wire)
    _d13_check(issued==_d13_note(b"B04_REQUEST",tag,wire) and ref["role"]=="task" and
               ref["packet_sha256"]==_D13_PACKET and ref["target_block"]==_D13_BLOCK and
               ref["configuration_sha256"]==_D13_CONFIG and ref["manifest_sha256"]==_D13_MANIFEST,
               "staged task binding")
    _d13_new(root,"claimed",issued)
    receipts=[]
    for i,action in enumerate(("packet-status","submit","packet-status","packet-status","packet-status")):
        if i==4:
            stop=_d13_wait(root,"stop.ready",alive)
            _d13_check(stop==_d13_note(b"B04_STOP",tag,binding),"STOP checkpoint")
        _d13_check(alive(),"test exited before local action")
        out=call(action)
        _d13_check(isinstance(out,bytes) and (len(out),_d13_sha(out))==_D13_EXPECT[i],
                   "exact CLI output "+str(i))
        _d13_new(root,"task-"+str(i)+".json",out)
        receipts.append(dict(index=i,action=action,bytes=len(out),sha256=_d13_sha(out)))
        if i==3:
            binding=_d13_note(b"B04_NEXT",tag,out)
            _d13_new(root,"next.ready",binding)
    _d13_new(root,"stop.done",_d13_note(b"B04_AFTER",tag,out))
    # Two additional observations. Never submit a second packet.
    prior=out
    grant=_d13_wait(root,"renew.ready",alive)
    _d13_check(grant==_d13_note(b"B04_REGRANT",tag,binding+b"3"),"renewal requested")
    for i in (5,6):
        if i==6:
            response=_d13_wait(root,"response.ready",alive)
            _d13_check(response==_d13_note(b"B04_RESPONSE",tag,renewed),"fourth response complete")
        _d13_check(alive(),"test exited before renewed read")
        out=call("packet-status")
        _d13_check(isinstance(out,bytes) and out==prior,"same exact status after renewal")
        _d13_new(root,"task-"+str(i)+".json",out)
        receipts.append(dict(index=i,action="packet-status",bytes=len(out),sha256=_d13_sha(out)))
        if i==5:
            renewed=_d13_note(b"B04_RESUME",tag,binding+b"3"+out)
            _d13_new(root,"renew.done",renewed)
    finish=_d13_note(b"B04_FINISH",tag,renewed+out)
    _d13_new(root,"response.done",finish)
    return dict(session_tag=tag.decode(),next_binding=binding.decode(),reference_sha256=_D13_REF,
                resume_binding=renewed.decode(),response_binding=finish.decode(),
                outputs=receipts,submit_calls=1,production=False)

