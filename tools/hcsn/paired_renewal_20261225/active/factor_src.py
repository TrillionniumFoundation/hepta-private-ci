"""Generate the three matched controls for the unchanged reference .cu translation unit."""

from pathlib import Path
import sys

from cuda_learn import SOURCE, digest


def source():
    here = Path(__file__).resolve().parent
    src = (here / "age_kernel.cu").read_text() + (here / "train_age.cu").read_text()
    if digest(src.encode()) != SOURCE:
        raise ValueError("wrong CUDA revision")

    def change(a, b):
        nonlocal src
        if src.count(a) != 1:
            raise ValueError(a)
        src = src.replace(a, b)

    change(
        "    float q=(.121f-.086f*x)*200;",
        """#if LOGISTIC
    float v=1.f/(1.f+expf(-2.f*x));
    slope=2.f*v*(1.f-v);
    return v;
#else
    float q=(.121f-.086f*x)*200;""",
    )
    change("    return pos*pos;", "    return pos*pos;\n#endif")
    change("constexpr float resp=.85f/", "constexpr float resp=(PHASE?.85f:0.f)/")
    # Multiplying by zero alone would not ensure transcendental calls are removed.
    change("float delta=resp*", "float delta=PHASE ? resp*")
    change("sinf(h+d)-sinf(h));", "sinf(h+d)-sinf(h)) : 0.f;")
    change(
        "float local=2*(dy[2*base+i]+p*g)+factor*(u+r+s);",
        "float local=2*(dy[2*base+i]+p*g)+(PHASE ? factor*(u+r+s):0.f);",
    )
    change("float h2=factor*(s-cosf(h));", "float h2=PHASE ? factor*(s-cosf(h)):0.f;")
    change(
        "next1=next2+factor*(r-cosf(a))+h2;",
        "next1=PHASE ? next2+factor*(r-cosf(a))+h2:0.f;",
    )
    return src


if __name__ == "__main__":
    sys.stdout.write(source())
