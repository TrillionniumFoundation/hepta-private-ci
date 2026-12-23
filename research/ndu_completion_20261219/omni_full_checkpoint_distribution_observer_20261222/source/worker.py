"""SOURCE ONLY: one verified resident checkpoint, four fixed real text requests."""
import argparse
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent


def preimport(source, freeze_sha):
    raw = (source / "SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != freeze_sha:
        raise ValueError("preimport_freeze_identity")
    fixed = json.loads(raw)
    expected = set(fixed["sources"]) | {"SOURCE_FREEZE.json"}
    if {p.name for p in source.iterdir()} != expected:
        raise ValueError("preimport_closed_source_directory")
    for name, item in fixed["sources"].items():
        p = source / name
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 134217728:
            raise ValueError("preimport_ordinary_source")
        value = p.read_bytes()
        if {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()} != item:
            raise ValueError("preimport_source_bytes")
    sys.path.insert(0, str(source))


def load_file(name, path, package=False):
    spec = importlib.util.spec_from_file_location(name, path,
        submodule_search_locations=[str(Path(path).parent)] if package else None)
    if spec is None or spec.loader is None or name in sys.modules:
        raise ValueError("fresh_frozen_module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Journal:
    """Bound before writes; permanent failure latch also survives upstream catches."""
    def __init__(self, path):
        self.file = path.open("xb")
        self.bytes, self.text_reserved, self.text_index = 0, 0, 0
        self.errors, self.overflow = [], []

    def reserve_text_budget(self, count):
        from full_common import LOG_LIMIT, require
        require(not self.text_reserved and self.text_index == 0 and count == 6091776,
                "single_fixed_text_budget_reservation")
        require(self.bytes + count <= LOG_LIMIT - 65536, "text_logs_fit_before_first_forward")
        self.text_reserved = count

    def __call__(self, item):
        from full_common import LOG_LIMIT, require
        try:
            raw = (json.dumps(item, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":"), sort_keys=True) + "\n").encode()
            planned = 0
            if item.get("event") == "real_text_request":
                steps = (32, 8, 8, 32)
                require(self.text_index < 4 and item["result"]["request_id"] == self.text_index
                        and item["result"]["steps"] == steps[self.text_index], "fixed_text_journal_order")
                planned = steps[self.text_index] * 197 * 320 + 262144
                require(self.text_reserved >= planned and len(raw) <= planned, "text_record_reserved_extent")
            require(self.bytes + len(raw) + self.text_reserved - planned <= LOG_LIMIT - 65536,
                    "bounded_worker_journal")
            self.file.write(raw)
            self.file.flush()
            os.fsync(self.file.fileno())
            self.bytes += len(raw)
            self.text_reserved -= planned
            self.text_index += int(planned != 0)
        except BaseException as exc:
            self.errors.append({"type": type(exc).__name__, "message": str(exc)[:4096]})
            if "raw" in locals():
                self.overflow.append({"event": item.get("event"), "bytes": len(raw),
                                      "sha256": hashlib.sha256(raw).hexdigest()})
            raise

    def close(self):
        try:
            self.file.flush()
            os.fsync(self.file.fileno())
            self.file.close()
        except BaseException as exc:
            self.errors.append({"type": type(exc).__name__, "message": str(exc)[:4096]})


class PyTorchOnlyBackend:
    """Official Transformers selectors, with independent observed-module checks."""
    SETTINGS = {"USE_TORCH": "1", "USE_TF": "0", "USE_FLAX": "0",
                "FORCE_TF_AVAILABLE": "0", "USE_TORCH_XLA": "0"}
    OTHER = frozenset(("tensorflow", "tensorflow_probability", "keras", "tf_keras",
                       "jax", "jaxlib", "jax_plugins", "jax_cuda13_plugin", "flax", "torch_xla"))
    FLAGS = {"_torch_available": True, "_tf_available": False,
             "_flax_available": False, "_torch_xla_available": False}

    def __init__(self, output, emit):
        from full_common import require, write_json
        self.output = output
        before = {key: {"present": key in os.environ,
                        "bytes": len(os.environ.get(key, "").encode()),
                        "sha256": hashlib.sha256(os.environ.get(key, "").encode()).hexdigest()}
                  for key in self.SETTINGS}
        loaded = sorted(name for name in sys.modules
                        if name.split(".")[0] in self.OTHER | {"transformers"})
        write_json(output / "PYTORCH_ONLY_BEFORE.json", {"schema": "hepta.omni.pytorch-startup.v1",
            "settings": self.SETTINGS, "inherited": before, "preloaded_backend_modules": loaded})
        require(not loaded, "pytorch_selection_before_backend_imports")
        require(all(key not in os.environ or os.environ[key] == value
                    for key, value in self.SETTINGS.items()), "pytorch_selector_conflicting_inheritance")
        os.environ.update(self.SETTINGS)
        emit({"event": "official_pytorch_backend_selected", "settings": self.SETTINGS,
              "profile": "science-worker-nosite-pytorch-only-v2",
              "parent_and_installer_environment_not_rewritten": True})

    def check(self, label, require_transformers=True):
        from full_common import require, write_json
        modules = sorted(name for name in sys.modules if name.split(".")[0] in self.OTHER)
        module = sys.modules.get("transformers.utils.import_utils")
        flags = None if module is None else {name: vars(module).get(name) for name in self.FLAGS}
        stable = all(os.environ.get(key) == value for key, value in self.SETTINGS.items())
        row = {"schema": "hepta.omni.pytorch-observation.v1", "label": label,
               "settings_unchanged": stable, "other_backend_modules": modules,
               "transformers_flag_values": flags, "transformers_required": require_transformers,
               "actual_loaded_closure_still_required": True}
        write_json(self.output / ("PYTORCH_ONLY_" + label + ".json"), row)
        require(stable, "pytorch_selector_values_unchanged")
        require(not modules, "pytorch_only_unexpected_loaded_backend")
        require(not require_transformers or module is not None, "pytorch_transformers_required")
        if module is not None:
            require(all(type(flags[key]) is bool and flags[key] is value
                        for key, value in self.FLAGS.items()), "official_transformers_backend_flags")
        return row


class NoSiteEntry:
    """A new scientific-worker startup contract; not a provider-wide purity claim."""
    BASE = Path("/usr/local/lib/python3.13/dist-packages")
    STDLIB = ("/usr/lib/python313.zip", "/usr/lib/python3.13", "/usr/lib/python3.13/lib-dynload")
    CUSTOM = frozenset(("sitecustomize", "usercustomize"))

    def __init__(self, source, output, emit):
        import stat
        from full_common import require, write_json
        self.output, self.emit = output, emit
        self.denied_count, self.denied = 0, []
        preload = {name: getattr(module, "__file__", None) for name, module in tuple(sys.modules.items())
                   if name.split(".")[0] in self.CUSTOM | {"torch", "numpy", "setuptools",
                                                          "_distutils_hack", "pkg_resources", "distutils"}}
        row = {"schema": "hepta.omni.worker-nosite-entry.v1", "profile": "science-worker-nosite-v1",
               "flags": {key: getattr(sys.flags, key) for key in
                         ("isolated", "no_site", "no_user_site", "dont_write_bytecode", "optimize")},
               "path_before": list(sys.path), "preloaded_selected_modules": preload,
               "executable": sys.executable, "pycache_prefix": sys.pycache_prefix,
               "environment_observation": {}, "provider_parent_startup_not_retroactively_verified": True,
               "installer_site_enabled_boundary_retained": True, "search_path_is_not_provenance": True}
        for name in ("LD_PRELOAD", "LD_LIBRARY_PATH", "SETUPTOOLS_USE_DISTUTILS", "BNB_CUDA_VERSION"):
            raw = os.environ.get(name, "").encode()
            require(len(raw) <= 65536, "bounded_startup_environment_value")
            row["environment_observation"][name] = {"present": name in os.environ,
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        write_json(output / "NO_SITE_ENTRY_BEFORE.json", row)
        require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18) and
                sys.flags.isolated and sys.flags.no_site and sys.flags.no_user_site and
                sys.flags.dont_write_bytecode and not sys.flags.optimize, "fixed_scientific_no_site_flags")
        require(not preload and "site" not in sys.modules, "fresh_worker_without_site_or_selected_packages")
        require(os.environ.get("SETUPTOOLS_USE_DISTUTILS", "local") == "local",
                "provider_setuptools_local_distutils_without_environment_rewrite")
        require(sys.path == [str(source), *self.STDLIB], "explicit_no_site_initial_path")
        cache = Path(sys.pycache_prefix) if sys.pycache_prefix else None
        require(cache is not None and cache.is_dir() and not cache.is_symlink() and
                not any(cache.rglob("*")), "fresh_no_site_worker_pycache")
        st = self.BASE.lstat()
        require(stat.S_ISDIR(st.st_mode) and not self.BASE.is_symlink() and st.st_uid == 0 and
                not st.st_mode & 0o022, "original_root_owned_provider_search_directory")
        self.base_node = [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid]
        sys.addaudithook(self.audit)
        sys.path.append(str(self.BASE))  # No site.main/addsitedir or .pth execution.
        row.update(path_after=list(sys.path), provider_search_directory_node=self.base_node,
                   automatic_site_disabled_in_this_worker=True, candidate_pth_execution=False)
        write_json(output / "NO_SITE_ENTRY_READY.json", row)
        emit({"event": "scientific_worker_no_site_entry", "profile": row["profile"],
              "provider_search_root": str(self.BASE), "search_path_is_not_provenance": True})

    def audit(self, event, args):
        if event == "import" and args and isinstance(args[0], str) and args[0].split(".")[0] in self.CUSTOM:
            self.denied_count += 1
            if len(self.denied) < 16:
                self.denied.append({"event": event, "name": args[0]})
            raise RuntimeError("startup_customization_import_forbidden_in_scientific_worker")

    def finish(self):
        from full_common import require, write_json
        row = {"schema": "hepta.omni.worker-nosite-final.v1", "no_site": bool(sys.flags.no_site),
               "custom_modules_present": sorted(name for name in sys.modules
                                                if name.split(".")[0] in self.CUSTOM),
               "denied_import_count": self.denied_count, "first_denied_imports": self.denied,
               "sys_path_after_imports": list(sys.path), "candidate_pth_execution": False,
               "provider_parent_and_installer_site_effects_not_measured": True}
        write_json(self.output / "NO_SITE_FINAL.json", row)
        st = self.BASE.lstat()
        require([st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid] == self.base_node,
                "provider_search_directory_identity_stable")
        require(row["no_site"] and not row["custom_modules_present"] and not self.denied_count,
                "scientific_no_site_failure_latched")
        return row


def alarm_at(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("phase_deadline_already_passed")
    signal.setitimer(signal.ITIMER_REAL, remaining)


def run(args, result, journal):
    from full_common import environment, identity, read_json, require, verify, write_json
    startup = NoSiteEntry(HERE, args.output, journal)
    backend = PyTorchOnlyBackend(args.output, journal)
    from import_policy import InferencePolicy
    from checkpoint_http import FullShardHTTP, SHARDS
    from text_loop import resources, run_text_loop
    from launch import publication_gate
    from torch_wire import fetch_verified
    from torch_overlay import prepare as prepare_overlay, verify_reuse
    from official_wheels import OfficialWheels
    from loaded_closure import LoadedClosure, snapshot_native_versions
    from native_abi import qualify_native
    from dependency_preflight import preflight, verify_preflight, qualify_required_additions
    result["publication_receipt"] = publication_gate(HERE, args.publication_receipt,
        args.receipt_sha256, args.publication)
    result["identity_before"] = verify(HERE, args.inputs, args.freeze_sha256)
    result["environment_before"] = environment()
    sys.path.insert(0, str(args.inputs / "bootstrap"))
    sys.path.insert(0, str(args.target))
    from dependency_gate import required_imports, verify_imported_files, module_identity
    policy, http, hook, dependency_report = None, None, None, None
    overlay, closure = None, None
    counts = {"frontend_calls": 0, "neural_calls_before_ready": 0}
    try:
        alarm_at(args.started_monotonic + 1200)
        policy = InferencePolicy(args.output, journal)
        sys.addaudithook(policy.audit)
        native_versions = snapshot_native_versions(args.output, args.started_monotonic + 1200, journal)
        result["native_versions_before_large_downloads"] = native_versions
        result["selected_dependency_preflight"] = preflight(args.target, args.target.parent / "wheelhouse",
            read_json(HERE / "WHEELS.json"), read_json(HERE / "BASE_RUNTIME.json")["base_versions"],
            args.output, args.started_monotonic + 1200, journal)
        wire = read_json(HERE / "TORCH_WIRE.json")
        members = fetch_verified(wire, args.started_monotonic + 1200, journal)
        result["official_torch_wire"] = {"bytes": wire["wheel_bytes"], "sha256": wire["wheel_sha256"],
                                        "complete_verified": True, "whole_file_written": False}
        overlay = prepare_overlay(members, args.target.parent / "torch_overlay", args.output,
                                  args.started_monotonic + 1200, journal)
        sys.path.insert(0, overlay["overlay"])
        trusted = {str(HERE / name): row for name, row in result["identity_before"]["sources"].items()}
        trusted[str(HERE / "SOURCE_FREEZE.json")] = identity(HERE / "SOURCE_FREEZE.json")
        trusted.update({str(args.inputs / name): row for name, row in result["identity_before"]["inputs"].items()})
        trusted[str(Path(sys.executable).resolve())] = result["environment_before"]["executable"]
        official = OfficialWheels(args.output / "official_wheels", args.started_monotonic + 1200, journal)
        closure = LoadedClosure(official, members, overlay, read_json(HERE / "WHEELS.json"),
            args.target.parent / "wheelhouse", read_json(HERE / "BASE_RUNTIME.json")["base_versions"],
            trusted, args.output / "loaded_closure", args.started_monotonic + 3470, journal, native_versions)
        closure.preimport_native()
        result["requirements_recheck_before_import"] = verify_preflight(
            args.output / "DEPENDENCY_REQUIREMENTS_PLAN.json",
            result["selected_dependency_preflight"]["plan_identity"], args.started_monotonic + 1200)
        policy.transition("dependencies")
        require(not any(n.split(".")[0] in {"setuptools", "_distutils_hack", "distutils", "backports"}
                        for n in sys.modules), "no_preloaded_setuptools_or_distutils_to_replace")
        _, setuptools_identity = module_identity("setuptools")
        require(setuptools_identity["version"] == closure.distributions["setuptools"]["version"] and
                setuptools_identity["path"] in closure.known, "official_setuptools_entry_after_full_record")
        result["explicit_setuptools_entry"] = setuptools_identity
        for name in ("_distutils_hack", "distutils", "distutils.core"):
            path = str(Path(sys.modules[name].__file__).resolve(strict=True))
            require(path in closure.known and closure.known[path]["owner"] == "setuptools",
                    "official_setuptools_owned_runtime_module:" + name)
        modules, dependency_report = required_imports(args.target, read_json(HERE / "WHEELS.json"),
            read_json(HERE / "BASE_RUNTIME.json")["base_versions"], journal)
        dependency_report["required_module_identities"]["setuptools"] = setuptools_identity
        requests, request_identity = module_identity("requests")
        dependency_report["required_module_identities"]["requests"] = request_identity
        result["dependencies"] = dependency_report
        result["backend_after_required_imports"] = backend.check("REQUIRED")
        result["required_additions"] = qualify_required_additions(
            module_identity, journal, args.started_monotonic + 1200)
        dependency_report["required_module_identities"].update(result["required_additions"]["modules"])
        torch = modules["torch"]
        require(torch.version.cuda == "13.0", "fixed_cuda_build")
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        require(torch.cuda.is_available() and torch.cuda.device_count() == 1 and
                torch.cuda.get_device_capability(0) == (7, 5) and
                "T4" in torch.cuda.get_device_name(0), "one_actual_t4")
        free, total = torch.cuda.mem_get_info(0)
        require(free >= 12 << 30 and total >= 14 << 30, "actual_t4_capacity")
        result["cuda_before"] = {"name": torch.cuda.get_device_name(0), "free": free,
                                "total": total, "capability": [7, 5]}
        frontend = modules["funasr.frontends.wav_frontend"].WavFrontend
        model_dir = args.inputs / "model_code"
        load_file("ndu_omni_full_model", model_dir / "__init__.py", package=True)
        code = {name: importlib.import_module("ndu_omni_full_model." + name) for name in
                ("modeling_sensevoice", "modeling_dream", "configuration_dream", "tokenization_dream",
                 "generation_utils")}
        meta = load_file("ndu_full_meta", args.inputs / "loader/meta_candidate.py")
        reader = load_file("ndu_full_reader", args.inputs / "loader/stream_reader.py")
        install = load_file("ndu_full_install", args.inputs / "loader/install_candidate.py")
        result["backend_after_model_imports"] = backend.check("MODEL")
        policy.transition("provenance_imported")
        result["imports_closure"] = closure.observe("imports", fetch=True)
        policy.transition("abi")
        result["native_abi"] = qualify_native(modules, journal, args.started_monotonic + 1200)
        policy.transition("provenance_abi")
        result["abi_closure"] = closure.observe("abi", fetch=True)
        result["dependency_admission_resources"] = resources(torch)
        require(not policy.violations and not journal.errors, "dependency_scope_before_meta")
        def neural_guard(module, arguments):
            if policy.phase == "meta" and type(module) is frontend:
                counts["frontend_calls"] += 1
                require(counts["frontend_calls"] == 1, "one_non_neural_frontend")
            else:
                counts["neural_calls_before_ready"] += 1
                raise RuntimeError("no_neural_execution_before_complete_ready")
        hook = torch.nn.modules.module.register_module_forward_pre_hook(neural_guard)
        policy.transition("meta")
        cfg = code["configuration_dream"].DreamConfig.from_dict(read_json(model_dir / "config.json"))
        cfg.ndu_audio_assets_dir = str(args.inputs / "assets/audio")
        text_class, gen_class = code["tokenization_dream"].DreamTokenizer, code["generation_utils"].DreamGenerationConfig
        tokenizer, gen_config = meta.build_text_candidate(text_class, gen_class, args.inputs / "assets/text", cfg, journal)
        audio = code["modeling_sensevoice"]
        audio_classes = {"model": audio.SenseVoiceSmall, "encoder": audio.SenseVoiceEncoderSmall,
                         "frontend": frontend, "tokenizer": modules["funasr.tokenizer.sentencepiece_tokenizer"].SentencepiecesTokenizer}
        tensors = read_json(args.inputs / "metadata/tensor_headers.json")
        index = read_json(args.inputs / "metadata/model.safetensors.index.json")
        require(set(index["weight_map"]) == set(tensors) and
                all(index["weight_map"][k] == tensors[k]["shard"] for k in tensors), "index_tensor_bijection")
        model, quantizer, result["meta"] = meta.build_meta_candidate(code["modeling_dream"].DreamModel,
            cfg, audio_classes, tensors, journal)
        require(counts == {"frontend_calls": 1, "neural_calls_before_ready": 0}, "exact_meta_call_scope")
        model.requires_grad_(False)
        model.eval()
        require(not model.training and all(not p.requires_grad for p in model.parameters()), "frozen_meta_model")
        result["preload_resources"] = resources(torch)
        result["meta_closure"] = closure.observe("meta", fetch=False)
        require(time.monotonic() < args.started_monotonic + 1200, "meta_and_dependencies_deadline")
        bound = read_json(args.inputs / "loader/SOURCE_BINDINGS.json")
        shards = bound["shards"]
        require([(s["name"], s["size"], s["sha256"]) for s in shards] == list(SHARDS), "full_fixed_shards")
        installer = install.TensorInstaller(model, quantizer, tensors, shards, journal)
        def checked_install(name, shape, payload):
            before = resources(torch)
            installer(name, shape, payload)
            after = resources(torch)
            journal({"event": "tensor_resource_boundaries", "name": name,
                     "cpu_rss_before": before["VmRSS_bytes"], "cpu_rss_after": after["VmRSS_bytes"],
                     "cpu_peak": max(after["VmHWM_bytes"], after["ru_maxrss_process_bytes"]),
                     "cuda_peak_allocated": after["cuda_peak_allocated"],
                     "cuda_peak_reserved": after["cuda_peak_reserved"]})
        policy.transition("load")
        alarm_at(args.started_monotonic + 2880)
        http = FullShardHTTP(requests, args.started_monotonic + 2880, journal)
        load_started = time.monotonic()
        commit = reader.stream_checkpoint(index, shards, tensors, http.open_response, checked_install,
            journal, max_tensor_bytes=1263460352, deadline=args.started_monotonic + 2880)
        model = installer.finish(commit, gen_config, tokenizer, generation_config_class=gen_class,
                                 tokenizer_class=text_class)
        model.requires_grad_(False)  # Include materialized Params4bit/F16 replacements; no weight update.
        result["load_seconds"] = time.monotonic() - load_started
        result["load_commit"] = commit
        result["postload_resources"] = resources(torch)
        require(installer.ready and not model.training and all(not p.requires_grad for p in model.parameters()),
                "complete_frozen_eval_before_any_generation")
        require(not policy.violations and not journal.errors and counts["neural_calls_before_ready"] == 0,
                "ready_scope_no_swallowed_failures")
        http.close()
        result["ready_closure"] = closure.observe("ready", fetch=False)
        policy.transition("ready")
        hook.remove()
        hook = None
        policy.transition("generate")
        alarm_at(args.started_monotonic + 3400)
        result["text"] = run_text_loop(model, tokenizer, torch, installer,
                                       args.started_monotonic + 3400, journal)
        require(journal.text_index == 4 and journal.text_reserved == 0, "all_text_records_accounted")
        result["generation_closure"] = closure.observe("generation", fetch=False)
        policy.transition("done")
        result["passed"] = True
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result["pre_ready_calls"] = counts
        cleanup = []
        for action in ("hook", "http", "imports", "closure", "overlay", "policy", "startup", "backend", "environment"):
            try:
                if action == "hook" and hook is not None:
                    hook.remove()
                if action == "http" and http is not None:
                    http.close()
                    result["http"] = {"opened": http.opened, "http_requests": http.http_requests,
                                      "body_bytes_returned_to_reader": http.actual_body_bytes,
                                      "total_wire_bytes": None}
                if action == "policy" and policy is not None:
                    result["policy_observed"] = {"phase": policy.phase, "violations": policy.violations,
                                                 "process_attempts": policy.process_attempts}
                    result["runtime_policy"] = policy.finish()
                if action == "imports" and dependency_report is not None:
                    verify_imported_files(dependency_report)
                if action == "closure" and closure is not None:
                    result["module_rejection_diagnostics"] = closure.diagnostics()
                    result["official_wheel_http_attempts_before_close"] = list(closure.wheels.requests)
                    result["loaded_closure"] = closure.close()
                if action == "overlay" and overlay is not None:
                    result["official_torch_overlay"] = verify_reuse(overlay, args.started_monotonic + 3470)
                if action == "startup":
                    result["no_site_final"] = startup.finish()
                if action == "backend":
                    result["pytorch_backend_final"] = backend.check("FINAL", require_transformers=False)
                if action == "environment":
                    result["environment_after"] = environment(capacity=False)
            except BaseException:
                cleanup.append({"action": action, "traceback": traceback.format_exc()})
        result["worker_cleanup_errors"] = cleanup
        require(not cleanup, "worker_cleanup_or_identity_failure")


def main():
    p = argparse.ArgumentParser()
    for flag in ("inputs", "target", "output", "publication-receipt"):
        p.add_argument("--" + flag, type=Path, required=True)
    for flag in ("freeze-sha256", "publication", "receipt-sha256"):
        p.add_argument("--" + flag, required=True)
    p.add_argument("--started-monotonic", type=float, required=True)
    args = p.parse_args()
    preimport(HERE, args.freeze_sha256)
    from full_common import require, verify, write_json, seal
    for name in ("inputs", "target", "output", "publication_receipt"):
        setattr(args, name, getattr(args, name).resolve())
    require(not args.output.is_relative_to(HERE) and not args.output.is_relative_to(args.inputs), "owned_output")
    args.output.mkdir(exist_ok=False)
    journal = Journal(args.output / "events.jsonl")
    result = {"schema": "hepta.omni.fulltext.worker.v1", "passed": False,
              "source_publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
              "checkpoint_goal": "complete frozen NF4/F16 checkpoint then real text", "optimizer_updates": 0,
              "weight_files_written": 0, "four_modality_completion_claimed": False,
              "dependency_repair": "official_entry_overlay_and_verified_readonly_reuse",
              "scientific_startup_profile": "science-worker-nosite-pytorch-only-v2",
              "pristine_environment_claimed": False, "native_abi_counted_separately": True}
    started = time.monotonic()
    old_handler = signal.getsignal(signal.SIGALRM)
    def expired(signum, frame):
        raise TimeoutError("fixed_phase_deadline")
    signal.signal(signal.SIGALRM, expired)
    try:
        run(args, result, journal)
    except BaseException as exc:
        result.update(passed=False, failure_type=type(exc).__name__, failure=str(exc), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)
        try:
            result["identity_after"] = verify(HERE, args.inputs, args.freeze_sha256)
            require(result.get("identity_before") == result["identity_after"], "source_and_inputs_unchanged")
            journal({"event": "worker_finished", "passed_before_log_close": result["passed"]})
        except BaseException:
            result["passed"] = False
            result["final_error"] = traceback.format_exc()
        journal.close()
        result["journal"] = {"bytes": journal.bytes, "errors": journal.errors, "overflow": journal.overflow,
                             "pending_reserved_bytes": journal.text_reserved, "text_records": journal.text_index}
        result["passed"] = result["passed"] and not journal.errors
        result["worker_elapsed_seconds"] = time.monotonic() - started
        result["actual_exit_requires_owned_parent_wait"] = True
        write_json(args.output / "RESULT.json", result)
        seal(args.output)
    print(json.dumps({"passed": result["passed"], "actual_requests": result.get("text", {}).get("actual_requests"),
                      "actual_backbone_forwards": result.get("text", {}).get("actual_backbone_forwards")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
