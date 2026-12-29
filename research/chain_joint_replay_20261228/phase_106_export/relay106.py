"""Test harness glue. No command line, process launch, socket or production client."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import stat
import time

_D13_CLIENT = "fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9"
_D13_MANIFEST = "27e8ba3ab2127eb9f930dcb853a63daa407033842a51d686b6f64abd3770eb5a"
_D13_CONFIG = "dbd443386fbca14b87fdc6408f26292b653ea4d38f8b256d7e2cef75c87afbed"
_D13_PACKET = "971ac11074a13fd95476adec932807a7eebf488071775b6c1e479dacccdfb993"
_D13_REF = "1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f"
_D13_BLOCK = "40ad963127e512303afb7dcbdf2b1f33cf4fa20ad86c3d25e54d3029c187c767"
_D13_STATUS = "fe69ea751f3c68b37bcadf5ac893facac0386967d767eca0a456a6b4e590f6c8"
_D13_EXPECT = (
    (1663,"bc014b83e21284bf3175e0d19855494be17dd70eaa5a5ceffee2b9527e798634"),
    (1719,"13187e4e27d68bdb3b683dd85a5d0825fa48328cf1f2d80f44bdd9c83ae6d661"),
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
    """Use a fresh owner-private TMPDIR and the pinned 878b8f9b public inputs."""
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

