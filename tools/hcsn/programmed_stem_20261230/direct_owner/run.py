"""Run one test in a private, disposable two-package copy. Never edit the checkout."""
from pathlib import Path
import os
import subprocess
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent

def main(repo, export):
    root = repo / 'codex-rs'
    manifest = (root/'Cargo.toml').read_text()
    cut = manifest[manifest.index("[workspace.package]"):manifest.index("[workspace.dependencies]")]
    deps = [s for s in manifest.splitlines() if s.split(' = ')[0] in
            ['ed25519-dalek','pretty_assertions','tempfile','sha2']]
    lints = manifest[manifest.index("[workspace.lints]"):manifest.index("[workspace.metadata.cargo-shear]")]
    man = ('[workspace]\nmembers = ["hepta-types","hepta-learning-artifacts"]\nresolver = "2"\n\n'
           +cut+'[workspace.dependencies]\n'+'\n'.join(deps)+'\n'+lints)
    with tempfile.TemporaryDirectory(prefix="hepta-owner-") as temp:
        work = Path(temp) / 'codex-rs'
        work.mkdir()
        (work/'Cargo.toml').write_text(man)
        for name in ['hepta-types','hepta-learning-artifacts']:
            shutil.copytree(root/name, work/name, ignore=shutil.ignore_patterns('target'))
        if (root/'rust-toolchain.toml').exists():
            shutil.copyfile(root/'rust-toolchain.toml',work/'rust-toolchain.toml')
        for name in ['base.f64','child.f64','paired_replay.json']:
            shutil.copyfile(export/name,work.parent/name)
        test = work/'hepta-learning-artifacts/src/hcsn_direct_edit_tests.rs'
        text = test.read_text()
        src = 'const REPLAY: &[u8] = b"independently checked fixture rows and anchor predictions";'
        if text.count(src)!=1:
            raise ValueError("test fixture changed")
        dst = 'const REPLAY: &[u8] = include_bytes!("../../../paired_replay.json");'
        test.write_text(text.replace(src,dst)+(HERE/'paired_case.rs').read_text())
        trial = subprocess.run(["cargo","test","--offline","--quiet","-p",
                                "codex-hepta-learning-artifacts",
                                "paired_810x193_real_candidate_under_test_owner"],
                               cwd=work,check=True,env=dict(os.environ,CARGO_TARGET_DIR=str(work/'target')),
                               stdout=subprocess.PIPE,text=True)
        print(trial.stdout)
        if '1 passed; 0 failed;' not in trial.stdout:
            raise RuntimeError('test not found')


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
