"""SOURCE_ONLY Root-admitted Actions adapter for controls24, never model152."""
import argparse
import os
from pathlib import Path
import platform
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_common import create_json, directory, loads, need, pin, read_exact

REPO = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
PREFIX = "research/pft_stable_transport_20261230_9712"
NAMESPACE = "pft971240-held24-actions-v1"
SETUP = {"action": "actions/setup-python@bb5e5575e12eb054fcabfc659449102a2e4d0c9d",
         "python": "3.13.18", "architecture": "x64",
         "mirror": "https://raw.githubusercontent.com/actions/python-versions/955bee08215d4a64ebeed41119915bb55c1af231"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--admission", required=True)
    p.add_argument("--admission-sha256", required=True)
    p.add_argument("--freeze-sha256", required=True)
    a = p.parse_args()
    need(sys.platform == "linux" and sys.implementation.name == "cpython" and
         platform.machine() == "x86_64" and platform.python_version() == "3.13.18",
         "EXACT_ACTIONS_RUNTIME")
    need(os.environ["GITHUB_REPOSITORY"] == REPO and os.environ["GITHUB_REF"] == REF and
         os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_RUN_ATTEMPT"] == "1",
         "ONE_PUSH_SCOPE")
    root = Path(__file__).resolve().parent.parent
    raw = read_exact(Path(a.admission).resolve(strict=True), cap=65536)
    need(pin(raw)["sha256"] == a.admission_sha256, "ROOT_ADMISSION_SHA")
    admission = loads(raw)
    need(admission["root_admitted"] is True and admission["controls24_authorized"] is True and
         admission["model152_authorized"] is False and admission["namespace"] == NAMESPACE and
         admission["repository"] == REPO and admission["ref"] == REF and admission["setup_python"] == SETUP,
         "ROOT_CONTROLS_ONLY_ADMISSION")
    event = loads(read_exact(Path(os.environ["GITHUB_EVENT_PATH"]).resolve(strict=True), cap=1 << 20))
    need(event["before"] == admission["expected_before"] and
         event["after"] == os.environ["GITHUB_SHA"] and event["deleted"] is False,
         "FRESH_ROOT_PUBLICATION")
    frozen_raw = read_exact(root / "CONTROLS_ACTIONS_FREEZE_V1.json", cap=65536)
    need(pin(frozen_raw)["sha256"] == a.freeze_sha256 == admission["actions_freeze_sha256"],
         "ACTIONS_FREEZE")
    for rel, expected in loads(frozen_raw)["files"].items():
        need(not Path(rel).is_absolute() and ".." not in Path(rel).parts, "SOURCE_PATH")
        read_exact(root / rel, expected)
    base = directory(Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True))
    need(root == base / PREFIX / "runtime_weight_held_acceptance_v1", "CHECKOUT_SOURCE_LOCATION")
    held = directory(base / PREFIX / "runtime_weight_held_generation_v1")
    temp = directory(Path(os.environ["RUNNER_TEMP"]).resolve(strict=True))
    run_id = os.environ["GITHUB_RUN_ID"]
    need(run_id.isascii() and run_id.isdecimal() and len(run_id) <= 20, "RUN_ID")
    output = temp / (NAMESPACE + "-" + run_id)
    output.mkdir(mode=0o700, exist_ok=False)
    exe = Path(sys.executable).resolve(strict=True)
    exe_pin = pin(read_exact(exe, system=True))
    template = loads(read_exact(root / "CONTROLS_ADMISSION_TEMPLATE.json", cap=65536))
    need(template["authorized"] is False and template["mode"] == "controls24", "UNEXECUTED_TEMPLATE")
    resolved = {**template, "authorized": True, "held_root": str(held),
                "output_root": str(output / "actual"), "python": str(exe), "python_pin": exe_pin}
    create_json(output / "ROOT_ACTIONS_BINDING.json", {"root_admission": pin(raw),
        "event": {"before": event["before"], "after": event["after"]},
        "run_id": run_id, "run_attempt": 1, "python": exe_pin,
        "setup_source": admission["setup_python"], "model152_authorized": False,
        "raw_exec_environment_secrets_retained": False}, 65536)
    cp = output / "CONTROLS_ADMISSION.json"
    create_json(cp, resolved, 65536)
    owner = root / "source/control_owner_once.py"
    os.execv(str(exe), [str(exe), "-I", "-B", "-S", str(owner), "--admission", str(cp)])


if __name__ == "__main__":
    main()
