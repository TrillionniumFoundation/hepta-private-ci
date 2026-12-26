"""Resolve a reviewed scope against an ACTUAL unfiltered nextest JSON inventory.
Pure JSON/file interface: no Cargo invocation and no test execution.
"""
import argparse, hashlib, json, pathlib

def read_json(path):
    return json.loads(pathlib.Path(path).read_text())

def pin(path):
    p = pathlib.Path(path)
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

def equal_matcher(value):
    assert isinstance(value, str) and "\x00" not in value
    # Explicit equality; escape parser delimiters and whitespace, preserving Unicode.
    return "=" + "".join(c if (c.isascii() and (c.isalnum() or c in "_:-.#"))
                         else "\\u{" + format(ord(c), "x") + "}" for c in value)

def identity_key(row):
    return (row["binary_id"], row["name"], row["ignored"])

def inventory(cargo, binaries, listed, packages, runtime_target=None):
    packages_by_id = {p["id"]: p for p in cargo["packages"]}
    declared = binaries["rust-binaries"]
    suites = listed["rust-suites"]
    assert set(suites) == set(declared), "Full unfiltered list must enumerate all declared binaries"
    rows = []; suite_rows = []
    for bid, suite in suites.items():
        assert suite["status"] == "listed" and suite["binary-id"] == bid
        binary = declared[bid]
        for field in ("binary-id", "binary-name", "package-id", "kind", "build-platform"):
            assert suite[field] == binary[field], (bid, field)
        package = packages_by_id[binary["package-id"]]
        assert suite["package-name"] == package["name"] and package["name"] in packages
        targets = [t for t in package["targets"]
                   if binary["kind"] in t["kind"]
                   and (t["name"].replace("-", "_") == binary["binary-name"].replace("-", "_")
                        or binary["kind"] in ("lib", "proc-macro"))]
        assert len(targets) == 1, (bid, "actual Cargo target", targets)
        if runtime_target is not None:
            target = pathlib.Path(binaries["rust-build-meta"]["target-directory"])
            original = pathlib.Path(binary["binary-path"])
            expected = pathlib.Path(runtime_target) / original.relative_to(target)
            assert pathlib.Path(suite["binary-path"]) == expected
        suite_rows.append({"package": package["name"], "package_id": package["id"],
                           "binary_id": bid, "binary_name": binary["binary-name"],
                           "kind": binary["kind"], "cargoTarget": targets[0]})
        for name, case in suite["testcases"].items():
            assert isinstance(case["ignored"], bool)
            expected_match = {"status": "mismatch", "reason": "ignored"} if case["ignored"] else {"status": "matches"}
            assert case["filter-match"] == expected_match, (bid, name, case["filter-match"])
            rows.append({"package": package["name"], "package_id": package["id"],
                         "binary_id": bid, "binary_name": binary["binary-name"],
                         "kind": binary["kind"], "name": name, "ignored": case["ignored"]})
    assert {s["package"] for s in suite_rows} == set(packages)
    assert len(rows) == len({identity_key(row) for row in rows})
    return sorted(rows, key=identity_key), sorted(suite_rows, key=lambda row: row["binary_id"])

def matches(row, rule):
    if row["package"] != rule["package"]:
        return False
    if "binaryName" in rule and row["binary_name"] != rule["binaryName"]:
        return False
    if "kind" in rule and row["kind"] != rule["kind"]:
        return False
    if "name" in rule and row["name"] != rule["name"]:
        return False
    if "ignored" in rule and row["ignored"] != rule["ignored"]:
        return False
    if "suffix" in rule and not row["name"].endswith("::" + rule["suffix"]):
        return False
    if "prefix" in rule and not row["name"].startswith(rule["prefix"]):
        return False
    return True

def filter_expression(full_active, selected):
    wanted = {identity_key(row) for row in selected}
    pieces = []
    for bid in sorted({row["binary_id"] for row in selected}):
        total = [row for row in full_active if row["binary_id"] == bid]
        own = [row for row in selected if row["binary_id"] == bid]
        b = "binary_id(" + equal_matcher(bid) + ")"
        if {identity_key(row) for row in total} <= wanted:
            pieces.append(b)
        else:
            tests = " | ".join("test(" + equal_matcher(row["name"]) + ")" for row in own)
            pieces.append("(" + b + " & (" + tests + "))")
    assert pieces
    return "(" + " | ".join(pieces) + ")"

def bind(policy, cargo, binaries, listed, runtime_target=None):
    assert policy["declarationNotRoster"] is True
    full, suites = inventory(cargo, binaries, listed, policy["packages"], runtime_target)
    active = [row for row in full if not row["ignored"]]
    chosen = {}
    def include(items):
        for row in items:
            assert not row["ignored"]
            chosen[identity_key(row)] = row
    whole = set(policy.get("wholePackages", []))
    assert whole <= set(policy["packages"])
    include([row for row in active if row["package"] in whole])
    # A whole-default obligation must not silently become --lib-only if the current
    # manifest adds an eligible bin or integration test. This uses actual resolved
    # Cargo features and actual nextest target identities, not source name counts.
    whole_default = set(policy.get("wholeDefaultPackages", []))
    assert whole_default <= whole
    package_rows = {p["name"]: p for p in cargo["packages"] if p["name"] in whole_default}
    nodes = {n["id"]: n for n in cargo["resolve"]["nodes"]}
    for name, package in package_rows.items():
        features = set(nodes[package["id"]]["features"])
        actual_targets = {(s["cargoTarget"]["name"], tuple(s["cargoTarget"]["kind"]))
                          for s in suites if s["package"] == name}
        expected_targets = {(t["name"], tuple(t["kind"])) for t in package["targets"]
                            if t.get("test", True)
                            and set(t["kind"]) & {"lib", "proc-macro", "bin", "test"}
                            and set(t.get("required-features", [])) <= features}
        assert expected_targets <= actual_targets, ("missing default test target", name,
                                                     expected_targets - actual_targets)
    resolution = []
    for rule in policy.get("prefixes", []):
        found = [row for row in active if matches(row, rule)]
        assert len(found) >= rule.get("minimum", 1), ("empty/missing module scope", rule)
        include(found)
        resolution.append({"rule": rule, "actualCount": len(found), "identities": found})
    for rule in policy.get("requiredCases", []):
        found = [row for row in active if matches(row, rule)]
        assert len(found) == rule.get("count", 1), ("missing or ambiguous required case", rule, found)
        include(found)
        resolution.append({"rule": rule, "actualCount": len(found), "identities": found})
    supports = []
    for rule in policy.get("supportCases", []):
        found = [row for row in full if matches(row, rule)]
        assert len(found) == rule.get("count", 1), ("missing/ambiguous child fixture", rule)
        supports.append({"rule": rule, "identities": found, "selectedOnlyIfOtherwiseInScope": True})
    for rule in policy.get("excludedHistoricalCases", []):
        assert not any(matches(row, rule) for row in chosen.values()), ("unintended historical rerun", rule)
    selected = sorted(chosen.values(), key=identity_key)
    assert selected
    if policy.get("expectedSelectedCount") is not None:
        assert len(selected) == policy["expectedSelectedCount"]
    if policy.get("historicalFullInventory") is not None:
        item = policy["historicalFullInventory"]
        assert pin(item["path"]) == {k:item[k] for k in ("path","bytes","sha256")}
        old = read_json(item["path"])
        old_keys = {(bid, name, case["ignored"])
                    for bid, suite in old["rust-suites"].items() for name, case in suite["testcases"].items()}
        actual_keys = {identity_key(row) for row in full}
        if item["comparison"] == "exact": assert actual_keys == old_keys
        elif item["comparison"] == "preserve": assert old_keys <= actual_keys
        else: raise ValueError(item["comparison"])
    expression = filter_expression(active, selected)
    return {"declarationNotRoster": False, "executionReceipt": False,
            "packages": policy["packages"], "actualSuites": suites, "fullIdentities": full,
            "fullActiveCount": len(active), "fullIgnoredCount": len(full)-len(active),
            "selected": selected, "selectedActiveCount": len(selected),
            "selectedIgnoredCount": 0, "resolution": resolution, "supportIdentityProof": supports,
            "filterExpression": expression,
            "next": "Run an independent selected prelist with this expression; compare exact (binary_id,name,ignored). Then a single native attempt and unfiltered postlist."}

def verify_selected(full, selected_list, binding):
    suites = full["rust-suites"]
    assert set(suites) == set(selected_list["rust-suites"])
    observed = []
    expected = {identity_key(row) for row in binding["selected"]}
    for bid, suite in selected_list["rust-suites"].items():
        base = suites[bid]
        assert {k:v for k,v in suite.items() if k not in ("status","testcases")} == {k:v for k,v in base.items() if k not in ("status","testcases")}
        if suite["status"] == "skipped":
            assert suite["testcases"] == {} and not any(key[0] == bid for key in expected)
            continue
        assert suite["status"] == "listed" and set(suite["testcases"]) == set(base["testcases"])
        for name, case in suite["testcases"].items():
            assert case["ignored"] == base["testcases"][name]["ignored"]
            if case["filter-match"]["status"] == "matches":
                assert not case["ignored"]
                observed.append((bid, name, False))
            else:
                assert case["filter-match"]["status"] == "mismatch"
                assert case["filter-match"]["reason"] in ("ignored", "expression")
    assert len(observed) == len(set(observed)) == len(expected) and set(observed) == expected
    return {"independentSelectedPrelistExact": True, "selectedActiveCount": len(observed)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--policy", required=True); p.add_argument("--cargo-metadata", required=True)
    p.add_argument("--binaries-metadata", required=True); p.add_argument("--inventory", required=True)
    p.add_argument("--runtime-target"); p.add_argument("--selected-inventory"); p.add_argument("--out", required=True)
    a = p.parse_args()
    result = bind(read_json(a.policy), read_json(a.cargo_metadata), read_json(a.binaries_metadata),
                  read_json(a.inventory), a.runtime_target)
    result["inputs"] = [pin(x) for x in (a.policy,a.cargo_metadata,a.binaries_metadata,a.inventory)]
    if a.selected_inventory:
        result["selectedVerification"] = verify_selected(read_json(a.inventory), read_json(a.selected_inventory), result)
        result["inputs"].append(pin(a.selected_inventory))
    out = pathlib.Path(a.out)
    with out.open("x") as f: json.dump(result, f, indent=2); f.write("\n")
    print(json.dumps(pin(out)))
if __name__ == "__main__":
    main()
