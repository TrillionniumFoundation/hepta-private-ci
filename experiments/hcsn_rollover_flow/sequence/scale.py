"""Build the same six model families at fixed 3,072 positions per update."""
from sequence.controls import controls

SHAPES = {"s128d128":(128,128), "s512d128":(512,128),
          "s128d256":(128,256), "s512d256":(512,256)}


def size(name, source, base):
    n,d=SHAPES[name]
    b=3072//n
    code=controls(base)
    # All use fixed time constants and train every dense matrix.
    assert b*d%256==0 and b*n==3072
    for old,new in [
        ("D=128, B=24, T=128", f"D={d}, B={b}, T={n}"),
        ("P=10*K", "P=2*K+16*D*D"),
        ("int mode=start+(run+rep*3)%(end-start),seed=17+rep*14;",
         """const int ids[]={0,1,2,7,8,9};
        int mode=ids[start+(run+rep*5)%(end-start)],seed=307+rep*14;"""),
        ("end>15","end>6"),
        ("(mode==8||mode==10||mode==11||mode==13)","(mode==0||mode==8)"),
        ("init(0,.07)","init(0,.07*sqrt(128./D))"),
        ("float lr=.002f","float lr=.002f*sqrtf(128.f/D)"),
        ]:
        assert old in code,old
        code=code.replace(old,new)
    for old,new in [("len(buf) - 128, 128",f"len(buf) - {n}, {n}"),
                    ("i + 129",f"i + {n+1}"),("len(split) >= 24",f"len(split) >= {b}")]:
        assert old in source
        source=source.replace(old,new)
    return source,code
