"""One observed HIA call from a retained owner frame, with cold readback only on replay."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

LIB = "b8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83"
PINS = {
    "exact_wire.py":"c48600a12119cae2a45f30c75fa4c5709d39581711e3ec433685e0c020d4f279",
    "exact_reference.py":"645eed424ebd6e4a7aa97c021dc28d7b8f77f4d860cd390930260f9283d0baa3",
    "exact_native.py":"69c1be181ef06cae20d1c618ac9fc7ae6f4552bc07e8068443fed1085f4a8fe6",
}


def ensure(ok,why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def sources():
    base = Path(__file__).resolve().parent
    for name,expected in PINS.items():
        ensure(digest((base/name).read_bytes())==expected,"wrong dependency")
    for mod in ("exact_wire","exact_native","exact_reference"):
        if mod in sys.modules:
            ensure(Path(sys.modules[mod].__file__).resolve()==base/(mod+".py"),"wrong import")


def reference(out,context):
    sources()
    import exact_wire
    import exact_reference
    sources()
    raw = (out/"frame.bin").read_bytes()
    ensure(digest((out/"context.bin").read_bytes())==context==raw[48:80].hex(),"context")
    exact_wire.verify_binding(raw)
    a,b = [json.loads((out/file).read_bytes()) for file in ("parent.bin","candidate.bin")]
    expected = exact_wire.fixture_frame(64,a["bias_q24"],b["bias_q24"],1<<24,bytes.fromhex(context))
    ensure(raw==expected,"full original binding")
    status,oracle = exact_reference.evaluate(raw)
    ensure(status==192,"invalid frame")
    return raw,oracle


def retained(out,context):
    raw,expected = reference(out,context)
    case = out/"calls"/"prefix64"
    begin,end = [json.loads((case/file).read_bytes()) for file in ("BEGIN.json","RETURN.json")]
    ensure(all(end[k]==v for k,v in begin.items()) and begin["input_sha256"]==digest(raw)
           and begin["library"]["sha256"]==LIB and begin["index"]==1 and
           begin["library"]==end["library_after"] and end["native_calls"]==1 and
           end["return_confirmed"] is True and end["status_u32"]==192 and
           end["identity_error"] is None and all(end["guards"].values()),"original return")
    ensure(begin["monotonic_ns_before_dispatch"]<=end["call_started_monotonic_ns"]<=
           end["call_returned_monotonic_ns"]<begin["original_child_deadline_monotonic_ns"],"deadline")
    ensure((case/"input.frame.bin").read_bytes()==raw,"frame")
    before,after = [[(case/(k+"."+mark+".bin")).read_bytes() for k in
                     ("input","output","workspace")] for mark in ("before","after")]
    ensure(before==[b"\xd3"*16+raw+b"\xd3"*16,b"\xa5"*224,b"\xc7"*32],"intent")
    ensure(after==[before[0],b"\xa5"*16+expected+b"\xa5"*16,before[2]]
           and end["after_sha256"]==list(map(digest,after)),"return bytes")
    return after[1][16:208],end


def once(out,library,context):
    deadline = time.monotonic_ns()+5_000_000_000
    raw,expected = reference(out,context)
    import exact_native
    sources()
    ensure(not (out/"calls").exists() and not (out/"output.bin").exists(),"one attempt")
    kernel = exact_native.ExactLossNativeV1(library,LIB,out/"calls")
    status,_,after,_ = kernel.invoke(dict(raw=raw,output_capacity=192,workspace_length=0,
                                          case_id="prefix64"),deadline)
    ensure(kernel.begun==kernel.returned==1 and status==192,"one successful return")
    actual,_ = retained(out,context)
    ensure(actual==after[1][16:208]==expected and time.monotonic_ns()<deadline,"returned byte identity")
    exact_native.save(out/"output.bin",actual)


if __name__=="__main__":
    once(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
