"""One pure qualification of shared ray interfaces across two complete frozen profile trees."""
import argparse
import ctypes
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--peer-root",type=Path,required=True)
    parser.add_argument("--peer-manifest-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--runtime",type=Path,required=True)
    parser.add_argument("--runtime-sha256",required=True)
    a=parser.parse_args()
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    raw=(a.root/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.manifest_sha256:
        raise ValueError("fixed_actual_source_freeze")
    manifest=json.loads(raw)
    if manifest["schema"]!="hepta.root-law-bias.freeze.v1" or manifest["locations"]["frozen_root"]!=str(a.root):
        raise ValueError("same_physical_source_freeze_for_finite_states")
    def pins(root, manifest):
        if (len(manifest["files"])>192
            or sum(p["bytes"] for p in manifest["files"].values())>8<<20):
            raise ValueError("fixed_ray_source_tree_capacity")
        actual=set(); entries=0
        for directory,dirs,names in os.walk(root,followlinks=False):
            entries+=len(dirs)+len(names)
            if entries>512 or any((Path(directory)/n).is_symlink() for n in dirs+names):
                raise ValueError("bounded_ordinary_ray_source_tree")
            actual.update(str((Path(directory)/n).relative_to(root)) for n in names)
        if actual!=set(manifest["files"])|{"SOURCE_FREEZE.json"}:
            raise ValueError("complete_ray_source_inventory")
        found={}
        for name,pin in manifest["files"].items():
            path=root/name
            if path.resolve(strict=True)!=path or not path.is_file() or path.lstat().st_nlink!=1:
                raise ValueError("canonical_ordinary_boundary_source")
            with path.open("rb") as stream:value=stream.read(pin["bytes"]+1)
            current=dict(bytes=len(value),sha256=hashlib.sha256(value).hexdigest())
            if current!={key:pin[key] for key in ("bytes","sha256")}:
                raise ValueError("complete_boundary_source_bytes")
            found[name]=current
        return found
    before=pins(a.root,manifest)
    peer_raw=(a.peer_root/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(peer_raw).hexdigest()!=a.peer_manifest_sha256:
        raise ValueError("fixed_peer_profile_source_freeze")
    peer_manifest=json.loads(peer_raw)
    if (peer_manifest["schema"]!="hepta.root-law-bias.freeze.v1"
        or peer_manifest["locations"]["frozen_root"]!=str(a.peer_root) or a.root==a.peer_root):
        raise ValueError("separate_actual_profile_trees")
    peer_before=pins(a.peer_root,peer_manifest)
    varying={"RAY_INPUTS.json","RAY_H_STATUS.json","RAY_DISPATCH.json"}
    if (set(before)!=set(peer_before) or not varying<=set(before)
        or {n:p for n,p in before.items() if n not in varying}!=
           {n:p for n,p in peer_before.items() if n not in varying}):
        raise ValueError("all_shared_sources_identical_only_three_profile_inputs_differ")
    sources={}
    for root,freeze,pin,files in ((a.root,manifest,a.manifest_sha256,before),
                                (a.peer_root,peer_manifest,a.peer_manifest_sha256,peer_before)):
        config=json.loads((root/"RAY_INPUTS.json").read_bytes())
        profile=config["coefficient_profile"]
        if (profile not in ("old","sharp_quarter") or profile in sources
            or config["fixed_pairs"]!=[[7103,0],[8207,0],[9301,0]]
            or freeze["locations"]["ray_qualification_output"]!=str(a.output)
            or freeze["locations"]["ray_qualification_cache"]!=str(a.cache)):
            raise ValueError("two_fixed_profiles_one_pure_qualification")
        sources[profile]=dict(root=str(root),source_manifest_sha256=pin,source_files=files)
    if set(sources)!={"old","sharp_quarter"}:
        raise ValueError("both_profiles_required")
    runtime_raw=a.runtime.read_bytes()
    if hashlib.sha256(runtime_raw).hexdigest()!=a.runtime_sha256:
        raise ValueError("fixed_boundary_runtime")
    runtime=json.loads(runtime_raw)
    if runtime["schema"]!="hepta.hard-mac.stdlib-runtime.v1" or runtime["interpreter"]!=str(Path(sys.executable).resolve(strict=True)):
        raise ValueError("fixed_boundary_interpreter")
    def runtime_pins():
        result={}
        for name,pin in runtime["files"].items():
            path=Path(name)
            if not path.is_absolute() or path.resolve(strict=True)!=path or path.lstat().st_nlink!=1:
                raise ValueError("canonical_boundary_runtime_file")
            before_stat=path.stat()
            digest=hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda:stream.read(1<<20),b""):
                    digest.update(block)
            after_stat=path.stat()
            if (before_stat.st_size,before_stat.st_mtime_ns,before_stat.st_ctime_ns)!=(after_stat.st_size,after_stat.st_mtime_ns,after_stat.st_ctime_ns):
                raise ValueError("stable_boundary_runtime_file")
            observed=dict(bytes=after_stat.st_size,sha256=digest.hexdigest())
            if observed!=pin:
                raise ValueError("complete_boundary_runtime_bytes")
            result[name]=observed
        return result
    runtime_before=runtime_pins()
    library=ctypes.CDLL(None)
    library.fegetround.restype=ctypes.c_int
    if library.fegetround()!=0:
        raise ValueError("boundary_FE_TONEAREST")
    if not (__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1
            and sys.pycache_prefix==str(a.cache) and not a.cache.exists() and not a.cache.is_symlink()):
        raise ValueError("fresh_isolated_boundary_cache")
    if not a.output.is_absolute() or a.output.is_relative_to(a.root) or a.cache.parent.resolve(strict=True)!=a.cache.parent:
        raise ValueError("separate_boundary_output_cache")
    a.cache.mkdir()
    a.output.mkdir(exist_ok=False)
    sys.path[:0]=[str(a.root/"source"),str(a.root/"execution"),str(a.root/"qualification"),str(a.root)]
    from ray_interface_cases import execute,CASES
    outcomes=[];failure=None;fixture_work={}
    def checkpoint():
        if time.perf_counter_ns()-wall>=100000000000:
            raise TimeoutError("fixed_ray_interface_qualification_deadline")
    try:
        execute(a.root,checkpoint,outcomes,fixture_work)
        checkpoint()
        if (before!=pins(a.root,manifest) or peer_before!=pins(a.peer_root,peer_manifest)
            or runtime_before!=runtime_pins() or library.fegetround()!=0):
            raise ValueError("complete_state_source_runtime_and_rounding_unchanged")
        if (hashlib.sha256((a.root/"SOURCE_FREEZE.json").read_bytes()).hexdigest()!=a.manifest_sha256
            or hashlib.sha256((a.peer_root/"SOURCE_FREEZE.json").read_bytes()).hexdigest()!=a.peer_manifest_sha256):
            raise ValueError("same_source_freeze_after_states")
        for name,module in sys.modules.items():
            value=getattr(module,"__file__",None)
            if value is not None:
                path=Path(value).resolve(strict=True)
                if not ((path.is_relative_to(a.root) and str(path.relative_to(a.root)) in before)
                        or str(path) in runtime_before):
                    raise ValueError("state_module_in_frozen_closure:"+name)
        if "numpy" in sys.modules or "torch" in sys.modules or any(a.cache.iterdir()):
            raise ValueError("no_scientific_import_or_bytecode_in_state_qualification")
        checkpoint()
    except BaseException as error:
        failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    result=dict(schema="ndu.fixed-training-ray.interface-result.v1",
        passed=failure is None,failure=failure,cases=outcomes,expected_names=list(CASES),
        source_profiles=sources,complete_both_profile_source_closure=failure is None,
        shared_source_exceptions=sorted(varying),
        runtime_identity=dict(bytes=len(runtime_raw),sha256=a.runtime_sha256),runtime_files=runtime_before,
        fixture_work=fixture_work, model_calls=0,reverse_API_calls=0,LP_solves=0,
        synthetic_NPZ_decode_attempts=fixture_work.get("attempts",{}).get("training_decode",0),
        original_inputs_read=0,real_endpoint_calls=0,exp_log_calls=0,
        physical_acceptance_proved=False,fixture_statistics_are_not_actual_model_work=True,
        complete_source_freeze_contains_this_entry=True,expected_new_cases=12,
        old_32_case_qualification_rerun=False,old_external_24_cases_rerun=False,actual_training_archives_opened=0,
        scope="Fixed four-member NPY/NPZ, independent binary32-to-binary64 words, exact H/profile guards and 133/181 inventory; twelve new format cases only.",
        uncovered="Actual training archive, full saved ray provenance, model/forward/five-plus-four gates/parent numerical refold require separate actual evidence.",
        cpu_before_result_ns=time.process_time_ns()-cpu,wall_before_result_ns=time.perf_counter_ns()-wall)
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if len(raw)>1<<20:raise ValueError("bounded_state_qualification_RESULT")
    with (a.output/"RESULT.json").open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if (a.output/"RESULT.json").read_bytes()!=raw:
        raise ValueError("complete_state_result_bytes")
    if {p.name for p in a.output.iterdir()}!={"RESULT.json"} or (a.output/"RESULT.json").stat().st_size>1<<20:
        raise ValueError("final_state_result_inventory")
    checkpoint()
    print(json.dumps(dict(passed=result["passed"],cases=len(outcomes),
        bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),sort_keys=True),flush=True)
    checkpoint()
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
