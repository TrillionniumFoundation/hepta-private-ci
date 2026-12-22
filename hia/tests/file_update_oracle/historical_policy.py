"""Observe two historical Cargo arithmetic profiles with unchanged compiler argv."""
import json
from pathlib import Path
import types

from . import identity


PINS = {
    "hia/similar_policy.py": "ecf924330252841411abde51b138cbfc28b281d72d73337378a3ae4c5501a84c",
    "hia/similar-source.json": "7fceb120e1cefbf4de7677fbc15dfe65ce845c23fb23b64eb73fede8afb8999f",
    "hia/unified_policy_ci.py": "a6847dc71d0b98bb37a89d9fad2b0c1fe864d31ca4b353603610c0981106cb5c",
}
WRAPPING = ("[profile.dev.package.similar]\noverflow-checks=false\n"
            "[profile.dev.package.codex-apply-patch]\noverflow-checks=false\n")


def require(value, message):
    if not value:
        raise RuntimeError("historical policy: " + message)


def load_helper(producer):
    for relative, expected in PINS.items():
        require(identity.sha(producer / relative) == expected, "pinned policy input changed: " + relative)
    path = producer / "hia/similar_policy.py"
    helper = types.ModuleType("historical_actual_codegen_probe")
    helper.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), helper.__dict__)
    helper.catalog()
    return helper


def prepare(producer, output, mode):
    require(type(mode) is int and mode in (0, 1), "only checked/checked and wrapping/wrapping are qualified")
    helper = load_helper(producer)
    inputs = [helper.binding(producer / relative) for relative in sorted(PINS)]
    profile = None
    if mode == 1:
        path = output / "wrapping.toml"
        with path.open("x") as stream:
            stream.write(WRAPPING)
        profile = helper.binding(path)
        inputs.append(profile)
    return {"mode": mode, "inputs": inputs, "profile": profile}


def qualify(producer, rustc, graph, packages, observed, output, prepared):
    helper = load_helper(producer)
    mode = prepared["mode"]
    for item in prepared["inputs"]:
        helper.verify_binding(item)
    invocation = observed["owner_library_invocation"]
    owner_argv = invocation["argv"]
    selected = invocation["extern_inputs"]["similar"]
    similar_unit = graph["direct"]["similar"]["unit"]
    package = packages[similar_unit["package_id"]]
    require(package["name"] == "similar" and package["version"] == "2.7.0",
            "old lock did not select the pinned similar package")
    require(selected["package_id"] == package["id"], "actual owner selected another similar package")
    source_root = Path(package["manifest_path"]).resolve(strict=True).parent
    sources = helper.source_inputs(source_root)
    helper.verify_binding({key: observed["all_observations"][key] for key in ("path", "bytes", "sha256")})
    observations = [json.loads(line) for line in Path(observed["all_observations"]["path"]).read_text().splitlines()]
    candidates = [row for row in observations
                  if helper.option_values(row["argv"], "--crate-name") == ["similar"]
                  and helper.option_values(row["argv"], "--crate-type") == ["lib"]
                  and "--test" not in row["argv"]]
    require(len(candidates) == 1, "expected one actual old similar compiler invocation")
    defining = candidates[0]
    require(Path(defining["compiler"]).resolve(strict=True) == rustc,
            "actual similar used another compiler")
    require(defining["environment"]["CARGO_MANIFEST_DIR"] == str(source_root)
            and defining["environment"]["CARGO_PKG_NAME"] == "similar"
            and defining["environment"]["CARGO_PKG_VERSION"] == "2.7.0",
            "actual similar compiler environment differs")
    require([word for word in defining["argv"] if word.endswith(".rs")] == [str(source_root / "src/lib.rs")],
            "actual similar source entry differs")
    selected_path = Path(selected["selected"]["path"])
    require(helper.option_values(defining["argv"], "--out-dir") == [str(selected_path.parent)]
            and "extra-filename=-" + selected_path.stem.rsplit("-", 1)[1]
            in helper.option_values(defining["argv"], "-C"),
            "actual similar compiler did not name the selected artifact")
    probes = {}
    cfg = {"rustc": str(rustc), "_root": output / "arithmetic-probes"}
    for name, argv in (("similar", defining["argv"]), ("owner", owner_argv)):
        probe, omitted = helper.run_probe(cfg, argv)
        helper.validate_probe(probe)
        flags, expected_omitted = helper.codegen(argv)
        require(flags == probe["effective_codegen"] and omitted == expected_omitted,
                "probe is not bound to the real compiler arguments")
        require(probe["policy"] == ("checked" if mode == 0 else "wrapping"),
                "actual historical Cargo arithmetic policy differs")
        probes[name] = {"actual_argv": argv, "probe": probe, "identity_flags_omitted_from_probe": omitted}
    require(helper.policy_mode(probes["similar"]["probe"]["policy"],
                               probes["owner"]["probe"]["policy"]) == mode,
            "mixed original arithmetic policies are not admitted")
    for name in ("similar", "codex_apply_patch"):
        require(graph["direct"][name]["unit"]["profile"]["overflow_checks"] == (mode == 0),
                "Cargo profile disagrees with actual compiler arithmetic")
    require(helper.source_inputs(source_root) == sources, "actual old similar source changed")
    for item in prepared["inputs"]:
        helper.verify_binding(item)
    return {"schema": "codex.hia.historical-cargo-arithmetic-policy.v1", "passed": True,
            "mode": mode, "configuration": prepared, "similar_sources": sources,
            "actual_similar_invocation": defining, "actual_owner_invocation": invocation,
            "selected_similar": selected, "probes": probes,
            "compiler_flags_rewritten_by_observer": False,
            "native_owner_or_current_dependencies_used": False,
            "public_behavior_qualified": False}


def recheck(producer, receipt):
    require(receipt["passed"] is True and receipt["mode"] in (0, 1), "policy capture is incomplete")
    helper = load_helper(Path(producer))
    for item in receipt["configuration"]["inputs"] + receipt["similar_sources"]:
        helper.verify_binding(item)
    for value in receipt["probes"].values():
        helper.validate_probe(value["probe"])
        flags, omitted = helper.codegen(value["actual_argv"])
        require(flags == value["probe"]["effective_codegen"]
                and omitted == value["identity_flags_omitted_from_probe"],
                "historical compiler/probe arguments changed")
