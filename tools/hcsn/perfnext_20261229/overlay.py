"""Build an independent two-file overlay, only in a new destination."""
from pathlib import Path
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "perf130_20261229"
COMMIT = "codex-rs/hepta-agentd/src/objective_published_commit_tests.rs"
PINS = {
    "peer130.py": "58f1bc3ff046534a35922ff49f94b614fbc081752a96bf1227ef96de4de7d8c1",
    "prepare130.py": "a7c114480d0d110c81ba86bc4c494be00f6c5f0093c0e9332a27737538926871",
    "review130.py": "05193d00f324b76161ad2bd54dad49fd50d1a9e03771d60761fa0544ab2875e9",
    "history.py": "c1f159dbed9bcf6353f793c31a01a339a13cb255bef8197806d29ac8bcfe61d8",
}


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("source drift")
    return text.replace(old, new)


def owner(source):
    old = """#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_terminal_scored_sample_survives_restart() {
    if !terminal::inspect_child() {
        for data in sample::Sample::inputs() {"""
    change = """#[test]
fn published_terminal_scored_sample_survives_restart() {
    // The child only performs synchronous ledger and file recovery.
    if !terminal::inspect_child() {
        tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .unwrap()
            .block_on(scored_sample_owner());
    }
}

async fn scored_sample_owner() {
        for data in sample::Sample::inputs() {"""
    result = once(source, old, change)
    first = result.index("        for data in sample::Sample::inputs() {")
    last = result.index('\n    }\n}\n\n#[tokio::test', first)
    block = result[first:last]
    body = "\n".join(line[4:] if line.startswith("    ") else line for line in block.splitlines())
    return result[:first] + body + result[last + len("\n    }"):]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(root, dest, base):
    for path, pin in PINS.items():
        if sha(base / path) != pin:
            raise ValueError("previous code drift: " + path)
    sys.path.insert(0, str(base))
    from history import HELPER, raw
    from prepare130 import stage as original_stage
    commit = owner(raw(root, COMMIT).decode())
    original_stage(root, dest)
    (dest / COMMIT).write_text(commit)
    package = dest / "package"
    (package / "meter.py").write_bytes((HERE / "meter.py").read_bytes())
    src = package / "peer130.py"
    peer = once(src.read_text(), "import reg72_peer as original",
                "import reg72_peer as original\nimport meter\noriginal.inspect = meter.inspect")
    peer = once(peer, "            self.transport = ", "            self.pre = meter.snapshot()\n            self.transport = ")
    peer = once(peer, "        return packet", "            self.post = meter.snapshot()\n        return packet")
    peer = once(peer, "        with ExitStack()", "        begin = meter.snapshot()\n        peer.phases = {}\n        with ExitStack()")
    peer = once(peer, "        details = dict(arm=mode, pin=pin, before_B=peer.before_b, template=peer.transport)",
                """        readings = [begin, peer.pre, peer.post, meter.snapshot()]
        process = dict(readings=readings, phases=peer.phases, hz=os.sysconf("SC_CLK_TCK"))
        details = dict(arm=mode, pin=pin, before_B=peer.before_b, template=peer.transport,
                       process=process)""")
    src.write_text(peer)

    src = package / "review130.py"
    check_src = once(src.read_text(), "import sys\n", "import sys\nimport meter\n")
    check_src = once(check_src, '    scorer = status["scorer"]', '''    scorer = status["scorer"]
    ticks = sum(sum(map(int, line.split()[2:])) for body in logs for line in body.splitlines()
                if line.startswith(b"ACCOUNT recovered "))
    accounting = meter.verify(charge["process"], lanes, mode, ticks, 100,
                              post["usage_usec"] - pre["usage_usec"])''')
    check_src = once(check_src, "                log_hashes=", "                **accounting, log_hashes=")
    src.write_text(check_src)

    src = package / "prepare130.py"
    driver = once(src.read_text(), '    check(git("diff", "--name-only", PINS["commit"], "HEAD", "--", "codex-rs") == HELPER,',
                  f'''    changed = {COMMIT!r}
    check(sha(tree / changed) == "{sha(dest / COMMIT)}", "cold-read overlay")
    check(git("diff", "--name-only", PINS["commit"], "HEAD", "--", "codex-rs").splitlines()
          == sorted([HELPER, changed]),''')
    # Prevent the installed two-file package from generating a different one-file tree.
    driver = once(driver, '    if sys.argv[1] == "stage":',
                  '    if sys.argv[1] == "stage":\n        raise SystemExit("use the standalone overlay generator")')
    src.write_text(driver)
    return {x.relative_to(dest).as_posix():sha(x) for x in sorted(dest.rglob("*")) if x.is_file()}


if __name__ == "__main__":
    print(json.dumps(stage(Path(sys.argv[1]), Path(sys.argv[2]),
                           Path(sys.argv[3]) if len(sys.argv) > 3 else OLD),
                     indent=2, sort_keys=True))
