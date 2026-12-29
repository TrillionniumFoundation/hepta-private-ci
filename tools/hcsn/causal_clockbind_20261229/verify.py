"""Reproduce the two exact test-only patches in a private throwaway tree."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import tempfile

from build import HERE, FILE, code, before, patch


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    origin = HERE.with_name("causal_reopen_20261229")/"causal_reopen.rs"
    timed = HERE.with_name("causal_timed_20261229")/"sample.patch"
    bind = HERE/"clockbind.patch"
    check(sha(origin.read_bytes()) == "8927633fd08daf796516fcac2949b8e74b45a05ec9c078e1f251a07b7f050932",
          "original")
    check(sha(timed.read_bytes()) == "b0a3357a4d0cf6e18a5b7981f16bca0200316ecea55cc15490af121d69f9bced",
          "timed patch")
    check(bind.read_bytes() == patch.encode(), "local delta")
    expected = "6a3ee6df93b5293d897621fa69da257f891638915a51327b8a1000f50e74a442"
    check(sha(code.encode()) == expected, "generated code")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        path = Path(tmp)/FILE
        path.parent.mkdir(parents=True)
        path.write_bytes(origin.read_bytes())
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(HERE)}
        for change, target in ((timed, before), (bind, code)):
            for options in (["--check"], []):
                subprocess.run(["git", "apply", *options, str(change)], cwd=tmp, env=env,
                               check=True, timeout=15)
            check(path.read_bytes() == target.encode(), change.name)
        subprocess.run(["git", "apply", "-R", str(bind)], cwd=tmp, env=env, check=True, timeout=15)
        check(path.read_bytes() == before.encode(), "reverse")
    print(json.dumps(dict(
        registered_base_sha256=sha(origin.read_bytes()), timed_source_sha256=sha(before.encode()),
        bound_source_sha256=expected, bound_source_bytes=len(code.encode()),
        files={n:sha((HERE/n).read_bytes()) for n in ("build.py", "clockbind.patch", "verify.py")},
        forward_patch_checks=2, reverse_patch_checks=1, rust_executed_by_this_verifier=False,
        expected_only=dict(interrupted_children=32, clock_matrices=24,
                           self_consistent_invalid_cases=24*17, extra_guard_cases=24*2,
                           retained_pending_without_dispatch=8, recovered_with_host_samples=8),
        live_worker_calls=0, independent_clock_authority=False, authority="DENY_ALL",
    ), indent=2))


if __name__ == "__main__":
    main()
