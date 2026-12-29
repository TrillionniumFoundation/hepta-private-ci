"""Local-only build helper for a restored tree. No launch, download or SSH."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

PUBLIC = "ab87d5f02570dba8c1ce3901ff7e3648a93699dc"
TRIAL = "2dc22900727997967d89dcae010c09b70a6dfd0b"
BASE_CONFIG = "8364f355b9f7065cfa78a617029eeac9523e5fc5a462b91e898613645b3a892a"
# SIGNED_RUN.md, blob 9d46527897fa83e656f575ae39a5e1b38d91bd2d, line 23.
PROFILE = b"""
[profile.signedcheck]
inherits = "dev"
opt-level = 2
debug = 0
debug-assertions = true
overflow-checks = true
incremental = false
codegen-units = 16
"""
EXPECTED = {
    "justfile": "74f869224eba12fc4212b043428e7f5b35b551d26f5b06161c25d8aca525f124",
    "scripts/just-shell.py": "444d6b328d44abf6453b77b6acce2a0c881fc162ff30b20f352c85067797fbe9",
    "scripts/run-nextest.py": "45c4e35d1ff24840d9e1e05331af0b89475bfe1aec3231afc56fecb8cea66127",
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def go(root, mode, tag):
    require(tag.isalnum() and len(tag) <= 24, "tag")
    env = {k:v for k,v in os.environ.items() if not k.startswith(
        ("HEPTA_", "GIT_", "CARGO_PROFILE_", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
         "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "NEXTEST_", "RUST_TEST_"))}
    target = root / "trial130Build"
    env.update(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="1",
               GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               RUSTUP_AUTO_INSTALL="0", RUSTUP_SKIP_UPDATE_CHECK="1", RUSTUP_TOOLCHAIN="1.96.0",
               CARGO_TERM_COLOR="never", RAYON_NUM_THREADS="1", OMP_NUM_THREADS="1")
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], env=env, text=True).strip()
    def check():
        require(git("rev-parse", "refs/isolated/public-tree") == PUBLIC, "public")
        require(git("write-tree", "--prefix=codex-rs/") == TRIAL, "trial")
        require(not git("diff", "--name-only", "--", "codex-rs"), "drift")
        for name, value in EXPECTED.items():
            require(sha(root / name) == value, name)
    check()
    config = root / ".cargo/config.toml"
    data = config.read_bytes()
    if data.endswith(PROFILE):
        require(hashlib.sha256(data[:-len(PROFILE)]).hexdigest() == BASE_CONFIG, "config drift")
    else:
        require(sha(config) == BASE_CONFIG and not config.is_symlink(), "unexpected config")
        with config.open("ab") as f:
            f.write(PROFILE)
            f.flush()
            os.fsync(f.fileno())
    state = dict(profile=sha(config), mode=mode, candidate=TRIAL, package_gate=False)
    logs = root / "isolated_logs"
    logs.mkdir(exist_ok=True)
    cli = target / "signedcheck/codex"
    if mode == "profile":
        return state
    elif mode == "cli":
        command = ["cargo", "build", "--profile", "signedcheck", "--locked", "--offline",
                   "-p", "codex-cli", "--bin", "codex"]
    elif mode == "suite":
        require(cli.is_file(), "no CLI")
        state["cli"] = sha(cli)
        env.update(HEPTA_COGNITIVE_TEST_CODEX_EXE=str(cli), TMPDIR="/dev/shm")
        command = ["just", "test", "-p", "codex-hepta-agentd", "--cargo-profile",
                   "signedcheck", "--locked", "--offline", "--test-threads", "4", "--retries", "0"]
    else:
        raise ValueError("profile, cli or suite")
    log = logs / (mode + "_" + tag + ".log")
    candidates = (root / "codex-rs/target/nextest/local/junit.xml",
                  target / "nextest/local/junit.xml")
    old_xml = {}
    if mode == "suite":
        for i, p in enumerate(candidates):
            require(p.resolve() == p, "JUnit path")
            if p.exists():
                old_xml[p] = sha(p)
                with (logs / f"before_{tag}_{i}.xml").open("xb") as fp:
                    fp.write(p.read_bytes())
    start = time.monotonic_ns()
    with log.open("xb") as f:
        result = subprocess.run(command, cwd=root / "codex-rs", env=env, stdin=subprocess.DEVNULL,
                                stdout=f, stderr=subprocess.STDOUT)
        f.flush()
        os.fsync(f.fileno())
    state.update(elapsed_ns=time.monotonic_ns()-start, exit=result.returncode, log=sha(log))
    check()
    if result.returncode == 0:
        if mode == "suite":
            require(sha(cli) == state["cli"], "CLI drift")
            fresh = [p for p in candidates if p.resolve() == p and p.is_file()
                     and sha(p) != old_xml.get(p)]
            require(len(fresh) == 1, "missing or ambiguous fresh JUnit")
            xml = fresh[0]
            state["junit_relative"] = str(xml.relative_to(root))
            state["before_junit"] = {str(p.relative_to(root)):h for p,h in old_xml.items()}
            copy = logs / ("suite_" + tag + ".xml")
            with copy.open("xb") as f:
                f.write(xml.read_bytes())
            state["junit"] = sha(copy)
        state["cli"] = sha(cli)
    with log.with_suffix(".json").open("x") as f:
        json.dump(state, f, sort_keys=True)
    return state


if __name__ == "__main__":
    os.umask(0o077)
    result = go(Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3] if len(sys.argv)>3 else "a")
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(result.get("exit", 0))
