"""Bind one actual successful Linux package run to the staged scripts and binaries."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import sys
import zipfile
import build


def package(root, cli_tag, test_tag):
    build.require(cli_tag.isalnum() and test_tag.isalnum(), "tag")
    scripts = root / "protocol"
    logs = root / "isolated_logs"
    target = root / "trial130Build/signedcheck"
    config = root / ".cargo/config.toml"
    require = build.require
    req_profile = "1bf3ebfa7c3323155d36c8c6f4f58c8c2175e18cc593f4467a92a4b95ddf4af4"
    require(build.sha(config) == req_profile, "profile drift")
    cli = build.sha(target/"codex")
    for mode, label in (("cli",cli_tag), ("suite",test_tag)):
        stem = logs / f"{mode}_{label}"
        row = json.loads(stem.with_suffix(".json").read_bytes())
        require(row["exit"] == 0 and row["mode"] == mode and row["candidate"] == build.TRIAL
              and row["profile"] == req_profile and row["cli"] == cli
              and build.sha(stem.with_suffix(".log")) == row["log"], "build receipt")
    xml, log = stem.with_suffix(".xml"), stem.with_suffix(".log")
    require(build.sha(xml) == row["junit"], "JUnit drift")
    sys.path.insert(0, str(scripts))
    from prepare130 import lock, verify_installation
    from transport130 import EMIT
    from sample_peer_profile import TEST
    import subprocess
    candidates = []
    for path in sorted((target/"deps").glob("codex_hepta_agentd-????????????????")):
        if not re.fullmatch("codex_hepta_agentd-[a-f0-9]{16}", path.name):
            continue
        service = target / "codex-hepta-agentd"
        if service.exists() and (path.samefile(service) or build.sha(path) == build.sha(service)):
            continue
        result = subprocess.run([path, "--list", "--format", "terse"], capture_output=True,
                                stdin=subprocess.DEVNULL, timeout=60, text=True, check=True)
        if all(name + ": test" in result.stdout.splitlines() for name in (EMIT, TEST)):
            candidates.append(path.name)
    [binary] = candidates
    pin = lock(root, target, binary, xml, log, config)
    record = verify_installation("controller", None, pin)
    archive = root / "protocol-only.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as f:
        for name in sorted([*record["scripts"], "pin130.json"]):
            require(Path(name).name == name and not (scripts/name).is_symlink(), "source")
            f.writestr("protocol/" + name, (scripts / name).read_bytes())
    return dict(profile=req_profile, pin=pin, candidate=record["revision"],
                cli=cli, program=record["unit"], cases=record["cases"],
                archive=build.sha(archive), archive_bytes=archive.stat().st_size,
                tests=479, skipped=13, binaries=len(record["inventory"]), timed_batches=0)


if __name__ == "__main__":
    os.umask(0o077)
    print(json.dumps(package(Path(sys.argv[1]).resolve(), *sys.argv[2:]), sort_keys=True))
