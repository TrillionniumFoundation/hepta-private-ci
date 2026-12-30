"""Admission-only regression for the normal cross-root module-cache case."""
from pathlib import Path
import sys

from ..hia_renewal import native_renewal as native
from .evidence import bounded
from .model_checks import observe, need


def run(model, meter, evidence, repo):
    root = Path(repo).resolve()
    replica = evidence.root / "private" / "alternate_root"
    source = Path("tools/hcsn/direct_stem_20261227/upstream")
    files = []
    for name in ("config.py", "model.py"):
        raw = bounded(root / source / name)
        files.append(evidence.put(str(Path("private/alternate_root") / source / name), raw))
    need(sys.getprofile() is None, "source admission profiler must be unclaimed")
    traces = []
    watched = {
        native.admit_upstream_import.__code__: "admit_upstream_import",
        native.NativeRenewal.__init__.__code__: "NativeRenewal.__init__",
        native.NativeRenewal.step.__code__: "NativeRenewal.step",
    }

    def trace(frame, event, _argument):
        if event == "call" and frame.f_code in watched:
            traces.append(watched[frame.f_code])

    before = observe(model, meter, evidence)
    evidence.live["source_admission_traces"] = traces
    try:
        sys.setprofile(trace)
        imported, model_sha, sources = native.admit_upstream_import(
            root, native.CURRENT_SOURCE_PROFILE)
        need(Path(imported.__file__).resolve() == root / source / "model.py",
             "admitted actual model path")
        positive = observe(model, meter, evidence)
        need(before == positive, "source admission must not evaluate a model")
        paths_before = list(sys.path)
        modules_before = {name: id(value) for name, value in sys.modules.items()
                          if name == "tools" or name.startswith("tools.")}
        error = None
        try:
            native.admit_upstream_import(replica, native.CURRENT_SOURCE_PROFILE)
        except native.QualificationError as caught:
            error = caught
        after = observe(model, meter, evidence)
        modules_after = {name: id(value) for name, value in sys.modules.items()
                         if name == "tools" or name.startswith("tools.")}
        rejected = (error is not None and
                    "cached parent package does not belong to source root:" in str(error) and
                    positive == after and paths_before == sys.path and
                    modules_before == modules_after)
        row = dict(name="same_profile_files_different_cached_package_root",
                   replica_files=files, before=positive, after=after,
                   exception=None if error is None else str(error),
                   sys_path_unchanged=paths_before == sys.path,
                   cached_modules_unchanged=modules_before == modules_after, passed=rejected)
        evidence.event("import_root_rejection", row)
        need(rejected, "normal cross-root admission must reject before FFI")
        need(traces == ["admit_upstream_import", "admit_upstream_import"],
             "admission-only native Python entrypoint trace")
        result = dict(passed=True, actual_model_path=str(Path(imported.__file__).resolve()),
                      model_sha256=model_sha, source_hashes=sources,
                      positive_admissions=1, expected_rejections=1, rejection=row,
                      entrypoint_trace=list(traces), native_constructor_or_step_entries=sum(name.startswith("NativeRenewal.")
                                                            for name in traces),
                      graph_forwards_added=after["meter"]["totals"]["root_entries"] -
                                           before["meter"]["totals"]["root_entries"],
                      scope="No HIA native object, artifact library, workload or numerical comparison is loaded.")
        evidence.event("source_admission_complete", result)
        return result
    finally:
        sys.setprofile(None)
