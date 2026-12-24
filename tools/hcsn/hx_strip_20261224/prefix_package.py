"""Independent fits at fixed first-epoch budgets, one validation at the end of each fit."""

from pathlib import Path
import sys
from contract_package import change
from span_package import build_span


def build_prefix():
    code = build_span()
    part = code[code.index("def span_trial(") :]
    code = code[: code.index("def span_trial(")]
    part = change(
        part,
        [
            (
                'source, kind, algo = mode.split("_")',
                """kind="boundary"
    source="local"
    style,count=mode.split("_")
    algo="write" if style=="write" else "bp"
    plan=order[0]
    steps=min(len(plan),int(count))""",
            ),
            (
                "    x = extract(raw)",
                """    groups=plan[:steps]
    if steps<len(plan) and style!="whole":
        ids=torch.cat(groups)
        raw,y=raw[ids],y[ids]
        groups=torch.arange(len(y),device=raw.device).split(512)
    order=[groups]
    x = extract(raw)""",
            ),
            ("        mode=mode,", "        mode=mode,steps=steps,examples=len(y),"),
            ("for threshold in (90, 95, 97, 98):", "for threshold in (90, 95, 96, 97, 98):"),
            (
                "        modes = SPAN_ARMS.copy()",
                """        modes = ["write_1","prefix_1","whole_1","write_108","prefix_108"] if smoke else [f"{a}_{k}" for k in [7,14,27,54,108] for a in ["write","prefix","whole"] if (a,k)!=("whole",108)]""",
            ),
            ('with open("span.json",', 'with open("prefix.json",'),
        ],
    )
    script = code + part
    compile(script, "prefix.py", "exec")
    return script


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_prefix())
