"""Compose an independent CPU/CUDA experiment, keeping all prior bundles byte stable."""

from pathlib import Path
import sys

from adjoint import CPP
from smooth_package import build_smooth

HERE = Path(__file__).resolve().parent


def change(s, items):
    for old, new in items:
        if s.count(old) != 1:
            raise ValueError((old, s.count(old)))
        s = s.replace(old, new)
    return s


def kernel_text():
    s = (
        CPP[: CPP.index("struct Tile")]
        + (HERE / "contract_tile.hpp").read_text()
        + "\n"
        + CPP[CPP.index("template<bool reverse>") :]
    )
    s = s.replace("const Pair *table", "const Real *table").replace(
        "sample(table,age,x)", "sample(table,age,x,coeff)"
    )
    s = change(
        s,
        [
            (
                "int stride, int base, Real anchor) {",
                """int stride, int base, Real anchor, Real* out_dc) {
    const Real* rest=table+769*193*5;
    const Real* coeff=rest+3+3*(base%stride);
    Real dc[3]={};
    #pragma unroll
    for(int k=0;k<3;++k) anchor-=rest[k]*coeff[k];""",
            ),
            (
                "        Real f = dj[t];",
                """        Real f = dj[t];
        #pragma unroll
        for(int k=0;k<3;++k) dc[k]-=g*rest[k];""",
            ),
            (
                "            Real rate = w*tile.du(g,f);",
                """            #pragma unroll
            for(int k=0;k<3;++k) dc[k]+=g*w*tile.dc[k];
            Real rate = w*tile.du(g,f);""",
            ),
            (
                "    }\n}\n\nHX_KERNEL",
                """    }
    #pragma unroll
    for(int k=0;k<3;++k) out_dc[k]=dc[k];
}

HX_KERNEL""",
            ),
            (
                "run<true>(input,table,cot,output,width,base,anchor);",
                "run<true>(input,table,cot,output,width,base,anchor,output+8*n+3*i);",
            ),
            (
                "run<false>(input,table,cot,output,width,base,anchor);",
                "run<false>(input,table,cot,output,width,base,anchor,nullptr);",
            ),
        ],
    )
    return s


def build_chart():
    code = build_smooth()
    dispatcher = code[code.index("class Kernel:") : code.index("@lru_cache(4)\ndef kernel(")]
    dispatcher = change(
        dispatcher,
        [
            ("class Kernel:", "class ContractKernel:"),
            ("def __init__(self, device, dtype, quadratic):", "def __init__(self, device, dtype):"),
            ("(QUADRATIC if quadratic else CPP)", "CONTRACT"),
            ("table.shape != (769, 193, 2)", "table.shape != (769*193*5+3+3*x.size(2),)"),
            ("x.numel() < 2**31", "x.numel() < 2**30"),
            (
                "out = torch.empty_like(x)",
                "out = torch.empty_like(x) if grad is None else x.new_empty(x.numel()//8*11)",
            ),
        ],
    )
    blocks = [
        (HERE / file).read_text().split("# SHARED\n", 1)[1]
        for file in ("contracts.py", "contract_operator.py")
    ]
    body = "\nCONTRACT=" + repr(kernel_text()) + "\n" + dispatcher + "\n".join(blocks) + "\n\n"
    code = change(
        code,
        [
            (
                "def make_net(name):",
                body + """def make_net(name):
    if name in ("learn","locked"):
        net=Learnable()
        net.contract_logit.requires_grad_(name=="learn")
        return net""",
            ),
            (
                "        opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)",
                """        if mode=="learn":
            base_group=[p for p in model.parameters() if p is not model.contract_logit]
            opt=torch.optim.AdamW([{"params":base_group},{"params":[model.contract_logit],"lr":.04}],lr=.004,weight_decay=.01)
        else:
            opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)""",
            ),
            (
                "    marks = {}\n    for level",
                """    marks = {}
    edit=None
    if mode in ("learn","locked"):
        with torch.no_grad():
            logits=model.contract_logit.detach().clone()
            model.contract_logit.zero_()
            reset,other=evaluate(model,e,z)
            model.contract_logit.copy_(logits)
            edit=dict(logits=logits.cpu().tolist(),reset=reset,changed=int((pred!=other).sum()))
    for level""",
            ),
            ("        parameters=params,", "        parameters=params,edit=edit,"),
            (
                'modes = ["quadratic","fast","attention"]',
                'modes = ["locked","learn","quadratic","attention"]',
            ),
            (
                "    results = []",
                """    t=time.perf_counter()
    contract_grid()
    chart_kernel(x.device,x.dtype)
    sync(device)
    chart_setup=time.perf_counter()-t
    chart_vjp=check_chart(device,torch.float32)
    results = []""",
            ),
            (
                "        compile=compilation, new_compile=new_compile, checks=checks,",
                "        compile=compilation,new_compile=new_compile,checks=checks,chart_setup=chart_setup,chart_vjp=chart_vjp,",
            ),
            ('with open("smooth.json",', 'with open("chart.json",'),
        ],
    )
    compile(code, "chart_device.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_chart())
