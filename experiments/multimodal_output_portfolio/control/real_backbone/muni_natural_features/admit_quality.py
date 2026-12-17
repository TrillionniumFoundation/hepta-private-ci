"""Read-only asset/dependency admission, frozen before the first quality output."""
import argparse
import datetime
import importlib.metadata
import json
from pathlib import Path
import resource
import sys
import time
import traceback

import quality_contract as C
import quality_precision as P

SOURCE_NAMES = ("PROTOCOL.md", "ACQUISITION_PROTOCOL.md", "SMALL_ASSET_RECOVERY_PROTOCOL.md", "CLIP_RANGE_PROTOCOL.md",
                "quality_contract.py", "quality_components.py", "quality_metrics.py", "quality_precision.py",
                "run_quality.py", "admit_quality.py", "image_assets.json", "cost_plan.json",
                "prerequisite_summary.json", "upstream/clip_model.py", "upstream/clip_loader.py",
                "upstream/CLIP_LICENSE")
PACKAGES = ("torch", "torchvision", "numpy", "Pillow", "einops")

def finalize_admission(output, report, started):
    """Include the admission receipt write and descriptor in the same 120s cap."""
    report["elapsed_seconds_scope"] = "before_final_admission_publication"

    def publish():
        C.save(output, report)
        return C.descriptor(output)

    attempts, publication_complete = 1, True
    try:
        descriptor = publish()
        observed = time.perf_counter() - started
        if not 0 <= observed <= 120:
            raise TimeoutError("Final admission publication exceeded its 120-second bound.")
    except Exception:
        report["complete"] = False
        report["errors"].append("Admission publication failure:\n" + traceback.format_exc())
        attempts = 2
        try:
            descriptor = publish()
        except Exception:
            publication_complete = False
            descriptor = None
            report["errors"].append("Admission failure receipt also failed:\n" + traceback.format_exc())
        observed = time.perf_counter() - started
    deadline_met = 0 <= observed <= 120
    complete = report["complete"] and publication_complete and deadline_met
    return {"complete": complete, "admission": descriptor, "errors": list(report["errors"]),
            "publication_complete": publication_complete,
            "final_publication_observed_seconds": observed,
            "admission_deadline_met": deadline_met, "final_publication_attempts": attempts,
            "final_stdout_covered_by_outer_supervisor": True,
            "required_exit_code": 0 if complete else 4}

def main(a):
    started = time.perf_counter()
    output = Path(a.output).resolve()
    if output.exists():
        raise FileExistsError("Never replace a frozen admission")
    here = Path(__file__).resolve().parent
    config = C.read_json(a.config)
    report = {"schema": "muni-natural-feature-admission-v1", "complete": False,
              "quality_output_observed": False, "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "config": C.descriptor(a.config), "errors": []}
    try:
        route = config["route"]
        if route not in C.ROUTES:
            raise AssertionError("Explicit fixed device route")
        evidence = C.read_json(config["route_evidence"])
        if evidence["selected_route"] != route or evidence["quality_output_observed"] is not False:
            raise AssertionError("Prospective explicit route evidence")
        if route == "cpu_reference" and evidence["normal_cloud_exact_asset_admitted"] is not False:
            raise AssertionError("Cloud must retain priority before the CPU reference route")
        # Import real installed dependencies, never a compatibility stand-in.
        import torch
        import torchvision
        import numpy
        import PIL
        import einops
        versions = {name: importlib.metadata.version(name) for name in PACKAGES}
        if route == "cpu_reference" and versions["torch"] != "2.14.1+cpu":
            raise AssertionError("Reviewed CPU Torch identity")
        if route == "cuda_t4" and (not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0)):
            raise AssertionError("Actual normal T4 admission")
        report["precision_profile"] = P.configure(torch, route)
        package_paths = {"torch": torch.__file__, "torchvision": torchvision.__file__,
                         "numpy": numpy.__file__, "Pillow": PIL.__file__, "einops": einops.__file__}
        paths = config["paths"]
        assets = C.read_json(C.checked(here / "image_assets.json", C.IMAGE_MANIFEST_SHA))
        C.checked(here / "cost_plan.json", C.COST_PLAN_SHA)
        prior = C.read_json(C.checked(here / "prerequisite_summary.json", C.PREREQUISITE_SHA))
        if not prior["complete"] or not prior["weights_unchanged"] or prior["checkpoint_sha256"] != C.MUNI_SHA:
            raise AssertionError("Completed actual MUNI prerequisite")
        files = []
        files.append(C.descriptor(C.checked(paths["clip_checkpoint"], C.CLIP_SHA)))
        if files[-1]["bytes"] > 1024**3:
            raise AssertionError("Original bounded CLIP asset cap")
        files.append(C.descriptor(C.checked(paths["muni_checkpoint"], C.MUNI_SHA, C.MUNI_BYTES)))
        files.append(C.descriptor(C.checked(paths["key_map"], C.KEY_MAP_SHA)))
        files.append(C.descriptor(C.checked(Path(paths["inventory_root"]) / "artifact-manifest.json", C.INVENTORY_SHA)))
        files.append(C.descriptor(C.checked(Path(paths["muni_components_root"]) / "pretrained_components.py", C.LOADER_SHA)))
        files.append(C.descriptor(C.checked(Path(paths["muni_components_root"]) / "upstream/base.yaml", C.BASE_YAML_SHA)))
        for name, digest in C.CLIP_SOURCES.items():
            C.checked(here / "upstream" / name, digest)
        for name, blob in C.FLOW_BLOBS.items():
            p = Path(paths["cursor_root"]) / "upstream" / name
            if C.git_sha(p) != blob:
                raise AssertionError("Exact sampler source")
            files.append(C.descriptor(p))
        from PIL import Image
        image_geometry = []
        total_bytes = 0
        for entry in assets["images"]:
            path = C.checked(Path(paths["images_root"]) / entry["name"], entry["sha256"])
            total_bytes += path.stat().st_size
            if path.stat().st_size > 8 * 1024**2:
                raise AssertionError("Original per-image cap")
            with Image.open(path) as image:
                image.load()
                rgb = image.convert("RGB")
                image_geometry.append({"name": entry["name"], "original_mode": image.mode,
                                       "original_size": list(image.size), "decoded_rgb_size": list(rgb.size)})
            files.append(C.descriptor(path))
        if len(image_geometry) != 8 or total_bytes > 32 * 1024**2:
            raise AssertionError("All eight fixed photos within total byte cap")
        for name, spec in C.STATS.items():
            files.append(C.descriptor(C.checked(Path(paths["stats_root"]) / name, spec["sha256"], spec["bytes"])))
        scientific_output = Path(config["scientific_output"])
        if scientific_output.exists() and any(scientific_output.iterdir()):
            raise AssertionError("Resource choice must be frozen before any quality output")
        mem = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(("MemTotal:", "MemAvailable:")):
                k, value, unit = line.split()
                mem[k.rstrip(":")] = int(value) * 1024
        if mem["MemAvailable"] < C.ROUTES[route]["memory_max_bytes"]:
            raise RuntimeError("Current available memory below explicit job cap")
        if P.check(torch, route) != report["precision_profile"]:
            raise AssertionError("Precision changed during asset admission")
        report.update(route=route, resource_contract=C.ROUTES[route], package_versions=versions,
                      package_module_paths=package_paths, paths=paths,
                      scientific_output=str(scientific_output.resolve()),
                      route_evidence={**C.descriptor(config["route_evidence"]), "content": evidence},
                      dependency_receipt=C.descriptor(config["dependency_receipt"]),
                      source_files=[C.descriptor(here / name) for name in SOURCE_NAMES],
                      assets=files, image_geometry=image_geometry,
                      host_memory_snapshot=mem,
                      memory_snapshot_is_reservation=False,
                      file_size_rlimit=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                      actual_muni_prerequisite_reexecuted=False,
                      expected_dense_cost=C.formula_cost(), complete=True)
    except Exception:
        report["errors"].append(traceback.format_exc())
    report["elapsed_seconds"] = time.perf_counter() - started
    summary = finalize_admission(output, report, started)
    print(json.dumps(summary), flush=True)
    return summary["required_exit_code"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    raise SystemExit(main(parser.parse_args()))
