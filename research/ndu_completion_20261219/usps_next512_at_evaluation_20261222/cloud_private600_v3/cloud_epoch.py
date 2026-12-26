"""Actual cloud numeric identity and fixed controls; never imports the ROG runtime checker."""
import ctypes
import hashlib
import importlib.util
import os
from pathlib import Path
import site
import struct
import sys
import sysconfig
import time
import types
from cloud_bytes import need, pin, canonical, unique

FILE_COUNT = 2048
EPOCH_BYTES = 3 << 20
THREAD_KEYS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
               "RAYON_NUM_THREADS")
VIRTUAL = {"torch.classes": ("_classes.py", "torch._classes", "_Classes", "classes"),
           "torch.ops": ("_ops.py", "torch._ops", "_Ops", "ops")}


def static_field(value, name, default=None):
    data = vars(value)
    if name in data:
        return data[name]
    for kind in type(value).__mro__:
        if name in vars(kind):
            return vars(kind)[name]
    return default


def torch_virtual(name, module, table, roots):
    sentinel, owner_name, type_name, singleton = VIRTUAL[name]
    owner, top = table.get(owner_name), table.get("torch")
    need(type(owner) is types.ModuleType and type(top) is types.ModuleType,
         "fixed_torch_virtual_modules")
    definitions, public = vars(owner), vars(top)
    kind = definitions.get(type_name)
    need(type(kind) is type and type(module) is kind and table.get(name) is module
         and definitions.get(singleton) is module and public.get(singleton) is module
         and vars(kind).get("__module__") == owner_name and kind.__name__ == type_name,
         "fixed_torch_virtual_singleton")
    need(vars(module).get("__name__") == name and vars(kind).get("__file__") == sentinel
         and static_field(module, "__file__") == sentinel, "fixed_torch_virtual_sentinel")
    declared = definitions.get("__file__")
    need(type(declared) is str and Path(declared).is_absolute()
         and Path(declared).name == sentinel, "fixed_torch_virtual_source_path")
    source = Path(declared).resolve(strict=True)
    need(source.name == sentinel and any(source.is_relative_to(root) for root in roots),
         "torch_virtual_source_in_numeric_roots")
    return dict(sentinel=sentinel, type_module=owner_name, type_name=type_name,
                singleton_attr=singleton, source_file=str(source))


def load_science(io, root, raw, expected_pin):
    need(pin(raw) == expected_pin, "original_scientific_bundle_pin")
    bundle = unique(raw)
    need(bundle["schema"] == "hepta.usps-cloud.original-scientific-bundle.v1"
         and bundle["index_blob"] == "f5047ee8ecbff9cd5ce8f8c667678d2def0a273d"
         and len(bundle["files"]) == 32 and len(bundle["load_order"]) == 32,
         "original_32_scientific_sources")
    rows = {r["name"]: r for r in bundle["files"]}
    need(len(rows) == 32 and set(rows) == {n + ".py" for n in bundle["load_order"]}
         and sum(r["bytes"] for r in rows.values()) == 298661,
         "complete_original_source_inventory")
    root = Path(root)
    io.mkdir(root)
    before = {}
    for name, row in rows.items():
        need(Path(name).name == name and name.endswith(".py") and type(row["text"]) is str,
             "fixed_scientific_source_name")
        body = row["text"].encode("utf-8")
        need(pin(body) == {k: row[k] for k in ("bytes", "sha256")}, "whole_original_scientific_text")
        before[name] = io.new(root / name, body)
    sys.dont_write_bytecode = True
    sys.pycache_prefix = "/dev/null"
    sys.path[:] = [str(root)] + [p for p in sys.path if p and Path(p).is_absolute()
                                and not Path(p).is_relative_to(root.parent)]
    for name in bundle["load_order"]:
        path = root / (name + ".py")
        if name in sys.modules:
            need(Path(sys.modules[name].__file__) == path, "no_foreign_scientific_module:" + name)
        else:
            spec = importlib.util.spec_from_file_location(name, path)
            need(spec is not None and spec.loader is not None, "scientific_module_loader")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
    return rows, before


def sources_after(io, root, rows, before):
    observed = {}
    need({p.name for p in Path(root).iterdir()} == set(rows), "source_inventory_after")
    for name, row in rows.items():
        _, observed[name] = io.read(Path(root) / name, row["bytes"],
            {k: row[k] for k in ("bytes", "sha256")}, private=True)
    need(observed == before, "all_32_sources_before_after_equal")
    return observed


def configure():
    # These are a new explicit cloud setting, not a claim to reproduce the ROG epoch.
    import numpy as np
    import torch
    need(sys.byteorder == "little" and struct.calcsize("d") == 8 and
         np.dtype("<f8").itemsize == 8, "little_endian_binary64_cloud")
    need(all(os.environ.get(k) == "1" for k in THREAD_KEYS)
         and len(os.sched_getaffinity(0)) == 1, "original_private600_thread_and_affinity")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_grad_enabled(False)
    library = ctypes.CDLL(None)
    fenv = library.fegetround
    fenv.restype, fenv.argtypes = ctypes.c_int, []
    need(fenv() == 0, "FE_TONEAREST")
    return np, torch, fenv


def snapshot(io, work_root, fenv):
    import numpy as np
    import torch
    need(fenv() == 0 and torch.get_num_threads() == torch.get_num_interop_threads() == 1
         and torch.are_deterministic_algorithms_enabled() and not torch.is_grad_enabled(),
         "current_cloud_numeric_settings")
    config = torch.__config__.show()
    need(type(config) is str and len(config.encode()) <= 65536, "bounded_Torch_configuration")
    cpu_raw = io.proc("/proc/cpuinfo", 1 << 20)
    affinity = sorted(os.sched_getaffinity(0))
    need(len(affinity) == 1, "one_current_affinity")
    cpu = None
    for block in cpu_raw.decode("utf-8", "strict").split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
        fields = {k.strip(): v.strip() for k, v in fields.items()}
        if fields.get("processor") == str(affinity[0]):
            cpu = {k: fields[k] for k in ("vendor_id", "cpu family", "model", "model name",
                     "stepping", "microcode", "flags") if k in fields}
            break
    need(cpu is not None and cpu.get("flags"), "selected_CPU_identity")
    roots = {Path(p).resolve(strict=True) for p in
             [sysconfig.get_path("stdlib"), sysconfig.get_path("purelib"),
              sysconfig.get_path("platlib"), *site.getsitepackages()] if p and Path(p).exists()}
    roots.update((Path("/usr/lib"), Path("/usr/local/lib"), Path("/lib").resolve(strict=True)))
    source_root = Path(work_root).resolve(strict=True)
    exe = Path(sys.executable).resolve(strict=True)
    paths, modules, frozen, virtual, entry_aliases = {exe}, [], [], {}, {}
    table = dict(sys.modules)
    for name, module in sorted(table.items()):
        if module is None:
            continue
        if name in VIRTUAL:
            virtual[name] = torch_virtual(name, module, table, roots)
            continue
        spec = static_field(module, "__spec__")
        origin = None if spec is None else static_field(spec, "origin")
        filename = static_field(module, "__file__")
        if name in ("__main__", "__mp_main__"):
            entry = source_root.parent / "code.py"
            need(type(module) is types.ModuleType and module is table.get("__main__")
                 and vars(module).get("__name__") == "__main__" and type(filename) is str
                 and filename == str(entry) and Path(filename).resolve(strict=True) == entry,
                 "exact_original_entry_module_alias")
            # Entry bytes are gated separately; job-specific paths are not numeric identities.
            entry_aliases[name] = dict(alias_of="__main__", entry_name="code.py", same_object=True)
            continue
        if origin == "frozen":
            frozen.append(name)
        if not isinstance(filename, str) or filename.startswith("<"):
            continue
        path = Path(filename)
        need(path.is_absolute(), "absolute_loaded_module:" + name)
        resolved = path.resolve(strict=True)
        if resolved.is_relative_to(source_root):
            continue  # All candidate sources have a separate full-byte gate.
        need(resolved == exe or any(resolved.is_relative_to(r) for r in roots),
             "loaded_module_outside_numeric_roots:" + name)
        need(resolved.suffix in (".py", ".pyc", ".so") or ".so." in resolved.name,
             "ordinary_numeric_module_file:" + name)
        paths.add(resolved)
        modules.append(dict(name=name, path=str(resolved), origin=origin))
    need(set(virtual) == set(VIRTUAL) and "__main__" in entry_aliases,
         "both_exact_torch_virtual_singletons_and_original_entry")
    for name, (_, owner_name, _, _) in VIRTUAL.items():
        need(any(row["name"] == owner_name and row["path"] == virtual[name]["source_file"]
                 for row in modules) and Path(virtual[name]["source_file"]) in paths,
             "virtual_alias_source_in_full_SHA_set")
    maps = io.proc("/proc/self/maps", 4 << 20).decode("utf-8", "strict")
    objects = set()
    for row in maps.splitlines():
        fields = row.split(None, 5)
        need(len(fields) >= 5, "ordinary_proc_maps_row")
        name = fields[5] if len(fields) == 6 else ""
        if name.startswith("/"):
            need(not name.endswith(" (deleted)"), "no_deleted_loaded_object")
            path = Path(name).resolve(strict=True)
            need(path == exe or any(path.is_relative_to(r) for r in roots), "mapped_object_outside_roots")
            if "x" in fields[1] or ".so" in path.name:
                paths.add(path)
                objects.add(str(path))
        elif "x" in fields[1]:
            need(name in ("[vdso]", "[vsyscall]"), "unidentified_executable_mapping")
    need(len(paths) <= FILE_COUNT, "bounded_numeric_file_closure")
    files = {}
    for path in sorted(paths):
        _, row = io.read(path, 1 << 30)
        files[str(path)] = row
    uname = os.uname()
    result = dict(schema="hepta.usps-cloud.numeric-epoch.v1",
        python=dict(executable=str(exe), version=sys.version, cache_tag=sys.implementation.cache_tag),
        numpy=np.__version__, torch=str(torch.__version__), torch_configuration=config,
        byteorder=sys.byteorder, floating_rounding="FE_TONEAREST", threads=1, interop_threads=1,
        deterministic_algorithms=True, gradient_enabled=False, device="cpu",
        cpu=cpu, affinity=affinity, uname=[uname.sysname, uname.release, uname.version, uname.machine],
        modules=modules, frozen_modules=frozen, virtual_modules=virtual, entry_aliases=entry_aliases,
        mapped_objects=sorted(objects), files=files,
        identity_scope="whole imported runtime files and mapped ordinary shared objects; kernel vDSO bound only by uname; no universal floating-point correctness claim")
    canonical(result, EPOCH_BYTES)
    return result


def fixed_numeric_qualification(deadline, record, io, byte_case_root):
    import single_path_cases
    import holdout_at_cases
    import cloud_cases
    need(type(record) is dict and not record, "fresh_cloud_qualification_record")
    record.update(schema="hepta.usps-cloud.fixed-qualification.v1", passed=False,
                  numeric=None, science={}, outer_bytes={}, model_MAC_upper=738848, real_cohort_forward_calls=0,
                  first_error=None)
    cloud_cases.run_cases(io, byte_case_root, deadline, record["outer_bytes"])
    numerical = single_path_cases.run_checks(deadline)
    record["numeric"] = numerical
    need(numerical["schema"] == "hepta.single-path.qualification.v2"
         and numerical["passed"] is True and numerical["first_error"] is None
         and tuple(r["name"] for r in numerical["cases"]) == single_path_cases.NAMES
         and len(numerical["cases"]) == 16
         and numerical["expected_total_linear_MAC"] == 738848
         and numerical["actual_reverse_calls"] == numerical["training_updates"] == 0,
         "new_cloud_fixed_word_controls")
    science = record["science"]
    holdout_at_cases.run_cases(science, deadline)
    need(science["complete"] is True and science["first_error"] is None
         and tuple(r["name"] for r in science["cases"]) == holdout_at_cases.NAMES
         and len(science["cases"]) == 16
         and science["model_calls"] == science["exp_calls"] == science["log_calls"] == 0,
         "new_cloud_sixteen_science_boundaries")
    record.update(passed=True, model_MAC=738848, reverse_calls=0,
        scope="eight new outer-byte cases, fixed nonzero synthetic selected paths plus one paid reference, and sixteen new pure boundaries; no equivalence claim for all512")
    return record
