"""Fixed sources/cache: exact content selection, never fetch or read credentials."""
from pathlib import Path
from hashlib import sha1, sha256
import os
import stat
import errno
from split_prepare_io import ROOT, SOURCE, LICENSE, need, pin, relative, verify_content

MATERIAL_PIN = {"bytes": 2397576, "sha256":
    "0da467baba49819eae2b2f63d164b6e6c2e037a6d18bc8366f8c03ed35086a84"}
DELTA_PIN = {"bytes": 189280, "sha256":
    "50efd315594655df9e7287abc395c8223a1cf082f0acacbec29e1b3edb4fe9e0"}
PAIR_PIN = {"bytes": 6302, "sha256":
    "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"}
WORKSPACES = (
    str(ROOT / "checkout_v1"),
    "/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1/run_v1/workspace",
    "/home/qian-qi/.cache/ndu-mm384-282018-v2/checkout_v1",
)
CACHES = (
    "/home/qian-qi/.cargo",
    "/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1/run_v1/cargo_home",
    "/home/qian-qi/.cache/ndu-mm384-282018-v2/cargo_home",
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home",
)


class UnusableSource(Exception):
    def __init__(self, status, metadata):
        self.status, self.metadata = status, metadata


def same_content(spec, raw):
    return (len(raw) == spec["bytes"]
            and (spec["sha256"] is None or sha256(raw).hexdigest() == spec["sha256"])
            and (spec["git_blob"] is None or sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == spec["git_blob"]))


class Materials:
    def __init__(self, io, scope):
        need(scope in ("all", "workspace"), "fixed_material_scope")
        self.io, self.scope, self.inputs = io, scope, {}
        catalog, row, raw = io.json(SOURCE / "MATERIALS.json", MATERIAL_PIN, 4 << 20)
        self.inputs["MATERIALS.json"] = row
        need(catalog["schema"] == "hepta.minilm.split-fixed-materials.v1"
             and catalog["root"] == str(ROOT) and len(catalog["files"]) == 12773,
             "fixed_catalog_identity")
        all_files = catalog["files"]
        need([f["path"] for f in all_files] == sorted(f["path"] for f in all_files)
             and len({f["path"] for f in all_files}) == 12773
             and sum(f["bytes"] for f in all_files) == 454337778,
             "fixed_catalog_count_and_total")
        for f in all_files:
            relative(f["path"])
            need(set(f) == {"path", "bytes", "mode", "git_blob", "sha256"}
                 and f["mode"] in ("100644", "100755", "120000")
                 and type(f["bytes"]) is int and 0 <= f["bytes"] <= 41746216,
                 "bounded_material_row")
            if f["path"].startswith("checkout_v1/"):
                need(type(f["git_blob"]) is str and len(f["git_blob"]) == 40,
                     "source_Git_identity")
            else:
                need(f["path"].startswith("cargo_home/") and f["git_blob"] is None
                     and type(f["sha256"]) is str and len(f["sha256"]) == 64,
                     "cache_whole_identity")
        source = [f for f in all_files if f["path"].startswith("checkout_v1/")]
        cache = [f for f in all_files if f["path"].startswith("cargo_home/")]
        need(len(source) == 10505 and sum(f["bytes"] for f in source) == 110829486
             and len(cache) == 2268 and sum(f["bytes"] for f in cache) == 343508292,
             "unaltered_original_material_totals")
        self.files = all_files if scope == "all" else source
        self.by_path = {f["path"]: f for f in self.files}
        delta, row, raw = io.json(SOURCE / "SOURCE_DELTA_BUNDLE.json", DELTA_PIN, 1 << 20)
        self.inputs["SOURCE_DELTA_BUNDLE.json"] = row
        need(delta["schema"] == "hepta.minilm.qualification-source-delta.v1"
             and len(delta["files"]) == 17, "original_seventeen_delta_files")
        self.embedded = {}
        for item in delta["files"]:
            key = "checkout_v1/" + item["path"]
            need(key in self.by_path and key not in self.embedded
                 and item["encoding"] == "utf-8", "fixed_embedded_source_path")
            value = item["content"].encode("utf-8")
            verify_content(self.by_path[key], value)
            need(pin(value) == {"bytes": item["bytes"], "sha256": item["sha256"]}
                 and self.by_path[key]["git_blob"] == item["blob_sha"], "embedded_original_pin")
            self.embedded[key] = value
        pairs, row, raw = io.json(SOURCE / "CACHE_LINK_PAIRS.json", PAIR_PIN, 65536)
        self.inputs["CACHE_LINK_PAIRS.json"] = row
        need(len(pairs["pairs"]) == 10, "ten_fixed_cache_pair_exceptions")
        self.pairs = {p["primary"]: p for p in pairs["pairs"]}
        self.git_raw, self.git_row, self.git_path, self.git_index = None, None, None, {}

    def attach_git(self, accepted):
        """Consume one already completed exact cat-file batch, not an arbitrary slice index."""
        if accepted is None:
            return
        from split_prepare_io import complete_H
        need(self.scope in ("all", "workspace"), "workspace_git_scope")
        complete_H(accepted["H"])
        path = ROOT / "git_export_v1" / "RESULT.json"
        value, result_row, _ = self.io.json(path, accepted["result_pin"], 8 << 20)
        need(value["schema"] == "hepta.minilm.split-git-export.v1"
             and value["complete"] is True and value["first_error"] is None
             and value["cleanup_errors"] == [] and value["Owner_complete"] is True
             and value["material_pin"] == MATERIAL_PIN
             and value["git_blob_requests"] == 10505, "accepted_readonly_git_export")
        out = ROOT / "git_export_v1" / "commands" / "cat_file.stdout.bin"
        row, raw = self.io.read(out, 128 << 20, keep=True)
        need(row == value["stdout"], "whole_original_git_stdout")
        offset, index = 0, {}
        for spec in (x for x in self.files if x["path"].startswith("checkout_v1/")):
            end = raw.find(b"\n", offset, offset + 128)
            need(end >= offset, "cat_file_complete_header")
            header = raw[offset:end].decode("ascii")
            offset = end + 1
            if header == spec["git_blob"] + " missing":
                continue
            need(header == spec["git_blob"] + " blob " + str(spec["bytes"]),
                 "cat_file_exact_object_header")
            data = raw[offset:offset + spec["bytes"]]
            verify_content(spec, data)
            need(raw[offset + spec["bytes"]:offset + spec["bytes"] + 1] == b"\n",
                 "cat_file_exact_separator")
            index[spec["path"]] = (offset, spec["bytes"])
            offset += spec["bytes"] + 1
        need(offset == len(raw), "no_cat_file_trailing_records")
        self.git_raw, self.git_row, self.git_path, self.git_index = raw, row, out, index
        self.inputs["git_RESULT"] = {"path": str(path), **result_row}
