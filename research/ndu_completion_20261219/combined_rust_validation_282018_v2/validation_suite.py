"""Per-phase normal-suite records, including the existing formatter --base scope."""
class ValidationSuite:
    def __init__(self, controller):
        self.c = controller
        self.active = None
        self.records = []
        controller.report["test_reports"] = self.records

    def admit_format_base(self):
        cfg = self.c.cfg
        raw = self.c.git("FORMAT_BASE_IDENTITY", ["rev-parse", cfg["format_base"],
                                               cfg["format_base"] + "^{tree}"])
        require(raw.decode("ascii").splitlines() == [cfg["format_base"], cfg["format_base_tree"]],
                "formatter exact original base")
        self.c.git("FORMAT_BASE_ANCESTOR", ["merge-base", "--is-ancestor",
                                          cfg["format_base"], cfg["base_commit"]])
        raw = self.c.git("FORMAT_COMMITTED_RANGE", ["diff", "--name-only", "-z", "--no-renames",
            "--diff-filter=ACDMRT", cfg["format_base"], cfg["base_commit"], "--"])
        paths = [row.decode("utf-8") for row in raw.split(b"\0") if row]
        require(paths == cfg["format_all_paths"], "complete original formatter base range")
        require(sorted(path for path in paths if path.endswith(".rs")) ==
                cfg["format_rust_paths"], "all frozen Rust formatter paths")
        self.c.report["format_base_binding"] = {"base": cfg["format_base"],
            "tree": cfg["format_base_tree"], "all_paths": paths,
            "rust_paths": cfg["format_rust_paths"], "complete": True,
            "scope": "The original formatter also sees docs/config paths. Its original language selectors decide applicability; no source files are manually omitted."}

    def before_test(self, name):
        path = self.c.checkout / "codex-rs/target/nextest/local/junit.xml"
        row = {"phase": name, "path": str(path), "before": None,
               "location_basis": "nextest 0.9.111 workspace_root / store.dir / local / junit.path",
               "original_saved": False, "complete_command": False}
        self.records.append(row)
        self.active = row
        try:
            raw, receipt = exact_read(path, 16777216)
        except FileNotFoundError:
            row["before"] = {"present": False}
        else:
            row["before"] = {"present": True, "receipt": receipt}
            # Previous phase already retained its whole original. This is a later observation.
        self.c.ev.put(name + ".JUNIT_BEFORE.json",
                      (json.dumps(row, sort_keys=True) + "\n").encode())

    def capture_junit(self, success):
        row = self.active
        require(row is not None, "JUnit belongs to an entered test phase")
        path = Path(row["path"])
        try:
            raw, receipt = exact_read(path, 16777216)
        except FileNotFoundError:
            row["after"] = {"present": False}
            require(not success, "successful nextest command produced no JUnit")
            return
        row["after"] = {"present": True, "receipt": receipt}
        previous = row["before"]
        row["physically_changed_since_before"] = (
            not previous["present"] or receipt["identity"] != previous["receipt"]["identity"])
        suffix = ".original.xml" if success else ".failure-observation.xml"
        self.c.ev.put(row["phase"] + ".NEXTEST_JUNIT" + suffix, raw)
        row["original_saved"] = True
        row["complete_command"] = success
        row["scope"] = ("Complete original after a successful command."
                        if success else "Complete observed file; freshness is explicit and producer completion is not inferred.")
        require(not success or row["physically_changed_since_before"],
                "successful nextest did not replace the preceding phase JUnit")

    def record_format_input(self, before):
        cfg = self.c.cfg
        paths = sorted(set(cfg["format_all_paths"]) | set(before["changed_paths"]))
        self.c.report["format_applicability"] = {
            "argv": ["just", "fmt", "--base", cfg["format_base"]],
            "all_flag": False, "base": cfg["format_base"],
            "normal_input_paths": paths,
            "rust_paths": sorted(set(cfg["format_rust_paths"]) | set(before["changed_paths"])),
            "head_and_index_rewritten": False,
            "scope": "Normal --base API; committed paths and normal FIX changes, within the validation checkout only."}
