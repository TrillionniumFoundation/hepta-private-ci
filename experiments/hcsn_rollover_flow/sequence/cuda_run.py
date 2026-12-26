"""Emit a stand-alone runner with only the mathematical table and the CUDA source."""
from pathlib import Path
import base64
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import sysconfig
import tempfile
import zlib


def run(table, code, files, args):
    packed = [table]
    seen = set()
    folder = Path(sysconfig.get_path("stdlib"))
    records = []
    for names in files:
        split = []
        for name in names.split():
            f = folder / (name + ".py")
            if not f.is_file():
                f = folder / name / "__init__.py"
            if not f.is_file():
                continue
            buf = f.read_bytes().replace(b"\r\n", b"\n")
            for i in range(0, len(buf) - 128, 128):
                row = buf[i:i + 129]
                if row not in seen:
                    split.append(row)
                    seen.add(row)
        assert len(split) >= 24
        block = b"".join(split)
        records.append([len(split), hashlib.sha256(block).hexdigest()])
        packed.extend([struct.pack("<i", len(split)), block])
    print(json.dumps(dict(python=sys.version.split()[0], data=records,
                          table=hashlib.sha256(table).hexdigest(),
                          source=hashlib.sha256(code).hexdigest())), flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "run.cu"
        f.write_bytes(code)
        cc = shutil.which("g++-12") or shutil.which("g++-11")
        exe = Path(tmp) / "byte"
        cmd = ["nvcc", "-arch=native", "-std=c++17", "-O3", f, "-lcublas", "-o", exe]
        subprocess.run(cmd + (["-ccbin", cc] if cc else []), check=True)
        # A host may have staged a newer driver while its loaded kernel
        # module still needs the matching CUDA runtime compatibility directory.
        env = os.environ.copy()
        ver = Path("/proc/driver/nvidia/version")
        if ver.exists():
            import re
            match = re.search(r"Module\s+(\d+\.\d+\.\d+)", ver.read_text())
            if match:
                driver = Path("/usr/local/lib/nvidia-cuda-nvml-" + match[1])
                if (driver/"libcuda.so.1").is_file():
                    env["LD_LIBRARY_PATH"] = os.pathsep.join([str(driver)] +
                        ([env["LD_LIBRARY_PATH"]] if env.get("LD_LIBRARY_PATH") else []))
        subprocess.run([exe, *map(str, args)], input=b"".join(packed), env=env, check=True)


if __name__ == "__main__":
    import ast
    from flow.kernel import LOOK
    here = Path(__file__).resolve().parent
    names = next(ast.literal_eval(node.value) for node in ast.parse((here/"byte.py").read_text()).body
                 if isinstance(node, ast.Assign) and node.targets[0].id == "FILES")
    source = Path(__file__).read_text().split('if __name__')[0]
    def blob(b):
        return "zlib.decompress(base64.b64decode(%r))" % base64.b64encode(zlib.compress(b, 9))
    extended = sys.argv[2:3] == ["controls"]
    from sequence.scale import size, SHAPES
    scaling = len(sys.argv)>2 and sys.argv[2] in SHAPES
    slots = sys.argv[2:3] == ["slots"]
    resample = slots or sys.argv[2:3] == ["resample"]
    retain = resample or sys.argv[2:3] == ["retain"]
    root = sys.argv[2:3] == ["root"]
    midpoint = root or retain or sys.argv[2:3] == ["midpoint"]
    bank = midpoint or sys.argv[2:3] == ["bank"]
    intervene = bank or sys.argv[2:3] == ["intervene"]
    quote = intervene or sys.argv[2:3] == ["quote"]
    transfer = quote or sys.argv[2:3] == ["replicate"]
    tuned = transfer or sys.argv[2:3] == ["tune"]
    deep = scaling or extended or tuned or sys.argv[2:3] == ["blocks"]
    code = (here / "gpu.cu").read_text()
    if deep:
        # Reuse the same corpus, loss, controls, optimizer and measurement harness.
        code = (code[:code.index("struct Model{")] + (here / "blocks.cuh").read_text() +
                code[code.index("    void init(vector"):])
        for old, new in [
                ("P=4*K", "P=10*K"), ("int j=0;j<4;j++", "int j=0;j<P/K;j++"),
                (".006f", ".00015f"), ("float lr=.012f", "float lr=.002f"),
                ("1.e-6+fabs(dp)*.01", "3.e-6+fabs(dp)*.015")]:
            assert old in code
            code = code.replace(old, new)
    if extended:
        from sequence.controls import controls
        code = controls(code)
    if tuned:
        from sequence.controls import tune
        code = tune(code, (here / "tune.cuh").read_text())
    if transfer:
        from sequence.replicate import replicate, MODULES
        code = replicate(code)
        assert all(m not in " ".join(names).split() for m in MODULES)
        names = names[:2] + MODULES
    if quote:
        from sequence.quote import build
        code, LOOK = build(code)
    if midpoint:
        from sequence.midpoint import build as prepare
        code = prepare(code)
    elif bank:
        from sequence.bank import build as prepare
        code = prepare(code)
    elif intervene:
        from sequence.intervene import build as switch
        code = switch(code)
    if scaling:
        source, code = size(sys.argv[2], source, code)
    if retain:
        from sequence.retain import attach
        code = attach(code)
    if resample:
        from sequence.resample import prepare as reset
        code = reset(code)
    if slots:
        from sequence.slots import prepare as snapshots
        code = snapshots(code)
    precision="<f4"
    if root:
        from sequence.root_run import prepare as install_root
        from implicit.cell import TABLE
        code = install_root(code)
        LOOK = TABLE
        precision = "<f8"
    settings = [
        (root, [1200, 4, 7, 9]),
        (retain, [2400, 6, 7, 8]), (bank, [2400, 6, 7, 11]),
        (intervene, [2400, 6, 7, 9]), (scaling, [800, 3, 0, 6]),
        (quote, [2400, 6, 7, 13]), (transfer, [2400, 6, 7, 15]),
        (tuned, [1600, 5, 7, 13]), (extended, [1600, 5, 7, 15]),
        (True, [1600, 5, 0, 7])]
    args = [int(i) for i in sys.argv[3 if deep else 2:]] or next(
        value for enabled,value in settings if enabled)
    assert len(args) == 4
    Path(sys.argv[1]).write_text(source + "run(%s,%s,%r,%r)\n" % (
        blob(LOOK.astype(precision).tobytes()), blob(code.encode()), names, args))
