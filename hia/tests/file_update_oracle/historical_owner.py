"""Compile complete historical owners against their own actual Cargo graph."""
import re
from pathlib import Path

from . import cargo, identity


def build(rustc, original_source, producer, graph, driver, environment, commands,
          output, *, suite, serde=None):
    """Observe a full original crate with its own complete dependency artifacts."""
    if suite not in {"file_update", "effects"}:
        raise RuntimeError("unknown complete-original public observer suite")
    output.mkdir()
    child = environment.copy()
    child["CARGO_MANIFEST_DIR"] = str(original_source / identity.CRATE)
    source = original_source / identity.CRATE / "src/lib.rs"
    flags = cargo.flags(rustc, graph, original=True)
    library = output / "libcodex_apply_patch_historical.rlib"
    commands.run("historical-complete-library", flags + ["--crate-name", "codex_apply_patch_historical",
        "--crate-type", "rlib", source, "-o", library], cwd=producer, env=child)
    tests = output / "historical-complete-tests"
    commands.run("historical-complete-test-binary", flags + ["--crate-name", "codex_apply_patch_historical_tests",
        "--test", source, "-o", tests], cwd=producer, env=child)
    listing = commands.run("historical-original-test-inventory", [tests, "--list"],
                           cwd=producer, env=child).read_text()
    if suite == "file_update":
        expected = cargo.ORIGINAL_TESTS
        prefix = "file_update::tests::"
    else:
        from patch_effects_oracle.admission import ORIGINAL_TESTS
        expected = {"tests::" + name for name in ORIGINAL_TESTS}
        prefix = "tests::"
    actual = {line.removesuffix(": test") for line in listing.splitlines()
              if line.startswith(prefix) and line.endswith(": test")}
    if actual != expected:
        raise RuntimeError("the complete historical original test inventory changed")
    for index, name in enumerate(sorted(expected)):
        result = commands.run("historical-original-test-" + str(index),
            [tests, "--exact", name, "--nocapture", "--test-threads=1"],
            cwd=producer, env=child).read_text()
        if "test result: ok. 1 passed; 0 failed; 0 ignored;" not in result or "test " + name + " ... ok" not in result:
            raise RuntimeError("an unchanged historical original test did not pass: " + name)
    binary = output / "historical-public-observer"
    extra = ["--extern", "codex_apply_patch=" + str(library)]
    if suite == "effects":
        if serde is None:
            raise RuntimeError("historical effects require their actual shared Serde identity")
        extra += ["--extern", "serde_json=" + serde["library"]["path"]]
    commands.run("historical-public-observer", flags + extra + ["--crate-name", "historical_public_observer",
        driver, "-o", binary], cwd=producer / "codex-rs", env=child)
    symbols = commands.run("historical-public-symbols", ["nm", "--defined-only", binary],
                           cwd=producer, env=child).read_text()
    if re.search(r"\b[Tt] codex_hia_[A-Za-z_0-9]+$", symbols, re.MULTILINE):
        raise RuntimeError("the historical Rust observer unexpectedly links a HIA owner")
    receipt = {"original_source": {"path": str(source), "sha256": identity.sha(source)},
               "driver": {"path": str(driver), "sha256": identity.sha(driver)},
               "library": {"path": str(library), "sha256": identity.sha(library)},
               "tests_binary": {"path": str(tests), "sha256": identity.sha(tests)},
               "binary": {"path": str(binary), "sha256": identity.sha(binary)},
               "original_tests": {"names": sorted(expected), "passed": len(expected), "skipped": 0},
               "native_symbols_present": False, "mixed_current_dependencies": False}
    return binary, receipt


def recheck(receipt):
    for name in ("original_source", "driver", "library", "tests_binary", "binary"):
        row = receipt[name]
        if identity.sha(Path(row["path"])) != row["sha256"]:
            raise RuntimeError("a historical original owner input or artifact changed: " + name)
