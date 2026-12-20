"""Independent saved-byte/Fraction review; no submitted source is imported."""
from pathlib import Path
from fractions import Fraction
import hashlib
import io
import json
import lzma
import zipfile

BASE = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
FAIL = BASE / "f32_exact_failure_50559105032"
ROOT_REVIEW = BASE / "f32_paired_law_floor_v1"
MAPPING = BASE / "same_ce_cached_breakpoint_v2/actual_local_one/mapping.original.json"
MODES = ("text", "image", "audio", "video")
CHECKS = []
IDENTITIES = []


def check(name, value):
    CHECKS.append({"name": name, "passed": bool(value)})
    if not value:
        raise ValueError(name)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def identity(name, raw):
    result = {"name": name, "bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}
    IDENTITIES.append(result)
    return result


def rat(value):
    check("rational shape", isinstance(value, list) and len(value) == 2)
    n, d = (int(x) for x in value)
    check("rational denominator positive", d > 0)
    return Fraction(n, d)


def record(value):
    return [str(value.numerator), str(value.denominator)]


def pinned(name, raw, spec):
    check(name + " length/SHA", len(raw) == spec["bytes"] and sha(raw) == spec["sha256"])
    return raw


def zip_bytes(raw, label, count, total):
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    names = [info.filename for info in infos]
    check(label + " unique count", len(names) == len(set(names)) == count)
    result = {}
    for info in infos:
        name = info.filename
        check(label + " safe regular name " + name,
              not info.is_dir() and not name.startswith("/") and ".." not in name.split("/")
              and "\\" not in name and ((info.external_attr >> 16) & 0o170000) != 0o120000)
        check(label + " bounded member " + name, 0 <= info.file_size <= 4 << 20)
        data = archive.read(info)  # zipfile validates the member CRC here.
        check(label + " decompressed length " + name, len(data) == info.file_size)
        result[name] = data
    check(label + " expanded bytes", sum(map(len, result.values())) == total)
    archive.close()
    return result


def unpack_payloads(tree, raw, label):
    storage = tree["payload_storage"]
    pinned(label + " bundle", raw, storage["bundle"])
    check(label + " payload schema", storage["schema"] == "concatenated-codec-bytes.v1"
          and storage["count"] == len(tree["payloads"]) == 76 and not storage["deduplicated"])
    offsets = storage["offsets"]
    check(label + " offsets", len(offsets) == 76 and offsets[0] == 0
          and all(type(x) is int for x in offsets))
    pieces = []
    for index, payload in enumerate(tree["payloads"]):
        end = offsets[index] + payload["bytes"]
        check(label + f" segment {index}", offsets[index] >= 0
              and end == (offsets[index + 1] if index + 1 < 76 else len(raw)))
        data = raw[offsets[index]:end]
        pinned(label + f" payload {index}", data, payload)
        check(label + f" complete payload {index}", payload["mode"] in MODES
              and payload["decoded_valid"] is True and payload["structural_complete"] is True)
        quality = rat(payload["quality"])
        check(label + f" quality range {index}", 0 <= quality <= 1)
        pieces.append(data)
    check(label + " 19 per modality", all(sum(x["mode"] == mode for x in tree["payloads"]) == 19
                                             for mode in MODES))
    return pieces


def exact_count(tree, leaf):
    path = leaf["path"]
    root_counts = tree["policy_nodes"][0]["integer_counts"]
    if path == ["STOP"]:
        return 64 * root_counts[4]
    action, sign = path[:2]
    check("generation action/sign", action in range(4) and sign in (-1, 1))
    node = 1 + 2 * action + int(sign == 1)
    child_counts = tree["policy_nodes"][node]["integer_counts"]
    if len(path) == 3 and path[2] == "STOP":
        return 2 * root_counts[action] * child_counts[4]
    check("terminal generation path", len(path) == 4 and path[2] in range(4) and path[3] in (-1, 1))
    return root_counts[action] * child_counts[path[2]]


def decomposition(old_probability, new_probability, old_value, new_value):
    return ((new_probability - old_probability) * old_value,
            old_probability * (new_value - old_value),
            (new_probability - old_probability) * (new_value - old_value))


def main():
    root_source = (ROOT_REVIEW / "read_saved.py").read_bytes()
    root_report_raw = (ROOT_REVIEW / "REPORT.json").read_bytes()
    identity("root_reader_not_executed", root_source)
    identity("root_report_compared", root_report_raw)
    root_report = json.loads(root_report_raw)
    new_zip_raw = (FAIL / "Shared_Audio_Exact_F32_50559105032_Originals.zip").read_bytes()
    check("whole actual ZIP pin", len(new_zip_raw) == 7258602
          and sha(new_zip_raw) == "98943b9df93ac175a3919cbfdd1974b3443020467649f4b88ac31178b9796404"
          and blob(new_zip_raw) == "4ec3fbe16132c0e22f627c83d4ba02715c13ff59")
    identity("whole_actual_ZIP", new_zip_raw)
    new_members = zip_bytes(new_zip_raw, "new ZIP", 48, 12030800)
    for name, data in new_members.items():
        check("local extraction equals ZIP " + name, (FAIL / "originals" / name).read_bytes() == data)
    input_raw = new_members["INPUT.json"]
    check("actual INPUT immutable pin", blob(input_raw) == "2f702e5af394b9373b058430809c7cc4b2054358")
    check("outer/inner INPUT same", input_raw == new_members["run_01/input.original.json"])
    identity("actual_INPUT", input_raw)
    spec = json.loads(input_raw)
    new_manifest_raw = new_members["run_01/ARTIFACT_MANIFEST.json"]
    check("actual prefix manifest immutable pin", blob(new_manifest_raw) == "56a099bcd940a974a17de23c2459430a34866a59")
    identity("actual_prefix_manifest", new_manifest_raw)
    new_manifest = json.loads(new_manifest_raw)
    listed = {row["name"]: row for row in new_manifest["files"]}
    check("prefix list unique", len(listed) == len(new_manifest["files"]))
    check("prefix full member set", {"run_01/" + n for n in listed} | {"run_01/ARTIFACT_MANIFEST.json"}
          == {n for n in new_members if n.startswith("run_01/")})
    for name, row in listed.items():
        pinned("actual manifest " + name, new_members["run_01/" + name], row)
    check("actual manifest byte total", sum(row["bytes"] for row in listed.values()) == new_manifest["total_before_manifest"])
    check("actual prefix remains incomplete", new_manifest["complete"] is False)
    verification = json.loads(new_members["run_01/verification.json"])
    check("actual stopped before inverse", verification["program_exit_code"] == 1
          and verification["complete"] is False and verification["committed"] is False
          and verification["inverse_calls"] == verification["inverse_head_entries"] == 0
          and verification["exception"] == "fresh baseline strict-law and content exact")
    check("recorded completed baseline forwards", verification["fresh_initial_returns"] == 8
          and verification["fresh_head_returns"] == 608 and verification["fresh_policy_returns"] == 72)
    compressed = (BASE / "originals_59_failed_prefix.zip.xz").read_bytes()
    ap = spec["archives"]["failed59"]
    pinned("old XZ bound by actual INPUT", compressed, ap)
    check("old XZ Git pin", blob(compressed) == ap["git_blob"])
    identity("old_XZ", compressed)
    dec = lzma.LZMADecompressor(memlimit=64 << 20)
    old_zip_raw = dec.decompress(compressed, max_length=(96 << 20) + 1)
    check("old single complete bounded stream", dec.eof and not dec.unused_data
          and len(old_zip_raw) == ap["zip_bytes"] and sha(old_zip_raw) == ap["zip_sha256"])
    identity("old_ZIP", old_zip_raw)
    old_members = zip_bytes(old_zip_raw, "old ZIP", 59, 23352245)
    check("old exact INPUT member set", set(old_members) == set(ap["files"]))
    for name, row in ap["files"].items():
        pinned("old INPUT file " + name, old_members[name], row)
    old_manifest = json.loads(old_members["ARTIFACT_MANIFEST.json"])
    old_list = {row["name"]: row for row in old_manifest["files"]}
    check("old internal manifest set", len(old_list) == 58
          and set(old_list) | {"ARTIFACT_MANIFEST.json"} == set(old_members))
    for name, row in old_list.items():
        pinned("old internal file " + name, old_members[name], row)
    check("same complete checkpoint bytes", old_members["checkpoints/proposed.f32le"]
          == new_members["run_01/checkpoints/incumbent.f32le"])
    check("fixed accepted checkpoint", sha(old_members["checkpoints/proposed.f32le"])
          == spec["accepted_checkpoint_sha256"] == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8")
    mapping_raw = MAPPING.read_bytes()
    check("original mapping immutable pin", blob(mapping_raw) == "65a2eaf2c33de1966550cf7c0e3637001e1339d6")
    identity("original_mapping", mapping_raw)
    mapping = json.loads(mapping_raw)
    occupancy = [rat(x) for x in mapping["baseline_occupancy"]]
    mapped = {(row["context"], row["leaf"]): row for row in mapping["leaves"]}
    floor_rows = {(row["context"], row["modality"]): row for row in mapping["greater_equal_inequalities"] if row["kind"] == "quality"}
    check("fixed dimensions", len(occupancy) == 360 and len(mapped) == 584 and len(floor_rows) == 32)
    contexts = []
    violations = []
    occurrence_changes = {mode: {"raw": 0, "quality": 0, "head_digest": 0} for mode in MODES}
    leaf_reference_changes = {mode: {"raw": 0, "quality": 0} for mode in MODES}
    for context in range(8):
        role = spec["roles"][f"tree_{context:02d}"]
        check("old tree selected role", role["carrier"] == "failed59"
              and role["member"] == f"train_candidate/tree_{context:02d}.json")
        old_raw = pinned(f"old tree {context}", old_members[role["member"]], role)
        new_name = f"train_baseline/tree_{context:02d}.json"
        new_raw = new_members["run_01/" + new_name]
        identity(f"old_tree_{context:02d}", old_raw)
        identity(f"new_tree_{context:02d}", new_raw)
        old, new = json.loads(old_raw), json.loads(new_raw)
        check("paired context identity", old["video_id"] == new["video_id"]
              and old["targets_sha256"] == new["targets_sha256"]
              and old["integer_total"] == new["integer_total"] == 1024
              and len(old["leaves"]) == len(new["leaves"]) == 73)
        check("paired complete law shape", len(old["policy_nodes"]) == len(new["policy_nodes"]) == 9
              and len(old["first_branches"]) == len(new["first_branches"]) == 8
              and old["failure_probability_count"] == new["failure_probability_count"] == 0)
        old_pieces = unpack_payloads(old, old_members[old["payload_storage"]["bundle"]["name"]], f"old {context}")
        new_pieces = unpack_payloads(new, new_members["run_01/" + new["payload_storage"]["bundle"]["name"]], f"new {context}")
        for pid, (op, np) in enumerate(zip(old["payloads"], new["payloads"])):
            check("paired payload mode", op["mode"] == np["mode"])
            mode = op["mode"]
            occurrence_changes[mode]["raw"] += old_pieces[pid] != new_pieces[pid]
            occurrence_changes[mode]["quality"] += rat(op["quality"]) != rat(np["quality"])
            occurrence_changes[mode]["head_digest"] += op["head_f32_sha256"] != np["head_f32_sha256"]
            check("same raw has same saved quality", old_pieces[pid] != new_pieces[pid]
                  or rat(op["quality"]) == rat(np["quality"]))
        for tree in (old, new):
            for node in tree["policy_nodes"]:
                counts = node["integer_counts"]
                check("positive saved counts", len(counts) == 5 and sum(counts) == 16
                      and all(type(n) is int and n >= 1 for n in counts))
        values = [[Fraction(0) for _ in range(5)] for _ in range(5)]
        tv = Fraction(0)
        changed_counts = []
        for leaf_index, (ol, nl) in enumerate(zip(old["leaves"], new["leaves"])):
            saved = mapped[(context, leaf_index)]
            check("paired leaf structural identity", ol["path"] == nl["path"] == saved["path"]
                  and ol["payload_ids"] == nl["payload_ids"] and ol["fee"] == nl["fee"]
                  and ol["terminal_status"] == nl["terminal_status"] == "complete")
            p0, p1 = Fraction(ol["count"], 1024), Fraction(nl["count"], 1024)
            check("old probability equals original occupancy path", p0 == rat(saved["chance"]) * occupancy[saved["variable"]])
            check("saved count from saved actor counts", ol["count"] == exact_count(old, ol)
                  and nl["count"] == exact_count(new, nl))
            tv += abs(p1 - p0) / 2
            if p0 != p1:
                changed_counts.append({"leaf": leaf_index, "old": ol["count"], "new": nl["count"]})
            q0, q1 = {}, {}
            for pid in ol["payload_ids"]:
                mode = old["payloads"][pid]["mode"]
                check("leaf unique modality", mode not in q0)
                q0[mode] = rat(old["payloads"][pid]["quality"])
                q1[mode] = rat(new["payloads"][pid]["quality"])
                leaf_reference_changes[mode]["raw"] += old_pieces[pid] != new_pieces[pid]
                leaf_reference_changes[mode]["quality"] += q0[mode] != q1[mode]
            check("leaf four saved modalities", set(q0) == set(q1) == set(MODES))
            check("old exact leaf quality mapping", [q0[m] for m in MODES] == [rat(x) for x in saved["quality"]])
            check("old exact reward mapping", ol["reward_q32_raw"] == saved["reward_q32_raw"])
            for leaf, qualities in ((ol, q0), (nl, q1)):
                g = sum(qualities.values(), Fraction(0)) / 8 + min(qualities.values()) / 2
                check("saved joint and net reward arithmetic", g == rat(leaf["quality"])
                      and g - rat(leaf["fee"]) == rat(leaf["reward"]))
            a = [q0[m] for m in MODES] + [Fraction(ol["reward_q32_raw"], 2**32)]
            b = [q1[m] for m in MODES] + [Fraction(nl["reward_q32_raw"], 2**32)]
            for index in range(5):
                terms = [p0 * a[index], p1 * b[index], *decomposition(p0, p1, a[index], b[index])]
                for j, term in enumerate(terms):
                    values[index][j] += term
        check("complete probability totals", sum(x["count"] for x in old["leaves"]) == 1024
              and sum(x["count"] for x in new["leaves"]) == 1024)
        root_context = root_report["contexts"][context]
        check("ROOT context/TV exact", root_context["video_id"] == old["video_id"]
              and rat(root_context["leaf_total_variation"]) == tv)
        rows = []
        for modality, mode in enumerate(MODES):
            old_q, new_q, law, content, interaction = values[modality]
            row = floor_rows[(context, modality)]
            kappa = rat(row["rhs"])
            matrix_value = sum((Fraction(int(n), int(d)) * occupancy[v] for v, n, d in row["terms"]), Fraction(0))
            check("old quality original matrix", matrix_value == old_q and old_q >= kappa)
            check("quality exact three-term decomposition", new_q - old_q == law + content + interaction)
            fields = {"old": old_q, "new": new_q, "kappa": kappa,
                      "old_margin": old_q - kappa, "new_margin": new_q - kappa,
                      "new_minus_old": new_q - old_q, "law_only_at_old_content": law,
                      "content_only_at_old_law": content, "interaction": interaction}
            root_row = root_context["qualities"][modality]
            check("ROOT exact quality fields", all(rat(root_row[k]) == v for k, v in fields.items())
                  and root_row["new_floor_holds"] == (new_q >= kappa))
            result = {"modality": mode, **{k: record(v) for k, v in fields.items()}, "new_floor_holds": new_q >= kappa}
            rows.append(result)
            if new_q < kappa:
                violations.append({"context": context, "video_id": old["video_id"], **result})
        ro, rn, rl, rc, ri = values[4]
        check("reward exact three-term decomposition", rn - ro == rl + rc + ri)
        reward = {"old": ro, "new": rn, "delta": rn-ro, "law": rl, "content": rc, "interaction": ri}
        check("ROOT exact Q32 reward fields", all(rat(root_context["Q32_expected_reward"][k]) == v for k, v in reward.items()))
        contexts.append({"context": context, "video_id": old["video_id"], "TV": record(tv),
                         "changed_leaf_counts": changed_counts, "qualities": rows,
                         "Q32_expected_reward": {k: record(v) for k, v in reward.items()}})
    global_tv = sum((rat(c["TV"]) for c in contexts), Fraction(0)) / 8
    check("ROOT global TV and floor count", global_tv == rat(root_report["global_joint_context_leaf_TV"])
          and len(violations) == 32 - root_report["original_floor_holds"])
    check("video actual bytes and qualities unchanged", occurrence_changes["video"]["raw"] == 0
          and occurrence_changes["video"]["quality"] == 0)
    check("two video failures are exclusively law terms", len(violations) == 2
          and all(v["modality"] == "video" and rat(v["old_margin"]) == 0
                  and rat(v["new_margin"]) == rat(v["law_only_at_old_content"])
                  and rat(v["content_only_at_old_law"]) == rat(v["interaction"]) == 0 for v in violations))
    check("original reader/report left byte-identical", (ROOT_REVIEW / "read_saved.py").read_bytes() == root_source
          and (ROOT_REVIEW / "REPORT.json").read_bytes() == root_report_raw)
    report = {"schema": "hepta.control.independent-paired-saved-law-review.v1", "status": "PASS_SAVED_DATA_ONLY",
              "identities": IDENTITIES, "checks": len(CHECKS), "all_passed": all(r["passed"] for r in CHECKS),
              "global_joint_context_leaf_TV": record(global_tv), "original_floor_holds": 32-len(violations),
              "new_original_floor_violations": violations, "contexts": contexts,
              "payload_occurrence_changes_out_of_152_per_mode": occurrence_changes,
              "leaf_payload_reference_changes_out_of_584_per_mode": leaf_reference_changes,
              "mapping_leaf_probabilities_independently_verified": 584,
              "scope": ["Original ZIP/INPUT/internal manifest/full payload bytes and exact saved arithmetic only.",
                        "The failed runner stopped at baseline equality before actual floor evaluation/inverse/candidate/dev.",
                        "Scores are saved scores; no codec rescoring, model, DP/LP, exp/log or source import.",
                        "Expected Q32 reward is not entropic CE; no backend causal attribution or new adoption."]}
    for name, data in (("REPORT.json", report), ("CHECKS.json", {"checks": CHECKS})):
        with (OUT / name).open("x", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    print(json.dumps({"checks": len(CHECKS), "passed": report["all_passed"], "global_TV": record(global_tv),
                      "floor_holds": 32-len(violations), "occurrence_changes": occurrence_changes}, ensure_ascii=False))


if __name__ == "__main__":
    main()
