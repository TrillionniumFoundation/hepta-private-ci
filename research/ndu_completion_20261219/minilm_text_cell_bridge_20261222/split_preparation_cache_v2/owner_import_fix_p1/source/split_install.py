"""Create original complete workspace/cache and exact shared split source namespace."""
from pathlib import Path
import os
import stat
from split_prepare_io import ROOT, SOURCE, LICENSE, need, pin, stamp, decode, complete_H, verify_content
from split_materials import MATERIAL_PIN
from split_pack import Archive, CopySink

MAP_PIN = {"bytes": 4963, "sha256":
    "bb379153ddeb82551f762e2c7df3afab509b4a29089355fff85edaf6dd2e168d"}
FIXED_BUNDLE_PIN = {"bytes": 2288240, "sha256":
    "7c37e3eb11ada95e56aa3f0a298cb15dff747549bafc8ddc61e229d2696b52fd"}
NUMERIC_FILES = (
    "qualification/memory-cell-v6/v6/__init__.py",
    "qualification/memory-cell-v6/v6/encoder.py",
    "qualification/memory-cell-v6/v6/minilm_text_frontend.py",
    "qualification/memory-cell-v6/v6/minilm_text_real_checks.py",
)


def locate_input(io, materials, cfg):
    accepted = cfg["accepted_locate"]
    complete_H(accepted["H"])
    path = ROOT / "prepare_inputs_v1" / ("LOCATE." + cfg["host"] + ".json")
    value, row, _ = io.json(path, accepted["pin"], 32 << 20)
    need(value["schema"] == "hepta.minilm.split-material-location.v1"
         and value["complete"] is True and value["first_error"] is None
         and value["cleanup_errors"] == [] and value["host"] == cfg["host"]
         and value["scope"] == materials.scope and value["material_pin"] == MATERIAL_PIN,
         "accepted_complete_fixed_local_inventory")
    need(set(value["files"]).isdisjoint(value["missing"])
         and set(value["files"]) | set(value["missing"]) == set(materials.by_path)
         and len(value["missing"]) == len(set(value["missing"])),
         "local_and_missing_exact_partition")
    materials.inputs["accepted_locate"] = {"path": str(path), **row}
    return value


def common_input(io, cfg, materials, small):
    path = ROOT / "prepare_inputs_v1/COMMON_INSTALL.json"
    value, row, raw = io.json(path, cfg["common_install_pin"], 8 << 20)
    source_map, map_row, _ = io.json(SOURCE / "SOURCE_MAP.template.json", MAP_PIN, 65536)
    need(value["schema"] == "hepta.minilm.split-common-install.v1"
         and value["host"] == cfg["host"]
         and value["source_root"] == str(ROOT / "source_v1")
         and type(value["source_publication"]) is str
         and len(value["source_publication"]) == 40,
         "Root_frozen_common_source_installation")
    fixed_bundle, fixed_row, _ = io.json(SOURCE / "COMMON_FIXED_BUNDLE.json",
                                         FIXED_BUNDLE_PIN, 4 << 20)
    need(fixed_bundle["schema"] == "hepta.minilm.split-common-fixed-bundle.v1"
         and fixed_bundle["count"] == 21 and fixed_bundle["bytes"] == 2129306
         and value["fixed_source_bundle_pin"] == FIXED_BUNDLE_PIN,
         "frozen_twenty_one_source_bundle")
    need(set(value["source_files"]) == {"HOST_EPOCHS.json", "TOOL_PLAN.desktop.json",
                                        "OWNER_RUNTIME.desktop.json"},
         "only_three_Root_actual_source_descriptors")
    all_source = dict(fixed_bundle["files"])
    need(not set(all_source) & set(value["source_files"]), "new_descriptor_names")
    all_source.update(value["source_files"])
    fixed = {r["name"]: r for r in source_map["files"]}
    need(len(fixed) == len(all_source) == 24
         and set(fixed) == set(all_source), "exact_twenty_four_source_members")
    source = {}
    for name, f in all_source.items():
        need(Path(name).name == name and f["encoding"] == "utf-8", "flat_source_member")
        data = f["content"].encode("utf-8")
        need(len(data) <= 4 << 20 and pin(data) == f["pin"], "full_common_source_pin")
        if fixed[name]["sha256"] is not None:
            need(f["pin"] == {k: fixed[name][k] for k in ("bytes", "sha256")},
                 "unchanged_known_twenty_one_source_bytes")
        else:
            need(name in ("HOST_EPOCHS.json", "TOOL_PLAN.desktop.json",
                          "OWNER_RUNTIME.desktop.json") and len(data) <= 65536,
                 "only_three_actual_source_descriptors")
        source[name] = data
    freeze_raw = value["freeze"]["content"].encode("utf-8")
    need(pin(freeze_raw) == value["freeze"]["pin"] and len(freeze_raw) <= 65536,
         "actual_common_freeze_bytes")
    freeze = decode(freeze_raw)
    need(freeze["schema"] == "hepta.minilm.qualification-freeze.v1"
         and freeze["source_root"] == str(ROOT / "source_v1")
         and freeze["files"] == {k: pin(v) for k, v in source.items()},
         "actual_freeze_exact_common_members")
    epochs = decode(source["HOST_EPOCHS.json"])
    stage = "build" if cfg["host"] == "desktop" else "integration"
    host = epochs["hosts"][stage]
    need(host["ready"] is True and host["host_alias"] == cfg["host"]
         and host["hostname"] == os.uname().nodename and host["machine"] == "x86_64",
         "actual_host_epoch_selected_before_copy")
    complete_H(host["observation_H"])
    profile_name = ("COMPILER_PROFILE.desktop.actual.json" if stage == "build"
                    else "COMPILER_PROFILE.rog.actual.json")
    profile = value["compiler_profile"]
    profile_raw = profile["content"].encode("utf-8")
    need(profile["name"] == profile_name and len(profile_raw) <= 1 << 20
         and pin(profile_raw) == profile["pin"] == host["compiler_profile_pin"],
         "original_raw_profile_for_selected_host")
    profile_value = decode(profile_raw)
    need(profile_value["schema"] == "ndu.owner.compiler-profile.v1"
         and len(profile_value["rows"]) == 97, "original_compiler_profile_schema")
    extra = {profile_name: profile_raw}
    if cfg["host"] == "rog":
        binding = value["numeric_binding"]
        binding_raw = binding["content"].encode("utf-8")
        need(pin(binding_raw) == binding["pin"] and len(binding_raw) <= 1 << 20,
             "Root_accepted_original_numeric_binding_bytes")
        extra["NUMERIC_BINDING.actual.json"] = binding_raw
    else:
        need(value["numeric_binding"] is None, "desktop_no_numeric_install_or_import")
    compiled = []
    for name, data in source.items():
        if name.endswith(".py"):
            compile(data, str(ROOT / "source_v1" / name), "exec", dont_inherit=True)
            compiled.append("source_v1/" + name)
    for name in NUMERIC_FILES:
        key = "checkout_v1/" + name
        data = small[key]
        verify_content(materials.by_path[key], data)
        compile(data, str(ROOT / key), "exec", dont_inherit=True)
        compiled.append(key)
    need(len(compiled) == 18 and sum(map(len, source.values())) <= 2325914,
         "all_eighteen_Python_sources_compile_before_first_destination_write")
    materials.inputs["COMMON_INSTALL"] = {"path": str(path), **row}
    materials.inputs["SOURCE_MAP.template.json"] = map_row
    materials.inputs["COMMON_FIXED_BUNDLE.json"] = fixed_row
    return source, freeze_raw, extra, compiled


def inventory(io, materials):
    names, dirs = set(), 0
    for top in ("checkout_v1", "cargo_home"):
        expected = {k for k in materials.by_path if k.startswith(top + "/")}
        if not expected:
            need(not os.path.lexists(ROOT / top), "workspace_only_does_not_create_cache")
            continue
        for directory, subdirs, files in os.walk(ROOT / top, followlinks=False):
            io.check()
            dirs += 1
            need(dirs <= 8192, "fixed_destination_directory_cap")
            for name in subdirs:
                need(not stat.S_ISLNK(io.meta(Path(directory) / name).st_mode),
                     "no_destination_directory_symlink")
            for name in files:
                key = (Path(directory) / name).relative_to(ROOT).as_posix()
                need(key in expected and key not in names, "exact_destination_inventory")
                names.add(key)
    need(names == set(materials.by_path), "complete_original_material_inventory")
    return len(names)


def install(io, materials, cfg, record):
    local = locate_input(io, materials, cfg)
    materials.attach_git(cfg["accepted_git_export"])
    wanted_small = {"checkout_v1/" + name for name in NUMERIC_FILES}
    small, selected = {}, {}
    for name, source in local["files"].items():
        row, raw = materials.source_read(materials.by_path[name], source["source"])
        verify_content(materials.by_path[name], raw)
        need(row == {k: source[k] for k in ("pin", "metadata")},
             "local_source_fresh_whole_reattachment")
        selected[name] = source
        if name in wanted_small:
            small[name] = raw
    record["local_reused_count"] = len(selected)
    record["transported_count"] = len(local["missing"])
    archive = None
    if local["missing"]:
        accepted = cfg["accepted_pack"]
        complete_H(accepted["H"])
        archive = Archive(io, ROOT / "received_material_parts_v1/PACK.json",
                          accepted["pin"], 454337778, 12773)
        need(archive.value["boundary"] == {
                 "kind": "fixed_material_subset", "material_pin": MATERIAL_PIN,
                 "scope": materials.scope, "requested_locate_pin": cfg["accepted_locate"]["pin"]},
             "transport_exact_requested_missing_set")
        archive.bind_specs({k: materials.by_path[k] for k in local["missing"]})
        small.update(archive.scan(wants=wanted_small & set(local["missing"])))
    else:
        need(cfg["accepted_pack"] is None, "zero_missing_requires_no_transport")
    source, freeze_raw, extra, compiled = common_input(io, cfg, materials, small)
    record["compile_only"] = compiled
    for path in ("source_v1", "checkout_v1"):
        need(not os.path.lexists(ROOT / path), "create_only_destination:" + path)
    if materials.scope == "all":
        need(not os.path.lexists(ROOT / "cargo_home"), "create_only_private_cache")
    for name in extra:
        need(not os.path.lexists(ROOT / name), "create_only_actual_profile_or_binding")
    for forbidden in ("build_run_v1", "integration_run_v1",
                      "AUTH_build_v1.json", "AUTH_integration_v1.json"):
        need(not os.path.lexists(ROOT / forbidden), "no_early_science_or_AUTH")
    io.new_dir(ROOT / "source_v1")
    io.new_dir(ROOT / "checkout_v1")
    if materials.scope == "all":
        io.new_dir(ROOT / "cargo_home")
    record["outputs"] = {}
    for name, selected_source in selected.items():
        spec = materials.by_path[name]
        row, raw = materials.source_read(spec, selected_source["source"])
        verify_content(spec, raw)
        need(row == {k: selected_source[k] for k in ("pin", "metadata")},
             "local_full_source_equal_during_copy")
        dest = (io.symlink(ROOT / name, raw) if spec["mode"] == "120000"
                else io.put(ROOT / name, raw, 0o755 if spec["mode"] == "100755" else 0o644))
        record["outputs"][name] = {"pin": dest["pin"], "metadata": dest["metadata"]}
    if archive is not None:
        sink = CopySink(io, ROOT, {k: materials.by_path[k] for k in local["missing"]})
        try:
            archive.scan(sink=sink)
        except BaseException as exc:
            sink.close_partial(exc)
            raise
        record["outputs"].update(sink.outputs)
    for name, data in source.items():
        row = io.put(ROOT / "source_v1" / name, data, 0o600)
        record["outputs"]["source_v1/" + name] = {"pin": row["pin"], "metadata": row["metadata"]}
    row = io.put(ROOT / "source_v1/SOURCE_FREEZE.json", freeze_raw, 0o600)
    record["outputs"]["source_v1/SOURCE_FREEZE.json"] = {"pin": row["pin"], "metadata": row["metadata"]}
    for name, data in extra.items():
        row = io.put(ROOT / name, data, 0o600)
        record["outputs"][name] = {"pin": row["pin"], "metadata": row["metadata"]}
    record["material_inventory_count"] = inventory(io, materials)
    for name, before in record["outputs"].items():
        if name == LICENSE:
            after, _ = io.link(ROOT / name)
        else:
            after, _ = io.read(ROOT / name, max(before["pin"]["bytes"], 1))
        need(after == before, "all_destination_full_after:" + name)
    for name, selected_source in selected.items():
        row, raw = materials.source_read(materials.by_path[name], selected_source["source"])
        verify_content(materials.by_path[name], raw)
        need(row == {k: selected_source[k] for k in ("pin", "metadata")},
             "local_source_third_whole_check:" + name)
    if archive is not None:
        archive.final_inputs()
    materials.unchanged_inputs()
    record["qualification_source_freeze"] = pin(freeze_raw)
    record["source_unchanged"] = True
    record["destination_full_readback"] = True
    record["AUTH_files_created"] = 0
    record["scientific_operations"] = 0
