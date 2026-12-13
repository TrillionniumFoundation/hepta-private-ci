"""Generate the paired-panel runner with ordered FP32 gradient reductions.

python -B -m sequence.ordered /tmp/job.py transfer [steps count start end]
Use a half-open mode range within transfer 7:15, quote 7:13 or root 7:9.
The same executable, GPU and toolchain are the intended repeatability target.
"""
import ast
import base64
from pathlib import Path
import sys
import tempfile
import zlib

from sequence import paired_panels


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return src.replace(old, new)


def prepare(src, task):
    """Modify only the shared embedding and learned dt/rho gradient paths."""
    start = src.index("template<bool REV> __global__ void embedding")
    end = src.index("struct Arena", start)
    kernels = Path(__file__).with_suffix(".cuh").read_text()
    src = src[:start] + kernels + "\n" + src[end:]
    src = once(src, "embedding<false><<<", "read_embedding<<<")
    src = once(src, """        OK(cudaMemset(g,0,K*sizeof(float)));
        embedding<true><<<H/TILE,TILE>>>(x,g,delta);""",
               "        ordered_embedding<<<V,TILE>>>(x,g,delta);")

    # Only layer zero uses trainable recurrent coefficients. Keep the
    # original zero-fill of the unused tail in the attention and LIF controls.
    if task == "root":
        # Fixed bank channels have no learnable dt/rho contribution.
        src = once(src, "if(REV&&!bank){", """if(REV&&bank){
        dp[i]=0.f;
        dp[B*D+i]=0.f;
    }else if(REV){""")
        dt, rho = "float(ddt*.6*l*(1-l))", "float(damp*2.*qg*(1.-qg))"
        # Preserve the default two-mode rotation, also allow either singleton.
        src = once(src, "mode=7+(run+rep)%2", "mode=start+(run+rep)%(end-start)")
    else:
        dt, rho = "ddt*.6f*l*(1-l)", "damp*2.f*qg*(1-qg)"
    src = once(src, f"atomicAdd(dp+d,{dt});", f"dp[i]={dt};")
    src = once(src, f"atomicAdd(dp+D+d,{rho});", f"dp[B*D+i]={rho};")

    # tmp[2*H] holds the retired MLP adjoint. Both launches use the same
    # stream, before rms<true> reuses tmp for the input adjoint.
    src = once(src,
               "else recurrent<true><<<B*D/TILE,TILE>>>(m,qkv,tab,z,mixout,d,dqkv,w+2*W+K,dw+2*W+K);",
               """else{
            recurrent<true><<<B*D/TILE,TILE>>>(m,qkv,tab,z,mixout,d,dqkv,w+2*W+K,tmp);
            ordered_dynamics<<<1,2*D>>>(tmp,dw+2*W+K);
        }""")
    assert "atomicAdd" not in src and "tmp=get(2*H)" in src
    assert "cudaMemset(g+10*K,0,2*D*sizeof(float))" in src
    return src


def build(target, task, *override):
    if task not in paired_panels.START:
        raise ValueError("Expected transfer, quote or root")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"paired.py"
        paired_panels.build(path, task)
        raw = path.read_text()
    call = ast.parse(raw).body[-1].value
    blob = ast.literal_eval(call.args[1].args[0].args[0])
    defaults = ast.literal_eval(call.args[3])
    if override:
        if len(override) != 4:
            raise ValueError("Provide all four arguments: steps count start end")
        args = list(map(int, override))
        steps, count, start, end = args
        if steps < 8 or steps % 8 or count < 1 or not defaults[2] <= start < end <= defaults[3]:
            raise ValueError(f"Expected positive steps divisible by 8, count > 0 and "
                             f"{defaults[2]} <= start < end <= {defaults[3]}")
        raw = once(raw, repr(defaults)+")\n", repr(args)+")\n")
    source = prepare(zlib.decompress(base64.b64decode(blob)).decode(), task)
    packed = base64.b64encode(zlib.compress(source.encode(), 9))
    raw = once(raw, repr(blob), repr(packed))
    ast.parse(raw)
    Path(target).write_text(raw)


if __name__ == "__main__":
    build(*sys.argv[1:])
