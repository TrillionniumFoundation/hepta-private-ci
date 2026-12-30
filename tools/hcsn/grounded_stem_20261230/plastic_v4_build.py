"""Compile an offline readback-only executable from the frozen Rust sources in a new workspace."""
from pathlib import Path
import subprocess
from tools.hcsn.grounded_stem_20261230 import plastic_port as old
from tools.hcsn.grounded_stem_20261230 import plastic_fast_eval as f

HERE=Path(__file__).resolve().parent


def compile_cold(source,work,vm):
    f.pins(vm)
    source=source.resolve()
    work=work.resolve()
    work.mkdir(exist_ok=False)
    for path,data in old.port.checked(source,"decision_port_sources.sha256"):
        dst=work/Path(path).relative_to("codex-rs")
        dst.parent.mkdir(exist_ok=True,parents=True)
        dst.write_bytes(data)
    (work/"probe/src").mkdir(parents=True)
    (work/"Cargo.toml").write_text(old.port.WORKSPACE)
    (work/"Cargo.lock").write_bytes((old.HERE/"decision_port.lock").read_bytes().replace(
        b"hia-decision",b"hia-plasticity"))
    (work/"probe/Cargo.toml").write_text(old.port.PROBE.replace("hia-decision","hia-plasticity"))
    prefix,tail=(old.HERE/"plastic_port.rs").read_bytes().split(b"\nfn main() {")
    if not tail or not prefix:
        raise ValueError("unexpected adapter")
    (work/"probe/src/main.rs").write_bytes(prefix+b"\n"+(HERE/"plastic_v4_cold.rs").read_bytes())
    subprocess.run(["cargo","build","--locked","--offline","-p","hia-plasticity",
                    "--target-dir",str(work/"target")],cwd=work,check=True)
    return work/"target/debug/hia-plasticity"


if __name__=="__main__":
    import sys
    print(compile_cold(*map(Path,sys.argv[1:])))
