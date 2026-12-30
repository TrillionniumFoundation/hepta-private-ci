"""Publication of inspected bytes to a new private name. No outside path is accepted."""
from pathlib import Path
import os,stat,re
from isolate import check,private,HERE,quiet

STAGE=Path("report.txt")
SINK=Path("receipt")
TARGET=SINK/"current.txt"


def identity(st):
    return st.st_dev,st.st_ino


def read_current():
    private()
    out=quiet(["/usr/bin/python3","-I","-B",str(HERE/"receipt_reader.py")]).strip()
    return None if out==b"absent" else bytes.fromhex(out.decode("ascii")).decode("ascii")


def sync_dir():
    fd=os.open(SINK,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def prepare(verified,prior=False):
    private()
    check(re.fullmatch(r"-?[0-9]{1,16}",verified),"bounded decimal payload")
    b=verified.encode("ascii")
    scratch=SINK/("prior.tmp" if prior else "candidate.tmp")
    fd=os.open(scratch,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        check(os.write(fd,b)==len(b),"short write")
        os.fchmod(fd,0o400)
        os.fsync(fd)
        check(os.pread(fd,64,0)==b,"snapshot content")
        token=identity(os.fstat(fd))
    finally:
        os.close(fd)
    check(token!=identity(STAGE.stat()),"no alias of editable stage")
    return scratch,token


def publish(candidate):
    private()
    src,token=candidate
    check(src in (SINK/"candidate.tmp",SINK/"prior.tmp",STAGE),"fixed source")
    check(token==identity(src.lstat()) and stat.S_ISREG(src.lstat().st_mode),"source changed")
    try:
        try:
            # The link operation, not a preceding exists() check, arbitrates the slot.
            os.link(src,TARGET,follow_symlinks=False)
        except FileExistsError:
            return None
        check(token==identity(TARGET.lstat()),"attachment")
    finally:
        if src!=STAGE:
            src.unlink()
        sync_dir()
    return token


def retract(token):
    private()
    check(token is not None and token==identity(TARGET.lstat()),"not this publication")
    TARGET.unlink()
    sync_dir()
    check(read_current() is None,"withdrawal")
