"""Verify a research snapshot locally. No checkout mutation or remote calls."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

if __package__:
    from . import VERIFY_TREES, verify_live, check_results
else:
    import VERIFY_TREES, verify_live, check_results

HERE = Path(__file__).resolve().parent
PINNED = {
    "PEN_REPAIR_FROZEN.sha256": "7f2fbe7b8f34020219438d47c98571c57e253d0a95512c624ced6eddb3ad2734",
    "INTERRUPT_FROZEN.sha256": "2aedd0fa8aa7e61e83bc5716c4a6cd5a29643366c54aad0bbb5fe0a12c708195",
    "vowel_frozen.sha256": "c34e7b7007cf026af0423878cf62496aeb2635b33c2e121b5b6041ff6db772dc",
    "ANDROID_FROZEN.sha256": "0cca1bede86adea8b49c32a0c977ea2c018ef62a34bd82740e431904e5afbc85",
    "BYTE_LAW_FROZEN.sha256": "78124c783e24edb8e9e672ff54110bfad7353f608797be2d2312f38a17dd46e0",
    "BYTE_POLE_FROZEN.sha256": "9b9357f6ce0318c8642e2f42a8e98f576565730e32e67a9a37d35ad0ad26fecc",
    "EDIT_FROZEN.sha256": "b4b42e86668172775072153ce32461c5de17c6c4f8309fc7b323dc231d8e2748",
    "FROZEN.sha256": "46aa8b1111c1c36ccb614dd93d73e8c94f79ab8ae39b28e1af6a85e22fdbd364",
    "LANGUAGE_FROZEN.sha256": "c534423cb7942bd5ff79a29e2da0c4441c9b051b7c349d55ffcd877e3ee4a233",
    "LANGUAGE_HOLDOUT.sha256": "3b1f94a39b032b045d7016b1eba7c88240bf3b2ee7181559fff7d978516e1a96",
    "LIVE_FROZEN.sha256": "a238309bfe6fdb23500755950538f09b5384fd278b878b3534b01039445b66a7",
    "ORGAN_FROZEN.sha256": "ba20260c2ec7a09f9dc749f8997faa345d6251a671b041cfe403679f355c01a1",
    "PEN_MOTION_FROZEN.sha256": "67a18593e470372b4d9dccb6c5075785b8c536a8fa1577cad406bf1fba2e228e",
    "PEN_MOTION_V2_FROZEN.sha256": "29a10f300bc4f2b6ee14a9e7f4718f4b4e244d58a27bbfddaec95c718d345773",
    "PIXEL_FROZEN.sha256": "8c07f6359faa05b27e6781ed25259e5a9d3fb8541bb4c30ac79ddf356f75a2e1",
    "PRACTICE_FROZEN.sha256": "9e286425a9c973f8d631d7882a536f3e0e1dbd5a30a4a24f8fcfd0efa0722cad",
    "REPAIR_FROZEN.sha256": "f05aa4389b0085a4ee1c059424f50048292222ddc2272e474a6130462bdc7b84",
    "SPATIAL_FROZEN.sha256": "1ef35df3b7b84acabb1eb121516df0f650953aec723934b06cddbcafceedd664",
    "SPATIAL_HOLDOUT.sha256": "5520bf7c02e4f91aa2577b23738d47338c2f067e878852c8d0afb9c45fbf4e19",
    "action_fields.sha256": "28f87d888cd8569ea0285a1d990033c2145081ec809e425ada67f246d9bb969a",
    "hia-vm-sources.sha256": "36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48",
    "hia_v11_sources.sha256": "110f993f33aafa85cc1108ee44204253820cf668ed65288ff9e7857d5607054f",
    "mw.sha256": "ade06daacc853438fe310a4bf7a8fa5d113ffc7e57405908fd2579be2b310077",
    "pen_frozen.sha256": "3e4024d7eab3c6e6ae79c7f5860686276f85c5ca9d6e4f524add204cbf3df97b",
    "role_audit_sources.sha256": "d38b2b98a3a138254df77d6894f9596c13f66989d1a9762c79a7ca044cb0bfb8",
    "utter_frozen.sha256": "daf047f130829e837a0009bdc979649ceb773c6b17b2e862b69d3c60060752ed",
    "voice_frozen.sha256": "5c917c5badd61f4b659af8a7431c9c6c3b8bced6e4b48f467c280b76603decc9"
}
EXTERNAL = {"hia-vm-sources.sha256":"vm", "hia_v11_sources.sha256":"v11",
            "role_audit_sources.sha256":"roles", "mw.sha256":"miniwob"}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_manifest(path, root):
    names = set()
    for row in path.read_text(encoding="utf8").splitlines():
        expected, name = row.split()
        require(name not in names and re.fullmatch("[0-9a-f]{64}", expected), str(path))
        names.add(name)
        if root == HERE and name.startswith("parent/") and Path(name).parent == Path("parent"):
            actual = root/Path(name).name
        elif name == "theta_memory/memory.py" and root == HERE:
            actual = HERE.parent/"theta_memory_20261229"/"memory.py"
        elif root == HERE and name in {"../programmed_stem_20261230/stem.py",
                                         "../programmed_stem_20261230/hia_theta.py"}:
            actual = root/name
        else:
            actual = (root/name).resolve()
            require(actual.is_relative_to(root.resolve()), "outside source root")
        require(digest(actual) == expected, f"changed {name} from {path.name}")
    require(names, "empty manifest")
    return len(names)


def load(name):
    return json.loads((HERE/name).read_bytes())


def verify_counts():
    a, o = load("android_results.json"), load("organ_results.json")
    require(a["freeze"] == PINNED["ANDROID_FROZEN.sha256"], "android snapshot")
    require(o["freeze"] == PINNED["ORGAN_FROZEN.sha256"], "organ snapshot")
    require(a["device_actions"] == o["external_actions"] == 0, "external effect")
    for key in ("steps", "tasks"):
        require(a["total"][key] == sum(s["counts"][key] for s in a["summaries"]), key)
    require(a["output_sha"]["compact"] == a["output_sha"]["direct"], "direct output")
    for arm, r in a["arms"].items():
        require(r["steps"] == a["total"]["steps"] == r["joint"]+r["wrong_proposal"]+r["abstain"], arm)
        for key in ("steps", "joint", "joint10", "abstain", "wrong_proposal", "verb"):
            require(r[key] == sum(s[arm][key] for s in a["by_type"].values()), arm+"."+key)
        if arm != "compact":
            for table, field in (("paired_steps", "joint"), ("paired_tasks", "perfect")):
                pair = a[table][arm]
                require(pair["compact_only"]-pair["other_only"] ==
                        a["arms"]["compact"][field]-r[field], table)
    for arm, report in o["paired"].items():
        r = report["overall"]
        keys = ("correct", "wrong", "no_click")
        require(sum(r[k] for k in keys) == o["events"] and r["mismatch_plan"] == 0, arm)
        require(r["correct"]/(r["correct"]+r["wrong"]) == report["accuracy_on_click"], arm)
        for k in keys:
            require(r[k] == sum(v.get(k, 0) for v in report["by_true"]) ==
                    sum(v.get(k, 0) for v in report["by_sound"].values()), arm+"."+k)


def verify(roots):
    require(sys.flags.optimize == 0, "source verifiers require assertions")
    for name, expected in PINNED.items():
        require(digest(HERE/name) == expected, "manifest changed "+name)
    counts = {}
    skipped = []
    for path in sorted(HERE.glob("*.sha256")):
        source = EXTERNAL.get(path.name)
        if source and not roots.get(source):
            skipped.append(path.name)
            continue
        counts[path.name] = verify_manifest(path, roots[source] if source else HERE)
    VERIFY_TREES.verify()
    require(check_results.verify() == load("checked.json"), "web summaries")
    verify_live.verify()
    verify_counts()
    for link in re.findall(r"\]\(([^)]+)\)", (HERE/"README.md").read_text(encoding="utf8")):
        if not link.startswith(("http://", "https://", "#")):
            require((HERE/link.split("#")[0]).is_file(), "bad link "+link)
    return dict(pinned_manifests=len(PINNED), checked_manifests=len(counts),
                checked_entries=sum(counts.values()), external_entries_skipped=skipped,
                new_manifests=sorted(set(counts)-set(PINNED)))


if __name__ == "__main__":
    parser = ArgumentParser()
    for name in EXTERNAL.values():
        parser.add_argument("--"+name, type=Path)
    print(json.dumps(verify(vars(parser.parse_args())), indent=2, sort_keys=True))
