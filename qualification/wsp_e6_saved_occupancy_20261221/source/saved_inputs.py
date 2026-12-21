"""Read only the original pinned fixed177 inputs and the two saved endpoints."""
from pathlib import Path, PurePosixPath
import gzip, io, json, stat, zipfile
from value_io import need, checked_file, sha

R3_SHA = "90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff"
E6_SHA = "e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4"
CORE_SHA = "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
LAWS = ("independent", "learned")
ARMS = ("reference_r3", "candidate")
SERIALIZED_VALUE_ARMS = {"reference_r3": "reference_r3", "candidate": "support1_candidate"}


def verify_value_header(v, arm, cid, law, root, n):
    need(arm in SERIALIZED_VALUE_ARMS and set(v) == {"case_id", "arm", "law", "root", "values_exact"}
         and v["case_id"] == cid and v["arm"] == SERIALIZED_VALUE_ARMS[arm]
         and v["law"] == law and v["root"] == root and len(v["values_exact"]) == n,
         "same complete exact saved value vector and original serialized arm")


def decode(raw, name):
    return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)


class SavedInputs:
    def __init__(self, protocol):
        self.protocol = protocol
        self.read_pins = {}
        failed = json.loads(self.read(protocol["previous_failed_attempt"]["result"]))
        need(failed["scientific_completed"] is False and failed["cost"]["occupancy_forward_passes_started"] == 0
             and failed["cost"]["saved_Bellman_residual_rows"] == 0, "retained v1 failure before new recurrence")
        need(sha(self.read(protocol["value_serialization_source_pin"])) == "8ce01eeee7be837562cb8c777323a1cfba455edec5736cc96c887f1fc11d3767",
             "exact original candidate value serialization source")
        pins = protocol["input_pins"]
        objects = {k: json.loads(self.read(v)) for k, v in pins.items() if k != "original_bundle"}
        binding = self.binding = objects["binding"]
        self.results = {"reference_r3": objects["r3_result"], "candidate": objects["e6_result"]}
        old, new = self.results["reference_r3"], self.results["candidate"]
        need(old["scientific_completed"] is True and old["status"] == "COMPLETE_DIAGNOSTIC_PREVIOUS_REJECTIONS_RETAINED", "original R3 run completed")
        need(new["scientific_completed"] is True and new["finalization_complete"] is True and new["status"] == "COMPLETE_FIXED177_SINGLE_CANDIDATE_DIAGNOSTIC", "original e6 run completed")
        need(old["models"]["reference_r3"]["sha256"] == R3_SHA and new["candidate"]["sha256"] == E6_SHA, "fixed actual endpoints")
        for arm, role, result_role in (("reference_r3", "r3_parent", "r3_result"), ("candidate", "e6_parent", "e6_result")):
            result, parent = self.results[arm], objects[role]
            need(result["support_cases"] == 177 and result["support_states"] == 76984 and result["Fresh6_read"] is False and result["evaluation_law_claimed_candidate_own"] is False, "original support and frozen-law scope")
            need(parent["success"] is True and parent["scientific_completed"] is True and parent["child_exit_code"] == 0 and parent["collection_complete"] is True and not parent["timeout"] and not parent["errors"], "independent original successful parent")
            need(parent["scientific_result"]["sha256"] == pins[result_role]["sha256"], "parent binds saved result")
        terminal = objects["e6_terminal"]
        need(terminal["success"] is True and terminal["repeat_forbidden"] is True, "original e6 execution cannot repeat")
        self.artifacts = {}
        for arm in ARMS:
            root = Path(protocol["saved_roots"][arm])
            rows = self.results[arm]["fully_completed_artifacts"]
            art = {}
            for r in rows:
                name = r["path"]; pp = PurePosixPath(name)
                need(not pp.is_absolute() and ".." not in pp.parts and "\\" not in name and name not in art, "unique relative saved artifact")
                art[name] = dict(path=str(root / name), bytes=r["bytes"], sha256=r["sha256"])
            self.artifacts[arm] = art
        self.archive = zipfile.ZipFile(io.BytesIO(self.read(pins["original_bundle"])))
        self.zpins = {r["name"]: r for r in binding["inventory"]}
        names = self.archive.namelist()
        need(len(names) == len(set(names)) == len(self.zpins) == len(binding["inventory"]) == 414 and set(names) == set(self.zpins), "complete original input namespace")
        for z in self.archive.infolist():
            pp = PurePosixPath(z.filename)
            need(not pp.is_absolute() and ".." not in pp.parts and not z.is_dir() and not stat.S_ISLNK(z.external_attr >> 16) and "fresh6" not in z.filename.lower(), "original member scope")
        need(all(pins["original_bundle"][k] == binding["bundle"][k] for k in ("bytes", "sha256")), "whole original bundle binding")
        self.cases = self.zobj("CASES_FROZEN.json")["cases"]
        need(len(self.cases) == len({r["case_id"] for r in self.cases}) == 177 and sum(r["states"] for r in self.cases) == 76984, "full fixed177 support")
        need(sha(self.zraw(binding["original_sources"]["frozen_value_core.py"]["name"])) == CORE_SHA, "unchanged evaluator semantics source; not executed")

    def read(self, pin):
        path = pin["path"]
        need("fresh6" not in path.lower(), "no Fresh6 file access")
        if path in self.read_pins:
            need(pin == self.read_pins[path], "same read path remains identically pinned")
        raw = checked_file(pin)
        self.read_pins[path] = pin
        return raw

    def raw(self, arm, name):
        need(name in self.artifacts[arm], "complete saved endpoint member")
        return self.read(self.artifacts[arm][name])

    def obj(self, arm, name):
        return decode(self.raw(arm, name), name)

    def zraw(self, name):
        pin = self.zpins[name]
        raw = self.archive.read(name)
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "whole original frozen member bytes")
        return raw

    def zobj(self, name):
        return decode(self.zraw(name), name)

    def verify_unchanged(self):
        for pin in self.read_pins.values():
            checked_file(pin)
        return dict(files=len(self.read_pins), bytes=sum(p["bytes"] for p in self.read_pins.values()), all_original_inputs_unchanged=True)

    def close(self):
        self.archive.close()
