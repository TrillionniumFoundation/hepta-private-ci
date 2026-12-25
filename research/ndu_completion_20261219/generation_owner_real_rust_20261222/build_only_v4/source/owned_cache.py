"""Original cache bytes, per-run personal metadata, and unchanged owned pack gates."""
from pathlib import Path
import json
import re
import stat

from byte_inputs import (SOURCE, require, check_time, raw_file, read_file,
                         file_identity, stamp)
from prepare_cache import CACHE

CHECKS = []
STAMP_FIELDS = ("dev", "inode", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")


def pairs(deadline, report):
    plan = json.loads(raw_file(SOURCE / "CACHE_LINK_PAIRS.json", deadline))
    git = json.loads(raw_file(SOURCE / "CACHE_PLAN.json", deadline))["git"]
    commits = {row[0]: row[2] for row in git}
    require(plan["schema"] == "ndu.owner.fixed-cargo-pack-pairs.v1" and
            len(plan["pairs"]) == 10, "fixed_ten_owned_pack_pairs")
    result, names = {}, set()
    for row in plan["pairs"]:
        match = re.fullmatch(r"git/db/([^/]+)/objects/pack/(pack-[0-9a-f]{40}\.(?:idx|pack))",
                             row["primary"])
        require(match is not None and match[1] in commits, "fixed_owned_pack_role")
        expected = "git/checkouts/" + match[1] + "/" + commits[match[1]][:7] + "/.git/objects/pack/" + match[2]
        require(row["alias"] == expected and row["git_commit"] == commits[match[1]],
                "exact_owned_git_checkout_alias")
        require(row["primary"] in report["copied"] and
                row["pin"] == report["copied"][row["primary"]]["pin"] and
                row["source"] == report["copied"][row["primary"]]["source"],
                "original_copied_pack_identity")
        require(not names.intersection((row["primary"], row["alias"])), "unique_owned_pair_names")
        names.update((row["primary"], row["alias"]))
        result[row["primary"]] = row
    return result


def check_original_copies(report, deadline):
    state = {"complete": False, "copied_checked": 0, "personal_sources_checked": 0,
             "owned_pairs": [], "active_relative": None, "personal_reads": [],
             "historical_drift_relatives": [], "pass_index": len(CHECKS)}
    CHECKS.append(state)
    require(len(CHECKS) <= 2, "two_cache_identity_passes")
    require(report["copied_files"] == len(report["copied"]) == 1278,
            "fixed_complete_cache_manifest")
    initial_pass = None if len(CHECKS) == 1 else CHECKS[0]
    require(initial_pass is None or initial_pass["complete"], "cache_first_pass_must_be_complete")
    baseline = {} if initial_pass is None else {r["relative"]: r["observed_metadata"]
                                        for r in initial_pass["personal_reads"]}
    require(initial_pass is None or set(baseline) == set(report["copied"]),
            "complete_same_run_metadata_baseline")
    declared = pairs(deadline, report)
    inodes = set()
    previous = None if len(CHECKS) == 1 else CHECKS[0]["owned_pairs"]
    for relative, row in report["copied"].items():
        check_time(deadline)
        state["active_relative"] = relative
        if relative in declared:
            pair = declared[relative]
            first, second = CACHE / relative, CACHE / pair["alias"]
            require(first.resolve(strict=True) == first and second.resolve(strict=True) == second,
                    "owned_pack_no_symlink_components")
            a, b = first.lstat(), second.lstat()
            require(stat.S_ISREG(a.st_mode) and stat.S_ISREG(b.st_mode) and
                    a.st_nlink == b.st_nlink == 2 and stamp(a) == stamp(b) and
                    a.st_uid == a.st_gid == 1000 and stat.S_IMODE(a.st_mode) == 0o600,
                    "exact_two_owned_names_same_regular_inode")
            require((a.st_dev, a.st_ino) not in inodes, "separate_owned_pack_inodes")
            inodes.add((a.st_dev, a.st_ino))
            p, _, ma = read_file(first, deadline, single=False)
            q, _, mb = read_file(second, deadline, single=False)
            require(p == q == pair["pin"] == row["pin"] and ma == mb == list(stamp(a)),
                    "two_owned_aliases_full_bytes")
            require(stamp(first.lstat()) == stamp(second.lstat()) == stamp(a),
                    "owned_pack_pair_final_metadata")
            state["owned_pairs"].append({"primary": relative, "alias": pair["alias"],
                "pin": p, "metadata": ma, "owned_name_count": 2, "nlink": 2,
                "all_inode_names_are_owned": True, "charged_by_path": True})
        else:
            require(file_identity(CACHE / relative, deadline) == row["pin"],
                    "copied_cache_unchanged")
        state["copied_checked"] += 1
        observation = {"relative": relative, "source": row["source"],
            "expected_pin": row["pin"], "materialization_metadata": row["source_metadata"],
            "read_attempted": True, "read_returned": False,
            "observed_pin": None, "observed_metadata": None,
            "run_before_metadata": baseline.get(relative),
            "matches_original_bytes": None, "matches_run_metadata": None,
            "historical_drift_fields": None}
        state["personal_reads"].append(observation)
        pin, _, metadata = read_file(row["source"], deadline, single=False)
        drift = [name for name, old, new in zip(STAMP_FIELDS, row["source_metadata"], metadata)
                 if old != new]
        observation.update(read_returned=True, observed_pin=pin, observed_metadata=metadata,
            matches_original_bytes=pin == row["pin"], historical_drift_fields=drift,
            matches_run_metadata=None if initial_pass is None else metadata == baseline[relative])
        if drift:
            state["historical_drift_relatives"].append(relative)
        require(observation["matches_original_bytes"], "original_cache_input_bytes")
        require(initial_pass is None or observation["matches_run_metadata"],
                "current_run_cache_metadata_unchanged")
        state["personal_sources_checked"] += 1
    require(len(state["owned_pairs"]) == 10, "all_ten_owned_pairs_checked")
    require(state["copied_checked"] == state["personal_sources_checked"] ==
            len(state["personal_reads"]) == 1278, "all_cache_inputs_before_complete")
    require(previous is None or state["owned_pairs"] == previous,
            "owned_pair_identities_before_after")
    state["active_relative"], state["complete"] = None, True
    return state
