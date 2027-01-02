"""Explicit normal FIX/FMT effects; fixed Git objects are not prior disk samples."""
class PostprocessEffects:
    def __init__(self, controller):
        self.c = controller
        self.cfg, self.ev = controller.cfg, controller.ev
        policy = self.cfg["postprocess"]
        require(policy["fix_tracked_rust_prefixes"] ==
                ["codex-rs/mcp-server/"]
                and policy["fix_packages"] == ["codex-mcp-server", "mcp_test_support"],
                "two normal MCP FIX packages in one nested physical subtree")
        require(policy["catalog_entries_max"] == 4096
                and policy["extra_files_max"] == 128
                and policy["extra_bytes_per_snapshot_max"] == 8388608,
                "fixed narrower postprocess limits")
        self.prefixes = tuple(policy["fix_tracked_rust_prefixes"])
        self.format_paths = set(self.cfg["format_rust_paths"])
        self.initial = {x["path"]: x for x in self.cfg["changes"]}
        require(len(self.initial) == len(self.cfg["changes"]), "unique initial targets")
        self.catalog, self.extras, self.initial_modes = {}, {}, {}
        self.phase, self.before, self.last_state = None, None, None
        self.relaxed = False
        self.batch_attempted = False
        self.record = {"declared_catalog": [], "extra_originals": [],
                       "phase_effects": [], "baseline_batch_attempted": False,
                       "scope": "FIX may change only tracked Rust under mcp-server/, including the nested mcp_test_support crate. FMT may change the fixed normal --base Rust paths plus its BEFORE_FMT dirty paths. Full original Git bytes are retained for discovered FIX changes; these are not earlier physical reads."}
        self.c.report["postprocessing"] = self.record

    @staticmethod
    def valid_path(path):
        return (type(path) is str and bool(path) and not path.startswith("/")
                and "\\" not in path and all(x not in ("", ".", "..") for x in path.split("/"))
                and not any(ord(x) < 32 or ord(x) == 127 for x in path))

    def declare(self):
        raw = self.c.git("DECLARE_FIX_TRACKED_RUST",
                         ["ls-tree", "-r", "-l", "-z", "--full-tree",
                          self.cfg["base_commit"], "--", *[prefix[:-1] for prefix in self.prefixes]])
        self.record["catalog_raw_pin"] = pin(raw)
        require(len(raw) <= 1048576 and (not raw or raw.endswith(b"\0")), "catalog bytes/framing")
        rows = raw.split(b"\0")[:-1]
        require(len(rows) <= 4096, "fixed catalog count")
        seen = set()
        for row in rows:
            head, path_raw = row.split(b"\t", 1)
            mode, kind, oid, size = head.split()
            path = path_raw.decode("utf-8")
            require(self.valid_path(path) and path.startswith(self.prefixes)
                    and path not in seen, "fixed catalog path")
            seen.add(path)
            if not path.endswith(".rs"):
                continue
            require(mode in (b"100644", b"100755") and kind == b"blob"
                    and len(oid) == 40 and all(x in b"0123456789abcdef" for x in oid)
                    and size.isdigit(), "tracked regular Rust object")
            value = {"path": path, "mode": mode.decode("ascii"),
                     "git_blob": oid.decode("ascii"), "bytes": int(size),
                     "commit": self.cfg["base_commit"]}
            self.catalog[path] = value
            self.record["declared_catalog"].append(value)
        require(bool(self.catalog), "empty fixed package catalog")
        self.record["catalog_complete"] = True
        self.ev.put("FIX_TRACKED_RUST_CATALOG.json",
                    (json.dumps(self.record, sort_keys=True) + "\n").encode())

    def paths(self, item, label, expect_clean, status, names):
        item["changed_paths"] = names
        require(len(names) == len(set(names)), "duplicate changed paths")
        if expect_clean:
            if status:
                item["mismatches"].append("base checkout not clean")
            if names:
                item["mismatches"].append("base checkout has source delta")
            return
        discover = self.phase == "FIX" and label in ("AFTER_FIX", "FAILURE_AFTER")
        permitted = set(self.initial) | set(self.extras)
        if discover:
            permitted |= set(self.catalog)
        if not self.relaxed and names:
            item["mismatches"].append("clean final source changed before FIX")
        if self.relaxed and not set(names) <= permitted:
            item["mismatches"].append("source delta outside declared phase scope")
        seen_status = set()
        observed = set(names)
        for row in [x for x in status.split(b"\0") if x]:
            path = row[3:].decode("utf-8")
            observed.add(path)
            expected = (b" M ",)
            if not self.valid_path(path) or path in seen_status or path not in permitted or row[:3] not in expected:
                item["mismatches"].append("unexpected status entry: " + repr(row))
            seen_status.add(path)
        for path in sorted(observed):
            if not self.valid_path(path) or path not in permitted:
                item["mismatches"].append("unexpected source path: " + repr(path))
        new = sorted((observed & set(self.catalog)) - set(self.initial) - set(self.extras))
        if new:
            require(discover, "new extra source outside FIX observation")
            require(len(self.extras) + len(new) <= 128, "extra source count")
            for path in new:
                value = {**self.catalog[path], "before_complete": False,
                         "before_scope": "Immutable baseline Git object read in " + label + "; not a pre-FIX physical read."}
                self.extras[path] = value
                self.record["extra_originals"].append(value)
            self.capture_baselines(new, item, label)

    def capture_baselines(self, names, item, label):
        if self.batch_attempted:
            item["mismatches"].append("additional original-object set after the sole batch attempt")
            return
        self.batch_attempted = True
        self.record["baseline_batch_attempted"] = True
        require(all(0 <= self.extras[p]["bytes"] <= 1048576 for p in names)
                and sum(self.extras[p]["bytes"] for p in names) <= 8388608,
                "extra original byte limits")
        source = b"".join((self.extras[p]["git_blob"] + "\n").encode("ascii") for p in names)
        ordinal = self.c.counter + 1
        command_name = label + "_EXTRA_ORIGINALS"
        container = str(ordinal).zfill(3) + "_" + command_name + ".stdout"
        self.record["baseline_batch"] = {"paths": names, "stdin_pin": pin(source),
                                         "container": container, "complete": False,
                                         "verified_prefix": []}
        raw = self.c.git(command_name, ["cat-file", "--batch"], input_bytes=source)
        self.record["baseline_batch"]["container_pin"] = pin(raw)
        offset = 0
        for path in names:
            value = self.extras[path]
            header = (value["git_blob"] + " blob " + str(value["bytes"]) + "\n").encode("ascii")
            require(raw[offset:offset + len(header)] == header, "batch object header")
            offset += len(header)
            start = offset
            stop = start + value["bytes"]
            require(stop < len(raw) and raw[stop:stop + 1] == b"\n", "batch object framing")
            body = raw[start:stop]
            observed = pin(body)
            require(hashlib.sha1(b"blob " + str(len(body)).encode("ascii") + b"\0" + body).hexdigest()
                    == value["git_blob"], "fixed Git object content")
            value.update({"before_pin": observed, "before_container": container,
                          "before_offset": start, "before_length": len(body), "before_complete": True})
            self.record["baseline_batch"]["verified_prefix"].append(path)
            offset = stop + 1
        require(offset == len(raw), "batch complete output EOF without suffix")
        self.record["baseline_batch"]["complete"] = True

    def sources(self, item, label, expect_clean):
        state = {}
        item["source_state"] = state
        for spec, receipt in zip(self.cfg["changes"], item["targets"]):
            path = spec["path"]
            if receipt.get("absent"):
                state[path] = {"absent": True}
                continue
            mode = "100755" if receipt["identity"][2] & 0o111 else "100644"
            state[path] = {"pin": receipt["pin"], "mode": mode}
            if label == "BASE":
                self.initial_modes[path] = mode
            elif path in self.initial_modes and mode != self.initial_modes[path]:
                item["mismatches"].append("initial target executable mode changed: " + path)
        item["extra_targets"] = []
        total = 0
        for path, original in sorted(self.extras.items()):
            target = self.c.checkout / path
            parents = target_ancestry(target, self.c.checkout)
            raw, receipt = exact_read(target, 1048576)
            value = {"path": path, "receipt": receipt, "complete_original": None}
            item["extra_targets"].append(value)
            total += len(raw)
            require(total <= 8388608, "extra snapshot byte limit")
            mode = "100755" if receipt["identity"][2] & 0o111 else "100644"
            state[path] = {"pin": receipt["pin"], "mode": mode}
            if mode != original["mode"]:
                item["mismatches"].append("extra target mode changed: " + path)
            if not original["before_complete"]:
                item["mismatches"].append("extra target original is incomplete: " + path)
            name = label + "_EXTRA_" + hashlib.sha256(path.encode()).hexdigest() + ".rs"
            self.ev.put(name, raw)
            value["complete_original"] = name
            require(target_ancestry(target, self.c.checkout) == parents, "extra source ancestor changed")
        if label.startswith("BEFORE_") and self.last_state is not None and state != self.last_state:
            item["mismatches"].append("source changed between accepted snapshots")
        if label.startswith("AFTER_") and self.before is not None:
            old = self.before["source_state"]
            changed = sorted(p for p in set(old) | set(state) if old.get(p) != state.get(p))
            effect = {"phase": self.phase, "changed_sources": changed,
                      "before_label": self.before["label"], "after_label": label,
                      "accepted": False}
            item["phase_effect"] = effect
            self.record["phase_effects"].append(effect)
            if self.phase is not None and self.phase.startswith("TEST_") and changed:
                item["mismatches"].append("TEST changed source")
            elif self.phase == "FIX" and any(not p.startswith(self.prefixes) or not p.endswith(".rs") for p in changed):
                item["mismatches"].append("FIX changed a source outside its package")
            elif self.phase == "FMT" and any(p not in self.format_paths | set(self.before["changed_paths"]) for p in changed):
                item["mismatches"].append("FMT changed a source outside its frozen base/dirty Rust paths")
            effect["accepted"] = not item["mismatches"]
        if not item["mismatches"] and (label == "BASE" or label.startswith("AFTER_")):
            self.last_state = state

    def begin_phase(self, name, before):
        require(name in [row["name"] for row in self.cfg["phases"]] and not before["mismatches"]
                and before["complete"], "phase input snapshot acceptance")
        self.phase, self.before = name, before
        if name == "FIX":
            self.relaxed = True
