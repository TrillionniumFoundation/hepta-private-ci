"""Apply the frozen two-head formula using checked integer products and HIA nearest-even packing."""
from argparse import ArgumentParser
import ctypes as ct
import json
from pathlib import Path
import tempfile

import numpy as np

from .birth import target
from .review import ROOT,Independent,check,choices,serialize,sha


def scaled(x,bits):
    n,d = float(x).as_integer_ratio()
    p,r = divmod(n<<bits,d)
    check(r==0 and abs(p)<1<<63,"exact input scaling")
    return p


def inputs(parent,mem,learn,coefficients):
    words = np.frombuffer(parent,dtype="<f4")
    check(len(words)==8194 and np.array_equal(np.asarray(coefficients,dtype="<f4"),coefficients),
          "word count or coefficient")
    f,s = np.array(coefficients,float)-words[-2:]
    a,b = scaled(f,25),scaled(f+s,25)
    flattened = [a,b]
    bound,smallest,halfways = 0,1<<63,0
    for j,old in enumerate(words[:-2]):
        x = scaled(old,67)
        h,k = scaled(learn.flat[j%4096],42),scaled(mem.flat[j%4096],42)
        width = abs(x)+abs(a*h)+abs(b*k)
        check(width<1<<63,"sum range")
        y = abs(x+a*h+b*k)
        check(y==0 or y>=1<<23,"small magnitude")
        if y:
            smallest = min(y,smallest)
        shift = y.bit_length()-24
        halfways += int(shift>0 and y%(1<<shift)==1<<(shift-1))
        bound = max(bound,width)
        flattened.extend([x,h,k])
    return np.array(flattened,dtype="<i8"),dict(max_abs_bound=str(bound),min_nonzero=str(smallest),
                                              exactly_halfway=halfways)


class Physical:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("install.hepta").read_bytes()
        path = Path(tmp)/"install.so"
        receipt = build_core(assemble_program(source),path,backend="native",kind="shared",
                             foreign_buffer_exports=(("install",1<<20),))
        check(receipt["ok"] and sha(path.read_bytes())==receipt["artifact_sha256"],"HIA ELF")
        self.report = {k:receipt[k] for k in ("profile","target","core_sha256","artifact_sha256",
                       "artifact_bytes","machine_text_bytes","object_sha256","implementation_sha256",
                       "exports")}
        self.report["source_sha256"] = sha(source)
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.install
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fn.restype = ct.c_uint64

    def run(self,x):
        check(x.dtype=="<i8" and x.ndim==1 and 5<=len(x)<=2+3*8192 and (len(x)-2)%3==0 and
              x.flags.c_contiguous,"HIA shape")
        y = np.full((len(x)-2)//3,1<<63,dtype="<u8")
        status = self.fn(x.ctypes.data,x.nbytes,y.ctypes.data,y.nbytes)
        check(not status and (y<1<<32).all(),"native write")
        return y.astype("<u4").tobytes()


def qualify(core):
    # The fixed scale is 2**67. Include exact ties with both parities, carry and negatives.
    cases = [0]
    for k in range(1,40):
        for high in ((1<<23),(1<<23)+1,(1<<24)-1):
            mid = (high<<k)+(1<<(k-1))
            cases.extend(sign*(mid+step) for sign in (1,-1) for step in (-1,0,1))
    x = np.zeros((len(cases),3),dtype="<i8")
    x[:,0] = cases
    actual = core.run(np.r_[np.zeros(2,dtype="<i8"),x.ravel()])
    expected = []
    for number in cases:
        val = abs(number)
        cut = max(val.bit_length()-24,0)
        kept,tail = divmod(val,1<<cut)
        rounded = kept+int(2*tail>1<<cut or (2*tail==1<<cut and kept%2))
        expected.append((-1 if number<0 else 1)*rounded*2.**(cut-67))
    check(np.array(expected,dtype="<f4").tobytes()==actual,"rounding cases")
    return len(cases)


def verify(models,destination=None):
    model = Independent(models)
    parent = model.initial
    records = json.loads((ROOT/"results.json").read_bytes())
    inputs_from_agent = json.loads((ROOT/"actions.json").read_bytes())
    if destination:
        destination.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="hia-generate-") as tmp:
        core = Physical(tmp)
        tests = qualify(core)
        receipts = []
        for row in records["generations"]:
            i = row["generation"]
            check(row["ancestor"]==sha(parent),"lineage")
            feedback = choices(inputs_from_agent[f"g{i}/feedback"],48,24).reshape(2,24,24)
            check(sha(feedback.tobytes())==row["feedback_sha256"],"observations")
            old = np.frombuffer(parent[-8:],"<f4").astype(float)
            c = ((old+target(*feedback))*.5 if feedback[0].any() else old).astype("<f4")
            check(c.tolist()==row["coefficients_after"],"host gains")
            data,limits = inputs(parent,model.mem,model.learn,c)
            head = core.run(data)
            child = head+np.array(c,dtype="<f4").tobytes()
            check(sha(child)==row["proposal"],"physical words")
            if destination:
                (destination/f"candidate_{i}.f32").write_bytes(child)
            if row["accepted"]:
                parent = child
            check(sha(parent)==row["committed"],"rollback")
            receipts.append(dict(generation=i,input=sha(data.tobytes()),weights=sha(head),
                                 checkpoint=sha(child),committed=sha(parent),bounds=limits))
    check(sha(parent)==records["final"]["committed"],"final")
    return dict(core=core.report,rows=receipts,quantize_cases=tests,
                words=len(receipts)*8192,active=sha(parent))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("models",type=Path)
    p.add_argument("--output",type=Path)
    a = p.parse_args()
    print(serialize(verify(a.models,a.output)).decode(),end="")
