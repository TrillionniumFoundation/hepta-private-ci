"""Re-admit native canonical FD receipts and their original observer evidence."""
import hashlib
import json
from pathlib import Path
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_fd_link_receipt_backend import AUXILIARY, CAPACITY, INPUTS, LIMITS, MODE, packet, require_ready


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate native receipt evidence field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(exact(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def fixed(actual, expected, message):
    require(all(exact(actual.get(k), v) for k, v in expected.items()), message)


def selected(build):
    fields = {k for k in build if k.startswith("fd_link_receipt_")}
    if "fd_link_receipt_backend" not in build:
        require(not fields, "unselected build claims native link receipt evidence")
        return False
    require(build["fd_link_receipt_backend"] == MODE, "unknown native link receipt selection")
    return True


def admit(directory, build, source_root=HIA):
    directory, source_root = Path(directory), Path(source_root)
    inputs = {}
    if not selected(build):
        return inputs

    def bind(path, expected=None):
        raw = path.read_bytes()
        require(expected is None or sha(raw) == expected, "native receipt input changed: " + str(path))
        inputs[path] = sha(raw)
        return raw

    lock = build["toolchain"]
    require(build["status"] == "built" and build["compiler_fixed_point"] is True
            and build["compiler_sha256"] == lock["bootstrap_sha256"], "native receipts require the original fixed point")
    names = lock["platform_components"]
    require(names == ["fd_transfer", "fd_sync"], "FD receipt platform inventory differs")
    require(AUXILIARY not in [*lock["modules"], *names], "receipt auxiliary entered the product inventory")
    report_raw = bind(directory / "build.json")
    require(decode(report_raw) == build, "native receipt build record differs")
    for key, name in INPUTS.items():
        bind(source_root / name, build[key])
    parent = directory / "native-fd-link-receipt"
    selection_raw = bind(parent / "selection.json", build["fd_link_receipt_selection_sha256"])
    require(selection_raw == bind(source_root / INPUTS["fd_link_receipt_selection_sha256"]), "receipt selection is not canonical")
    selection = decode(selection_raw)
    require(set(selection) == {"schema", "backend", "revision", "compiler_sha256", "source_sha256",
            "contract_sha256", "kernel_object_sha256", "kernel_image_sha256", "image_format",
            "observer_sha256", "observer_driver_sha256", "qualification_status"}, "receipt selection fields differ")
    require_ready(selection)
    fixed(selection, {"schema": "codex.hia.native-fd-link-receipt-selection.v1", "backend": MODE,
          "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"], "image_format": "flat-x86-64",
          "source_sha256": build["fd_link_receipt_source_sha256"], "contract_sha256": build["fd_link_receipt_contract_sha256"]},
          "receipt selection identity differs")
    for key in ("kernel_object_sha256", "kernel_image_sha256", "observer_sha256", "observer_driver_sha256"):
        require(build["fd_link_receipt_" + key] == selection[key], "receipt build/selection identity differs")
    for key, name in (("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py")):
        bind(parent / name, selection[key])
    kernel_hash = build["fd_link_receipt_kernel_receipt_sha256"]
    kernel = decode(bind(parent / "kernel.json", kernel_hash))
    fixed(kernel, {"schema": "codex.hia.native-fd-link-receipt-kernel.v1", "status": "built", "backend": MODE,
          "auxiliary": AUXILIARY, "entry_profile": "borrowed-buffers-u32-v1", "compile_mode": build["build_mode"],
          "compiler_sha256": build["compiler_sha256"], "source_sha256": selection["source_sha256"],
          "object_sha256": selection["kernel_object_sha256"], "image_sha256": selection["kernel_image_sha256"],
          "image_format": "flat-x86-64", "ld_invoked": False, "source_unchanged": True,
          "whole_native_delivery_qualified": False}, "receipt kernel provenance differs")
    obj = bind(directory / (AUXILIARY + ".o"), selection["kernel_object_sha256"])
    image = bind(parent / "kernel.image.bin", selection["kernel_image_sha256"])
    from build import text_section
    from fd_build import FIELDS, INPUTS as FD_INPUTS, record_key
    from fd_archive import PROFILES
    from native_archive_backend import link_fields
    require(text_section(obj) == image and kernel["image_bytes"] == len(image)
            and kernel["object_bytes"] == len(obj), "receipt object text differs")
    source = bind(source_root / INPUTS["fd_link_receipt_source_sha256"], selection["source_sha256"])
    header, body = source.split(b"\n", 1)
    require(header == b"hia-asm.v1 hepta.hia.program.v9 codex_native_fd_link_receipt", "receipt source header differs")
    prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + body
    require(bind(directory / (AUXILIARY + ".input.bin"), kernel["prepared_source_sha256"]) == prepared,
            "receipt prepared source differs")
    compilation = decode(bind(parent / "compilation.json", kernel["compilation_sha256"]))
    common = {"case": AUXILIARY, "input_bytes": len(prepared), "input_sha256": sha(prepared),
              "source_unchanged": True, "produced_sha256": sha(obj), "produced_bytes": len(obj)}
    if build["build_mode"] == "native-selfhost-source-bundle-v1":
        common.update(schema="codex.hia.native-source-compilation.v1", status="produced", transport="sealed-native-source-cli",
                      compiler_sha256=build["compiler_sha256"], source_sha256=sha(prepared),
                      producer_receipt_sha256=build["native_producer_receipt_sha256"])
        require(kernel["native_producer_receipt_sha256"] == build["native_producer_receipt_sha256"], "receipt kernel producer differs")
    else:
        require(build["build_mode"] == "native-selfhost", "unknown native receipt compile mode")
        common.update(status="returned", abi_status=0, format="flat-x86-64", forbidden_compiler_modules_loaded=[],
                      core_u32=len(obj), artifact_sha256=build["compiler_sha256"], runner_sha256=selection["observer_sha256"],
                      limits={"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                              "core_dumpable": False, "output_capacity": 1 << 20, "workspace_bytes": 1 << 20})
    fixed(compilation, common, "receipt original compilation evidence differs")
    backend_raw = bind(parent / "backend.json")
    backend = decode(backend_raw)
    expected = {"schema": "codex.hia.native-fd-link-receipt-backend.v1", "status": "built", "backend": MODE,
                "build_report_sha256": sha(report_raw), "module_count": len(names), "modules": names,
                "compiler_sha256": build["compiler_sha256"], "revision": lock["revision"],
                "kernel_receipt_sha256": kernel_hash, "inputs_unchanged": True, "runtime_python": True,
                "whole_native_delivery_qualified": False}
    expected.update({"budget_" + key: value for key, value in LIMITS.items()})
    expected.update({key: value for key, value in build.items() if key.startswith("fd_link_receipt_")})
    fixed(backend, expected, "receipt backend inventory, budget or source binding differs")
    require({key for key in backend if key.startswith("recipe_")} == {"recipe_" + name + "_sha256" for name in names},
            "receipt emission recipe inventory differs")
    for name in names:
        row = build["platform_components"][name]
        abi = row["fd_link_abi"]
        fields = {"module": name, "target": lock["target"], "mode": build["build_mode"], "revision": lock["revision"],
                  "profile": PROFILES[name][0], "source_sha256": row["source_sha256"], "build_report_sha256": sha(report_raw),
                  **{key: build[record_key(name, key)] for key in ("toolchain_lock_sha256", "build_driver_sha256",
                     "cargo_helper_sha256", "compiler_sha256", *FD_INPUTS)},
                  **{key: abi[key] for key in ("symbol", "policy_symbol", "policy_object", "adapter_object", "archive",
                     "policy_member", "adapter_member", "policy_object_sha256", "policy_text_sha256",
                     "adapter_object_sha256", "adapter_text_sha256", "archive_sha256")}}
        extensions = link_fields(build, row)
        fields.update(extensions)
        pairs = [(key, fields[key]) for key in (*FIELDS, *extensions)]
        version = build["schema"].rsplit(".", 1)[1]
        canonical = ("codex.hia.fd-static-link." + version + "\n" + "".join(key + "=" + value + "\n" for key, value in pairs)).encode("ascii")
        require(bind(directory / (name + ".link")) == canonical, "receipt differs from all original ordered fields")
        binding = ("codex.hia.native-fd-link-receipt-binding.v1\n"
                   + "build_report_sha256=" + sha(report_raw) + "\n"
                   + "backend_sha256=" + sha(backend_raw) + "\n"
                   + "receipt_sha256=" + sha(canonical) + "\n").encode("ascii")
        require(bind(parent / (name + ".binding")) == binding, "receipt canonical backend binding differs")
        wire = packet(version, pairs)
        recipe = decode(bind(parent / (name + ".json"), backend["recipe_" + name + "_sha256"]))
        fixed(recipe, {"schema": "codex.hia.native-fd-link-receipt-emission.v1", "status": "built", "backend": MODE,
              "module": name, "version": version, "field_count": len(pairs), "build_report_sha256": sha(report_raw),
              "kernel_receipt_sha256": kernel_hash, "image_sha256": sha(image), "packet_sha256": sha(wire),
              "packet_bytes": len(wire), "output_capacity": CAPACITY, "output_bytes": len(canonical),
              "receipt_sha256": sha(canonical), "source_unchanged": True, "workspace_bytes": 0}, "receipt emission identity differs")
        calls = parent / "calls"
        require(bind(calls / (name + ".input.bin"), sha(wire)) == wire, "receipt input differs from captured fields")
        buffer = bind(calls / (name + ".output.bin"), recipe["output_buffer_sha256"])
        require(buffer == canonical + b"\xa5" * (CAPACITY - len(canonical)), "receipt output or unchanged tail differs")
        request = decode(bind(calls / (name + ".request.json"), recipe["request_sha256"]))
        require(set(request) == {"format", "image", "image_sha256", "source", "source_sha256", "capacity",
                                "workspace_size", "workspace_fill", "output"}, "receipt request inventory differs")
        fixed(request, {"format": "flat-x86-64", "image_sha256": sha(image), "source_sha256": sha(wire),
              "capacity": CAPACITY, "workspace_size": 0, "workspace_fill": 0}, "receipt request budget differs")
        for key, suffix in (("image", "/native-fd-link-receipt/kernel.image.bin"),
                            ("source", "/native-fd-link-receipt/calls/" + name + ".input.bin"),
                            ("output", "/native-fd-link-receipt/calls/" + name + ".output.bin")):
            require(type(request[key]) is str and Path(request[key]).is_absolute() and request[key].endswith(suffix), "receipt request path differs")
        invocation = decode(bind(calls / (name + ".receipt.json"), recipe["invocation_sha256"]))
        fixed(invocation, {"status": "returned", "case": name, "abi_status": 0, "return_encoding": "zero-extended-u32",
              "result_u64": len(canonical), "core_u32": len(canonical), "source_unchanged": True,
              "forbidden_compiler_modules_loaded": [], "format": "flat-x86-64", "input_sha256": sha(wire),
              "source_sha256": sha(wire), "input_bytes": len(wire), "artifact_sha256": sha(image),
              "image_sha256": sha(image), "runner_sha256": selection["observer_sha256"], "output_sha256": sha(buffer),
              "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                         "core_dumpable": False, "output_capacity": CAPACITY, "workspace_bytes": 0}}, "receipt original observer evidence differs")
    return inputs


def fixture_inputs(artifacts, source, native):
    paths = {source / "cargo_native_fd_link_receipt.rs": (HIA / "cargo_native_fd_link_receipt.rs").read_bytes()}
    build = decode((artifacts / "build.json").read_bytes())
    if not selected(build):
        return paths
    paths.update({source / name: (HIA / name).read_bytes() for name in INPUTS.values()})
    relative = ["backend.json", "selection.json", "kernel.json", "compilation.json", "kernel.image.bin", "observer.py", "observer-driver.py"]
    for name in build["toolchain"]["platform_components"]:
        relative.append(name + ".json")
        relative.append(name + ".binding")
        relative.extend("calls/" + name + suffix for suffix in (".input.bin", ".output.bin", ".request.json", ".receipt.json"))
    for name in relative:
        path = Path("native-fd-link-receipt") / name
        paths[native / path] = (artifacts / path).read_bytes()
    for suffix in (".o", ".input.bin"):
        paths[native / (AUXILIARY + suffix)] = (artifacts / (AUXILIARY + suffix)).read_bytes()
    return paths


def rejected_cases(directory, module, reject):
    """Rehash outer evidence so semantic refusals cannot rely on stale digests."""
    directory = Path(directory)
    parent = directory / "native-fd-link-receipt"
    paths = {"backend": parent / "backend.json", "recipe": parent / (module + ".json"),
             "binding": parent / (module + ".binding"),
             **{name: parent / "calls" / (module + suffix) for name, suffix in
                (("invocation", ".receipt.json"), ("request", ".request.json"),
                 ("packet", ".input.bin"), ("buffer", ".output.bin"))}}
    originals = {name: path.read_bytes() for name, path in paths.items()}
    record_hash = sha((directory / "build.json").read_bytes())
    receipt_hash = sha((directory / (module + ".link")).read_bytes())

    def check(label, change):
        values = {name: decode(originals[name]) for name in ("backend", "recipe", "invocation", "request")}
        values.update(packet=originals["packet"], buffer=originals["buffer"])
        change(values)
        try:
            for name in ("invocation", "request"):
                raw = ((json.dumps(values[name], sort_keys=True) if name == "request" else
                        json.dumps(values[name], indent=2, sort_keys=True)) + "\n").encode()
                paths[name].write_bytes(raw)
                values["recipe"][name + "_sha256"] = sha(raw)
            for name in ("packet", "buffer"):
                paths[name].write_bytes(values[name])
            recipe = (json.dumps(values["recipe"], indent=2, sort_keys=True) + "\n").encode()
            paths["recipe"].write_bytes(recipe)
            values["backend"]["recipe_" + module + "_sha256"] = sha(recipe)
            backend = (json.dumps(values["backend"], indent=2, sort_keys=True) + "\n").encode()
            paths["backend"].write_bytes(backend)
            paths["binding"].write_bytes(("codex.hia.native-fd-link-receipt-binding.v1\n"
                + "build_report_sha256=" + record_hash + "\nbackend_sha256=" + sha(backend)
                + "\nreceipt_sha256=" + receipt_hash + "\n").encode())
            reject("native-fd-receipt-rehashed-" + label)
        finally:
            for name, path in paths.items():
                path.write_bytes(originals[name])

    for key, value in [("budget_cpu_seconds", 11), ("budget_wall_seconds", 21),
            ("budget_address_bytes", 512 << 20), ("budget_stack_bytes", 16 << 20),
            ("budget_file_bytes", 32 << 20), ("budget_descriptors", 33),
            ("budget_core_bytes", 1), ("budget_core_dumpable", True),
            ("budget_maximum_input_bytes", CAPACITY + 1), ("budget_maximum_output_capacity", CAPACITY + 1),
            ("budget_workspace_bytes", 1), ("module_count", 0), ("inputs_unchanged", False),
            ("runtime_python", False), ("whole_native_delivery_qualified", True)]:
        check("backend-" + key, lambda v, k=key, x=value: v["backend"].__setitem__(k, x))
    for key, value in [("field_count", 29), ("output_capacity", CAPACITY + 1), ("workspace_bytes", 1),
                       ("output_bytes", 0), ("source_unchanged", False), ("status", "failed")]:
        check("recipe-" + key, lambda v, k=key, x=value: v["recipe"].__setitem__(k, x))
    for key, value in [("cpu_seconds", 11), ("address_bytes", 512 << 20), ("stack_bytes", 16 << 20),
                       ("output_capacity", CAPACITY + 1), ("workspace_bytes", 1), ("core_dumpable", True)]:
        check("observer-limit-" + key, lambda v, k=key, x=value: v["invocation"]["limits"].__setitem__(k, x))
    for key, value in [("abi_status", 1), ("core_u32", -1), ("result_u64", 1 << 32),
                       ("source_unchanged", False), ("runner_sha256", "0" * 64)]:
        check("observer-" + key, lambda v, k=key, x=value: v["invocation"].__setitem__(k, x))
    for key, value in [("capacity", CAPACITY + 1), ("workspace_size", 1), ("workspace_fill", 1)]:
        check("request-" + key, lambda v, k=key, x=value: v["request"].__setitem__(k, x))

    def altered_packet(values):
        values["packet"] = values["packet"][:-1] + bytes([values["packet"][-1] ^ 1])
        digest = sha(values["packet"])
        values["recipe"]["packet_sha256"] = digest
        values["request"]["source_sha256"] = digest
        values["invocation"].update(input_sha256=digest, source_sha256=digest)

    def altered_tail(values):
        values["buffer"] = values["buffer"][:-1] + b"\0"
        digest = sha(values["buffer"])
        values["recipe"]["output_buffer_sha256"] = digest
        values["invocation"]["output_sha256"] = digest

    check("captured-fields", altered_packet)
    check("untouched-tail", altered_tail)
