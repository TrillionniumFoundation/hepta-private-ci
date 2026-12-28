"""One owned F64 shadow edit with known-image-only synchronous recovery."""
import hashlib,os,stat

class ShadowRecoveryError(RuntimeError):
    pass

def digest(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def cycle(fd,base,candidate,fault_hook=None):
    if type(base) is not bytes or type(candidate) is not bytes or len(base)<8 or len(candidate)!=len(base) or base[:-8]!=candidate[:-8]:
        raise ValueError("one final F64 word only")
    size=len(base);offset=size-8
    def image():return os.pread(fd,size+1,0)
    def hook(stage):
        if fault_hook is not None:fault_hook(stage,fd,base,candidate)
    known={base[:offset]+candidate[offset:offset+n]+base[offset+n:] for n in range(9)}
    intent=False;failure=None;applied=False;recovery=None
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_size!=size or image()!=base:
            raise ValueError("shadow precondition not exact base")
        intent=True
        n=os.pwrite(fd,candidate[-8:],offset)
        if n!=8:raise OSError("short eight-byte candidate write")
        hook("after_write")
        os.fsync(fd);hook("after_fsync")
        if image()!=candidate:raise ValueError("applied image differs from exact candidate")
        applied=True
    except BaseException as exc:
        failure=exc
    finally:
        current=image()
        if current==base:
            recovery="already_exact_base"
        elif intent and current in known:
            n=os.pwrite(fd,base[-8:],offset)
            if n!=8:
                raise ShadowRecoveryError("inverse short write; current="+str(digest(image()))) from failure
            os.fsync(fd)
            if image()!=base:
                raise ShadowRecoveryError("inverse not exact base; current="+str(digest(image()))) from failure
            recovery="known_intent_image_restored"
        else:
            raise ShadowRecoveryError("unknown shadow image preserved; current="+str(digest(current))) from failure
    if failure is not None:
        try:failure.shadow_recovery={"state":recovery,"base":digest(base),"restored":True}
        except BaseException:pass
        raise failure
    return {"candidate_readback_passed":applied,"recovery":recovery,
        "base":digest(base),"candidate":digest(candidate),
        "restored":True,"scope":"Synchronous known-image recovery only; hard-kill recovery is a separate transaction subsystem."}
