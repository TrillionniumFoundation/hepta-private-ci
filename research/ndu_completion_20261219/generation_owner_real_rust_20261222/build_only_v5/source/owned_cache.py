"""Original owned snapshot bytes, same-run boundary metadata, and fixed configuration."""
from pathlib import Path
import json
import re
import stat

from byte_inputs import (SOURCE, require, check_time, raw_file, read_file,
                         stamp)
from prepare_cache import CACHE

CHECKS = []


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


def check_configs(deadline, state, previous):
    plan = json.loads(raw_file(SOURCE / "CONFIG_CLOSURE.json", deadline))
    git = json.loads(raw_file(SOURCE / "CACHE_PLAN.json", deadline))["git"]
    tree = CACHE.parent.parent / "checkout_v1"
    files = {str(tree / ".cargo/config.toml"), str(tree / "codex-rs/.cargo/config.toml")}
    absent = {str(CACHE / "config"), str(CACHE / "config.toml"),
              str(tree / ".cargo/config"), str(tree / "codex-rs/.cargo/config")}
    for ident, _, commit in git:
        roots = (CACHE / "git/db" / ident, CACHE / "git/checkouts" / ident / commit[:7] / ".git")
        files.update(str(p / "config") for p in roots)
        for path in roots:
            absent.update(str(path / "objects/info" / name) for name in ("alternates", "http-alternates"))
        absent.add(str(roots[1] / "commondir"))
    require(plan["schema"] == "ndu.owner.fixed-owned-dependency-config.v1"
            and plan["root"] == str(CACHE.parent.parent)
            and plan["cache_root"] == str(CACHE) and plan["tree_root"] == str(tree)
            and len(git) == 5 and set(plan["files"]) == files and len(files) == 12
            and set(plan["absent"]) == absent and len(plan["absent"]) == len(absent) == 29,
            "exact_owned_configuration_scope")
    current = {"complete": False, "files": [], "absent": [], "lstat_calls": 0}
    state["configuration"] = current
    for name in sorted(files):
        row = {"path": name, "expected_pin": plan["files"][name],
               "read_attempted": True, "read_returned": False, "pin": None, "metadata": None}
        current["files"].append(row)
        pin, _, metadata = read_file(Path(name), deadline, 65536)
        row.update(read_returned=True, pin=pin, metadata=metadata)
        require(pin == plan["files"][name], "fixed_configuration_bytes:" + name)
    for name in sorted(absent):
        row = {"path": name, "first_missing_component": None, "confirmed_absent": False}
        current["absent"].append(row)
        path = Path("/")
        for part in Path(name).parts[1:]:
            check_time(deadline)
            path /= part
            require(current["lstat_calls"] < 1024, "configuration_metadata_count")
            current["lstat_calls"] += 1
            try:
                st = path.lstat()
            except FileNotFoundError:
                row["first_missing_component"], row["confirmed_absent"] = str(path), True
                break
            require(path != Path(name) and stat.S_ISDIR(st.st_mode),
                    "no_unexpected_configuration_or_symlink:" + str(path))
        require(row["confirmed_absent"], "fixed_configuration_absent:" + name)
    require(previous is None or current["files"] == previous["configuration"]["files"],
            "configuration_same_run_before_after")
    current["complete"] = True


def check_owned_snapshot(report, deadline):
    state = {"complete": False, "copied_checked": 0, "personal_current_read_attempted": False,
             "personal_current_observation": None, "owned_pairs": [], "active_relative": None,
             "owned_reads": [], "pass_index": len(CHECKS), "configuration": None}
    CHECKS.append(state)
    require(len(CHECKS) <= 2, "two_cache_identity_passes")
    require(report["copied_files"] == len(report["copied"]) == 1278,
            "fixed_complete_cache_manifest")
    initial_pass = None if len(CHECKS) == 1 else CHECKS[0]
    require(initial_pass is None or initial_pass["complete"], "cache_first_pass_must_be_complete")
    baseline = {} if initial_pass is None else {r["relative"]: r["observed_metadata"]
                                               for r in initial_pass["owned_reads"]}
    require(initial_pass is None or set(baseline) == set(report["copied"]),
            "complete_same_run_owned_metadata_baseline")
    check_configs(deadline, state, initial_pass)
    declared, inodes = pairs(deadline, report), set()
    previous = None if initial_pass is None else initial_pass["owned_pairs"]
    for relative, row in report["copied"].items():
        check_time(deadline)
        state["active_relative"] = relative
        observation = {"relative": relative, "expected_pin": row["pin"],
            "historical_personal_source": row["source"],
            "historical_materialization_metadata": row["source_metadata"],
            "personal_current_read_attempted": False, "personal_current_observation": None,
            "read_attempted": False, "read_returned": False, "observed_pin": None,
            "observed_metadata": None, "run_before_metadata": baseline.get(relative),
            "matches_original_bytes": None, "matches_run_metadata": None, "alias": None}
        state["owned_reads"].append(observation)
        first = CACHE / relative
        if relative in declared:
            pair = declared[relative]
            second = CACHE / pair["alias"]
            require(first.resolve(strict=True) == first and second.resolve(strict=True) == second,
                    "owned_pack_no_symlink_components")
            a, b = first.lstat(), second.lstat()
            require(stat.S_ISREG(a.st_mode) and stat.S_ISREG(b.st_mode) and
                    a.st_nlink == b.st_nlink == 2 and stamp(a) == stamp(b) and
                    a.st_uid == a.st_gid == 1000 and stat.S_IMODE(a.st_mode) == 0o600,
                    "exact_two_owned_names_same_regular_inode")
            require((a.st_dev, a.st_ino) not in inodes, "separate_owned_pack_inodes")
            inodes.add((a.st_dev, a.st_ino))
            observation["read_attempted"] = True
            p, _, ma = read_file(first, deadline, single=False)
            observation.update(read_returned=True, observed_pin=p, observed_metadata=ma)
            alias = {"path": str(second), "read_attempted": True, "read_returned": False,
                     "pin": None, "metadata": None}
            observation["alias"] = alias
            q, _, mb = read_file(second, deadline, single=False)
            alias.update(read_returned=True, pin=q, metadata=mb)
            require(p == q == pair["pin"] == row["pin"] and ma == mb == list(stamp(a)),
                    "two_owned_aliases_full_bytes")
            require(stamp(first.lstat()) == stamp(second.lstat()) == stamp(a),
                    "owned_pack_pair_final_metadata")
            state["owned_pairs"].append({"primary": relative, "alias": pair["alias"],
                "pin": p, "metadata": ma, "owned_name_count": 2, "nlink": 2,
                "all_inode_names_are_owned": True, "charged_by_path": True})
        else:
            observation["read_attempted"] = True
            p, _, ma = read_file(first, deadline)
            observation.update(read_returned=True, observed_pin=p, observed_metadata=ma)
        observation.update(matches_original_bytes=p == row["pin"],
            matches_run_metadata=None if initial_pass is None else ma == baseline[relative])
        require(observation["matches_original_bytes"], "owned_cache_original_bytes")
        require(initial_pass is None or observation["matches_run_metadata"],
                "current_run_owned_cache_metadata_unchanged")
        state["copied_checked"] += 1
    require(len(state["owned_pairs"]) == 10, "all_ten_owned_pairs_checked")
    require(state["copied_checked"] == len(state["owned_reads"]) == 1278,
            "all_owned_cache_inputs_before_complete")
    require(previous is None or state["owned_pairs"] == previous,
            "owned_pair_identities_before_after")
    state["active_relative"], state["complete"] = None, True
    return state
