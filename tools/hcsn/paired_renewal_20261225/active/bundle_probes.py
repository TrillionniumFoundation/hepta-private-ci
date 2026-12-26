"""Assemble an offline CUDA rerun with frozen CPU tables and only anonymous tokens."""

from pathlib import Path
import sys, hashlib, base64, lzma, subprocess
from contract_table import coefficients


def build(pack):
    first = subprocess.check_output([sys.executable, "bundle_relation.py", str(pack)])
    assert (
        hashlib.sha256(first).hexdigest()
        == "4c89bfcf88eaaa2084898456338aab41225605048ef68b82aefe857631d3111c"
    )
    prefix = first.decode().split("from relation_net import experiment\n")[0]
    raw = b"".join(t.contiguous().numpy().tobytes() for t in coefficients())
    assert (
        hashlib.sha256(raw).hexdigest()
        == "57032e7d8266a86a82f09e1eb112e78fb8cff799cf9b6f0feea41ef8ddc6a5ca"
    )
    script = Path("t4_probes.py").read_text().split('if __name__ == "__main__":')[0]
    encoded = base64.b85encode(lzma.compress(raw))
    program = (
        prefix
        + "\n"
        + script
        + f"\nraw=lzma.decompress(base64.b85decode({encoded!r}))\n"
    )
    program += """result=run(payload,raw)
torch.cuda.synchronize()
Path("probes_cuda.json").write_text(json.dumps(result,allow_nan=False,separators=(",",":"))+"\\n")
"""
    assert len(program.encode()) < 256 * 1024
    compile(program, "probe.py", "exec")
    return program


if __name__ == "__main__":
    print(build(Path(sys.argv[1])), end="")
