"""A six-i64 protocol guard, checked before every side effect including commit."""
from contextlib import contextmanager
from itertools import product
import json
from pathlib import Path
import sys
from fusion import HERE,V12

sys.path.insert(0,str(V12/"runtime"))
from native import build

PROGRAM = HERE/"commit.hepta"


def reference(action,left,mask,phase,code,locked):
    if not (0<=left<=4 and 0<=mask<=15 and 0<=phase<=2 and 0<=code<=63 and locked in (0,1)):
        return -1
    if (phase==1 and not 1<=left<=2) or (phase==2 and left>1):
        return -1
    if action==0:
        return action
    if 1<=action<=4 and left and mask & (1<<(action-1)):
        return action
    if action==5 and phase==0 and 2<=left<=3:
        return action
    target = action-8
    if 0<=target<=63 and phase==1 and target!=code and (not locked or code//16==target//16):
        return action
    return -1


def source():
    args = ",".join(f"{name}:i64" for name in ("action","left","mask","phase","code","locked"))
    lines = ["hia-asm.v1 hepta.hia.program.v8 guarded_revision_v1","exports(check)",
             f"fn check({args}) -> (i64) effects(trap) entry(entry)",f"block entry({args})"]
    def emit(name,expression,kind="i64"):
        lines.append(f"  {name}:{kind} = {expression}")
        return name
    def flag(name,expression):
        return emit(name,expression,"bool")
    def inside(name,var,lo,hi):
        flag(name+"_lo",f"compare.ge({var},k{lo})")
        flag(name+"_hi",f"compare.le({var},k{hi})")
        return flag(name,f"bool.and({name}_lo,{name}_hi)")
    emit("bad",'const() {"value":-1}')
    for k in (0,1,2,3,4,5,8,15,48,63,71):
        emit(f"k{k}",'const() {"value":'+str(k)+'}')
    valid = None
    for var,high in (("left",4),("mask",15),("phase",2),("code",63),("locked",1)):
        ok = inside("ok_"+var,var,0,high)
        valid = ok if valid is None else flag("valid_"+var,f"bool.and({valid},{ok})")
    flag("before","compare.eq(phase,k0)")
    flag("just_read","compare.eq(phase,k1)")
    flag("closed","compare.eq(phase,k2)")
    inside("post_left","left",1,2)
    flag("post","bool.and(just_read,post_left)")
    flag("tail_left","compare.le(left,k1)")
    flag("tail","bool.and(closed,tail_left)")
    flag("after","bool.or(post,tail)")
    flag("clock","bool.or(before,after)")
    flag("state",f"bool.and({valid},clock)")
    flag("stop","compare.eq(action,k0)")
    inside("arm","action",1,4)
    emit("safe_arm","select(arm,action,k1)")
    emit("shift","int.sub.checked(safe_arm,k1)")
    emit("bit","int.shl.checked(k1,shift)")
    emit("match","bit.and(bit,mask)")
    flag("open","compare.ne(match,k0)")
    flag("funded","compare.gt(left,k0)")
    flag("available","bool.and(open,funded)")
    flag("packet","bool.and(arm,available)")
    inside("window","left",2,3)
    flag("can_read","bool.and(before,window)")
    flag("ask","compare.eq(action,k5)")
    flag("read","bool.and(ask,can_read)")
    inside("change","action",8,71)
    emit("safe_target","select(change,action,k8)")
    emit("target","int.sub.checked(safe_target,k8)")
    emit("old_token","bit.and(code,k48)")
    emit("new_token","bit.and(target,k48)")
    flag("same","compare.eq(old_token,new_token)")
    flag("free","compare.eq(locked,k0)")
    flag("compatible","bool.or(free,same)")
    flag("different","compare.ne(target,code)")
    flag("eligible","bool.and(compatible,different)")
    flag("paid","bool.and(post,change)")
    flag("reset","bool.and(paid,eligible)")
    flag("normal","bool.or(stop,packet)")
    flag("review","bool.or(read,reset)")
    flag("allow","bool.or(normal,review)")
    flag("ok","bool.and(state,allow)")
    emit("answer","select(ok,action,bad)")
    return ("\n".join(lines+["  ret(answer)","end"])+"\n").encode("ascii")


@contextmanager
def compiled(backend):
    with build(backend,program_path=PROGRAM,expected_bytes=source(),argc=6,entry="check") as api:
        yield api


def verify(backend):
    with compiled(backend) as (guard,interpret,info):
        count,accepted,interpreted = 0,0,0
        def check(row,slow=False):
            nonlocal count,accepted,interpreted
            wanted = reference(*row)
            if wanted!=guard(*row):
                raise ArithmeticError(("native",row,wanted))
            if slow and wanted!=interpret(*row):
                raise ArithmeticError(("interpreter",row,wanted))
            count += 1
            accepted += wanted>=0
            interpreted += slow
        for row in product(range(72),range(5),range(16),range(3),range(64),range(2)):
            check(row,count%65537==0)
        for j in range(6):
            for val in (-(1<<63),-1,1<<20,(1<<63)-1):
                row = [1,2,15,0,0,0]
                row[j] = val
                check(row,True)
        from trace import trace
        guarded = []
        def record(*args):
            guarded.append(list(args))
            return guard(*args)
        if json.loads(json.dumps(trace(guard=record))) != json.loads((HERE/"trace.json").read_text()):
            raise ArithmeticError("guarded execution diverged")
        return dict(backend=info,checked=count,accepted=accepted,interpreted=interpreted,
                    guard_calls=guarded)


if __name__ == "__main__":
    if sys.argv[1]=="--emit":
        sys.stdout.buffer.write(source())
    else:
        print(json.dumps(verify(Path(sys.argv[1])),indent=2,allow_nan=False))
