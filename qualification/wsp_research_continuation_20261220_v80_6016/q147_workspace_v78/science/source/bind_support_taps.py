"""SOURCE_ONLY: saved proof/state binding. No H, coefficient, law or gap arithmetic."""
import hashlib
import json
import os
import stat
import struct
import zlib
from tap_exact import need
from observable_taps import read_world_json

PROOF_KEY = "wsp601614-q147-multirow-ipm-farkas-20261221-v1"
AGGREGATE_STATUS = "EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION"
INDEPENDENT_STATUS = "INDEPENDENT_ORIGINAL_BYTE_FARKAS_CHECK_COMPLETE"
PRIMARY_STATUS = "EXACT_NONNEGATIVE_SUPPORT_READY"
MAX_FILE, MAX_WORLD, MAX_WORLD_TOTAL = 2 << 20, 1 << 20, 16 << 20

def identity(pin):
    return {k: pin[k] for k in ("bytes", "sha256")}

def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "unique metadata key")
            out[key] = value
        return out
    def bad(token):
        raise ValueError("nonfinite metadata JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=str, parse_constant=bad)

def read_exact(path, pin):
    need(type(path) is str and os.path.isabs(path)
         and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= MAX_FILE,
         "fixed absolute bounded input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"],
             "regular original input of declared extent")
        chunks, remaining = [], st.st_size
        while remaining:
            part = os.read(fd, min(65536, remaining))
            need(bool(part), "complete bounded read")
            chunks.append(part); remaining -= len(part)
        need(not os.read(fd, 1), "input did not grow")
        raw = b"".join(chunks)
        need(hashlib.sha256(raw).hexdigest() == pin["sha256"], "whole original SHA")
        need(os.fstat(fd).st_size == st.st_size, "same ending input extent")
        return raw
    finally:
        os.close(fd)

class Bound:
    """Outer entry must pin manifest, selection and source bytes before this constructor."""
    def __init__(self, manifest, selection, checkpoint, count):
        self.manifest, self.selection = manifest, selection
        self.checkpoint, self.count = checkpoint, count
        self.raw, self.cache, self.world_bytes = {}, {}, 0
        need(manifest["schema"] == "Q147-support-feature-source-only-input-bytes-v1"
             and manifest["file_count"] == 236 and manifest["bytes"] == 2825968,
             "fixed restored input manifest")
        need(type(manifest["inputs"]) is dict and len(manifest["inputs"]) == 236,
             "all original input roles")
        categories = {}
        for role, pin in sorted(manifest["inputs"].items()):
            checkpoint("input_bytes", len(self.raw))
            self.raw[role] = read_exact(pin["path"], pin)
            category = role.split("/", 1)[0]
            categories[category] = categories.get(category, 0)+1
        total = sum(len(v) for v in self.raw.values())
        need(total == 2825968 and categories ==
             {"world":61, "weight":99, "group":62, "proof":8, "producer":3, "afteronly":3},
             "closed original role and byte inventory")
        count["input_files_hashed"], count["input_bytes_hashed"] = 236, total
        need(len(manifest["original_sources"]) == 8, "eight original semantic sources")
        for name, pin in sorted(manifest["original_sources"].items()):
            checkpoint("source_bytes", name)
            read_exact(pin["path"], pin)
        count["original_source_files_hashed"] = 8
        self._proof()
        self._axes()
        self._rows()

    def pin(self, role):
        return self.manifest["inputs"][role]

    def obj(self, role):
        if role not in self.cache:
            self.cache[role] = strict_json(self.raw[role])
        return self.cache[role]

    def _proof(self):
        parent = self.obj("proof/PROCESS_RECEIPT.json")
        result = self.obj("proof/RESULT.json")
        entry = self.obj("proof/ENTRY_RESULT.json")
        index = self.obj("proof/OUTPUT_INDEX.json")
        self.independent = self.obj("proof/INDEPENDENT_FARKAS_RESULT.json")
        primary = self.obj("proof/PRIMARY_EXACT_REFINEMENT_RESULT.json")
        need(parent["scientific_key"] == result["key"] == entry["key"] == PROOF_KEY,
             "one completed IPM proof identity")
        need(parent["overall_passed"] is True and parent["scientific_completed"] is True
             and parent["collection_complete"] is True
             and parent["full_scientific_manifest_verified"] is True
             and parent["child_returncode"] == 0 and not parent["errors"]
             and not parent["timeout"] and not parent["unknown_launch_outcome"],
             "complete original parent")
        need(result["scientific_completed"] is True and result["runtime_qualified"] is True
             and not result["errors"] and not result["denied_events"]
             and result["output_poisoned"] is False, "complete original science")
        need(entry["entry_exit_code"] == 0 and entry["scientific_completed"] is True
             and not entry["errors"] and not entry["runtime_denials"]
             and entry["is_independent_watchdog"] is False, "original child entry")
        need(identity(entry["result"]) == identity(self.pin("proof/RESULT.json"))
             and identity(result["output_index"]) == identity(self.pin("proof/OUTPUT_INDEX.json")),
             "actual entry/result/index chain")
        retained = {r["relative_path"]:r for r in parent["retained_outputs"]}
        files = {r["name"]:r for r in index["files"]}
        need(len(retained) == len(parent["retained_outputs"])
             and len(files) == len(index["files"]) and index["poisoned"] is False,
             "unique complete original output inventories")
        for role, pin in self.manifest["inputs"].items():
            if role.startswith(("weight/", "group/")):
                name = os.path.basename(pin["path"])
            elif role.startswith("proof/") and not role.endswith("PROCESS_RECEIPT.json"):
                name = role.split("/", 1)[1]
            else:
                continue
            need(identity(retained["scientific/"+name]) == identity(pin),
                 "parent binds every reused scientific object")
            if name not in ("RESULT.json", "ENTRY_RESULT.json", "OUTPUT_INDEX.json"):
                need(identity(files[name]) == identity(pin), "scientific index binds reused object")
        proof = self.independent
        need(result["report"]["status"] == AGGREGATE_STATUS
             and result["report"]["independent"] == proof
             and result["report"]["primary_exact_refinement"] == primary,
             "same original aggregate and separately retained proof objects")
        need(proof["status"] == INDEPENDENT_STATUS
             and proof["independent_all147_adjoints_zero"] is True
             and proof["normalization_exact"] == "1"
             and proof["layers"]["O"]["g_sign"] == 1
             and proof["layers"]["O"]["closed_tau_zero_projection_excluded"] is True,
             "saved exact original-margin obstruction")
        need(primary["status"] == PRIMARY_STATUS
             and primary["full_column_rank"] is True
             and primary["rank"] == primary["columns"] == 99
             and len(primary["completed_pivots"]) == 99
             and primary["negative_exact_rows"] == []
             and primary["exact_zero_rows_removed_from_same_solution"] == []
             and primary["exact_positive_support"] == proof["positive_support"]
             and len(proof["positive_support"]) == len(proof["support_identity_references"]) == 99,
             "same saved positive support and existing rank evidence")
        self.count["existing_proof_recomputed"] = False

    def _axes(self):
        cases_obj = self.obj("producer/cases")
        self.cases = cases_obj["cases"]
        original = self.obj("producer/original_binding")
        locators = self.obj("producer/locators")["rows"]
        axis = self.obj("proof/ORIGINAL_CASE_AXIS.json")
        need(cases_obj["Fresh6_read"] is False
             and len(self.cases) == len(locators) == len(axis["cases"]) == 177,
             "original exposed 177-world axis only")
        need(identity(original["cases_pin"]) == identity(self.pin("producer/cases"))
             == identity(axis["source_pins"]["cases"])
             and identity(axis["source_pins"]["original_binding"]) ==
                 identity(self.pin("producer/original_binding")),
             "original producer and saved proof bind cases bytes")
        sources = self.manifest["original_sources"]
        for name, pin in original["original_sources"].items():
            need(identity(pin) == identity(sources[name]), "original task/value source")
        for role, name in (("support_contract", "support_contract.py"),
                           ("compile_same_q147_rows", "compile_same_q147_rows.py")):
            need(identity(axis["source_pins"][role]) == identity(sources[name]),
                 "original group construction source")
        inventory = {r["name"]:r for r in original["inventory"]}
        need(len(inventory) == len(original["inventory"]), "unique original input inventory")
        selection = self.selection
        need(selection["schema"] == "Q147-saved99-support-all-members-feature-selection-v1"
             and selection["Fresh6_read"] is False
             and selection["selection_only_from_saved_positive_support"] is True
             and selection["support_rows"] == 99 and selection["unique_states"] == 129
             and selection["world_count"] == 61, "pre-frozen metadata-only selection")
        worlds = selection["worlds"]
        need(len(worlds) == 61 and [w["ordinal"] for w in worlds] ==
             sorted({w["ordinal"] for w in worlds}), "fixed ascending world order")
        self.worlds = {}
        for world in worlds:
            ordinal = world["ordinal"]
            need(type(ordinal) is int and 0 <= ordinal < 177, "original ordinal")
            case, old, loc = self.cases[ordinal], axis["cases"][ordinal], locators[ordinal]
            for key in ("case_id", "source_group", "states", "root"):
                need(world[key] == case[key] == old[key] == loc[key], "one original world axis")
            need(old["ordinal"] == loc["ordinal"] == ordinal and case["root"] == 0
                 and case["original_exposure"] == loc["original_exposure"] == "already_exposed",
                 "unchanged development exposure and root")
            pin = self.pin(world["input_role"])
            need(world["input_role"] == "world/%03d" % ordinal
                 and world["original_world"] == case["world"]
                 and identity(case["world"]) == identity(old["world"])
                 == identity(loc["world"]) == identity(inventory[case["world"]["name"]])
                 == identity(pin), "one complete original world object")
            chosen = world["selected_states"]
            need(type(chosen) is list and chosen == sorted(set(chosen))
                 and all(type(s) is int and 0 <= s < case["states"] for s in chosen),
                 "pre-frozen state selection")
            self.worlds[ordinal] = world

    def _rows(self):
        self.rows = self.selection["rows"]
        proof = self.independent
        need(len(self.rows) == 99 and [r["original_row"] for r in self.rows] ==
             proof["positive_support"], "same original support order")
        need(self.rows == self.obj("afteronly/SUPPORT_99_SEMANTIC_COMPOSITION.json")
             ["all_99_original_row_metadata"], "same saved semantic rows")
        self.weight_objects = []
        members_seen, old_groups = set(), set()
        old_count = new_count = occurrences = incidences = 0
        expected = {i:set(w["selected_states"]) for i,w in self.worlds.items()}
        got = {i:set() for i in self.worlds}
        for position, (row, pref) in enumerate(zip(self.rows, proof["support_identity_references"])):
            self.checkpoint("row_identity", position)
            ref = row["original_identity_reference"]
            need(pref["original_row"] == row["original_row"]
                 and pref["original_strict"] == row["O_original_strict"]
                 and pref["identity_reference"] == ref, "independent proof original row")
            weight = self.obj("weight/%03d" % position)
            need(weight["support_position"] == position
                 and weight["original_row"] == row["original_row"], "same saved exact weight")
            self.weight_objects.append(weight)
            members = row["all_bound_members"]
            need(members and len({(m["ordinal"],m["state"]) for m in members}) == len(members),
                 "unique complete members of one row")
            if row["role"] == "old_original":
                old_count += 1
                name = ref["membership_context"]["name"]
                group = self.obj("group/"+name)
                need(identity(self.pin("group/"+name)) == identity(ref["membership_context"])
                     and group["membership_matches_original_producer"] is True
                     and group["origin"] == ref["origin"]
                     and group["group_index"] == ref["group_index"]
                     and [[m["ordinal"],m["state"]] for m in members] ==
                         group["members_as_original_case_ordinal_and_state"],
                     "all old alias members instead of an arbitrary representative")
                need(ref["role"] == "old_original"
                     and ref["witness"] == row["target_or_witness"]
                     and ref["competitor"] == row["opponent"],
                     "original old-row action incidence")
                # The complete ref already equals the pinned independent proof ref.
                # Joint active row and pre-filter comparison ordinal are separate
                # axes: compile_same_q147_rows filters constants and concatenates
                # 8865 old33 with 4300 fresh16 active rows. OriginMap reads the
                # original comparison ordinal from saved.ids at the joint row.
                origin = ref["origin"]
                joint_row, comparison = row["original_row"], ref["original_comparison_row"]
                need(type(origin) is int and origin in (0, 1)
                     and type(joint_row) is int and type(comparison) is int
                     and ((origin == 0 and 0 <= joint_row < 8865
                           and 0 <= comparison < 19959)
                          or (origin == 1 and 8865 <= joint_row < 13165
                              and 0 <= comparison < 10322)),
                     "original joint active row and separate pre-filter comparison namespaces")
                old_groups.add(name)
            else:
                new_count += 1
                need(row["role"] == ref["role"] == "new_root" and len(members) == 1
                     and ref["target"] == row["target_or_witness"]
                     and ref["opponent"] == row["opponent"]
                     and (ref["ordinal"],ref["state"]) ==
                         (members[0]["ordinal"],members[0]["state"]),
                     "new original root-closure action incidence")
            target, opponent = row["target_or_witness"], row["opponent"]
            need(type(target) is int and type(opponent) is int
                 and target in range(6) and opponent in range(6) and target != opponent
                 and target not in (0,3) and opponent not in (0,3),
                 "saved six-action comparison with no STOP/Q3 incidence")
            incidences += int(target in (1,2))+int(opponent in (1,2))
            for member in members:
                ordinal, state = member["ordinal"], member["state"]
                world = self.worlds[ordinal]
                need(member["case_id"] == world["case_id"]
                     and member["source_group"] == world["source_group"]
                     and identity(member["world_pin"]) == identity(self.pin(world["input_role"]))
                     and member["is_original_root"] == (state == world["root"]),
                     "original member identity")
                got[ordinal].add(state); members_seen.add((ordinal,state)); occurrences += 1
        need(old_count == 62 and new_count == 37 and len(old_groups) == 62
             and occurrences == len(members_seen) == 129 and incidences == 147 and got == expected,
             "complete frozen support/member/action cardinalities")
        self.count.update(metadata_support_rows_bound=99, metadata_worlds_bound=61,
                          metadata_states_bound=129)

    def world(self, ordinal):
        record = self.worlds[ordinal]
        self.checkpoint("world_decompression", ordinal)
        raw = self.raw[record["input_role"]]
        need(raw[:3] == b"\x1f\x8b\x08", "original gzip magic")
        decoder = zlib.decompressobj(16+zlib.MAX_WBITS)
        body = decoder.decompress(raw, MAX_WORLD+1)
        need(len(body) <= MAX_WORLD and decoder.eof
             and not decoder.unconsumed_tail and not decoder.unused_data,
             "one complete bounded gzip stream")
        need(len(body) == struct.unpack("<I",raw[-4:])[0], "original full gzip extent")
        self.world_bytes += len(body)
        need(self.world_bytes <= MAX_WORLD_TOTAL, "fixed cumulative decode extent")
        self.count["world_gzip_decodes"] = self.count.get("world_gzip_decodes",0)+1
        self.count["world_uncompressed_bytes"] = self.world_bytes
        obj = read_world_json(body)
        self.count["world_JSON_parses"] = self.count.get("world_JSON_parses",0)+1
        need(type(obj) is dict and set(obj) == {"masks","public","raw_laws","root","states"}
             and type(obj["states"]) is list and type(obj["masks"]) is list
             and len(obj["states"]) == len(obj["masks"]) == record["states"]
             and obj["root"] == record["root"] == 0
             and obj["public"]["id"] == self.cases[ordinal]["public_id"],
             "unchanged complete original world schema")
        for state in record["selected_states"]:
            mask = obj["masks"][state]
            need(type(mask) is list and len(mask) == 6
                 and all(type(v) is bool for v in mask) and any(mask),
                 "selected original legal mask")
        return obj
