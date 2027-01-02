"""V5: real fixed-base fixture and Cargo-artifact prerequisites, no substitutes."""
import gzip
import io
import tarfile

class ValidationPrerequisites:
    def __init__(self, control):
        self.c, self.cfg, self.ev = control, control.cfg["prerequisites"], control.ev
        self.report = {"status": "NOT_ENTERED", "source_before": [], "source_after": [],
                       "captures": [], "file_checks": [], "binary_checks": [],
                       "stages_entered": [], "stages_completed": [], "secondary": [],
                       "archive_saved": False, "failure_prefix_complete": False}
        control.report["prerequisites"] = self.report
        self.root = None
        self.fixture_records = None
        self.binary = None
        self.environment = None
        self.socket_record = None

    def require_time(self):
        limit = self.c.close_deadline if self.c.closing else self.c.deadline
        require(time.monotonic() < limit, "prerequisite observation deadline")
        require(not self.ev.failed, "prerequisite retention latch")

    def check_sources(self, field):
        rows = self.report.setdefault(field, [])
        for spec in self.cfg["sources"]:
            self.require_time()
            raw, observed = exact_read(self.c.checkout / spec["path"], 1048576)
            rows.append(observed)
            require(pin(raw) == spec["pin"], "prerequisite fixed source changed")

    def capture(self, path, name, maximum):
        self.require_time()
        row = {"path": str(path), "name": name, "complete": False, "secondary": []}
        self.report["captures"].append(row)
        fd = None
        sink = None
        first = None
        try:
            before = path.lstat()
            row["before"] = identity(before)
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                    and 0 <= before.st_size <= maximum, "bounded prerequisite file")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            require(identity(os.fstat(fd)) == row["before"], "prerequisite open identity")
            sink = self.ev.open(name)
            row["saved_prefix"] = sink["record"]
            remaining = before.st_size
            while remaining:
                self.require_time()
                block = os.read(fd, min(65536, remaining))
                require(bool(block), "prerequisite file early EOF")
                self.ev.write(sink, block)
                remaining -= len(block)
            require(os.read(fd, 1) == b"", "prerequisite file trailing bytes")
            row["fd_after"] = identity(os.fstat(fd))
            row["path_after"] = identity(path.lstat())
            require(row["fd_after"] == row["path_after"] == row["before"],
                    "prerequisite file changed during copy")
        except BaseException as error:
            first = error
            row["primary"] = describe(error)
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    row["input_closed"] = True
                except BaseException as error:
                    row["secondary"].append(describe(error))
                    if first is None:
                        first = error
                        row["primary"] = describe(error)
            if sink is not None:
                try:
                    self.ev.close(sink)
                except BaseException as error:
                    row["secondary"].append(describe(error))
                    if first is None:
                        first = error
                        row["primary"] = describe(error)
        if first is not None:
            raise first
        row["complete"] = True
        return row["saved_prefix"]

    def inventory(self):
        result = {}
        if self.root is None or not self.root.exists():
            return result
        require(stat.S_ISDIR(self.root.lstat().st_mode)
                and all(not path.is_symlink() for path in (self.root, *self.root.parents)),
                "fixture root remains a physical directory")
        pending = [self.root]
        seen = 0
        while pending:
            self.require_time()
            directory = pending.pop()
            with os.scandir(directory) as entries:
                for entry in entries:
                    seen += 1
                    require(seen <= 96, "prerequisite population bound")
                    path = Path(entry.path)
                    value = path.lstat()
                    name = path.relative_to(self.root).as_posix()
                    require(len(path.relative_to(self.root).parts) <= 5,
                            "prerequisite depth bound")
                    if stat.S_ISDIR(value.st_mode):
                        pending.append(path)
                    else:
                        require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1,
                                "prerequisite population type")
                        result[name] = identity(value)
        return result

    def observe_record(self, expected, label):
        self.require_time()
        path = Path(expected["path"])
        require(path.is_relative_to(self.root), "fixture record outside private root")
        maximum = (self.cfg["fixture_archive_bytes_max"]
                   if path == self.root / "agentd-fixture-preparation.tar.gz"
                   else self.cfg["fixture_file_bytes_max"])
        raw, receipt = exact_read(path, maximum)
        self.report["file_checks"].append({"label": label, "observation": receipt})
        original = list(expected["identity"])
        original[-2:] = [str(value) for value in original[-2:]]
        require(receipt["pin"] == {"bytes": expected["bytes"], "sha256": expected["sha256"]}
                and receipt["identity"] == original
                and stat.S_IMODE(int(receipt["identity"][2])) == expected["mode"],
                "original fixture file bytes/identity changed")
        return raw

    def check_fixture(self, label):
        require(self.fixture_records is not None, "fixture not admitted")
        population = self.inventory()
        self.report.setdefault("populations", []).append({"label": label, "files": population})
        require(set(population) == set(self.fixture_records), "fixture complete population changed")
        socket_rows = []
        self.report.setdefault("socket_checks", []).append({"label": label, "observations": socket_rows})
        for name, expected in self.socket_record["ancestors"].items():
            value = Path(name).lstat()
            observed = [value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid]
            socket_rows.append({"path": name, "identity": observed})
            require(stat.S_ISDIR(value.st_mode) and observed == expected, "fixture socket ancestry changed")
        for expected in self.fixture_records.values():
            self.observe_record(expected, label)

    def observe_binary(self, label):
        require(self.binary is not None, "binary not bound")
        path = Path(self.binary["path"])
        self.require_time()
        row = {"label": label, "path": str(path), "bytes": 0,
               "sha256": hashlib.sha256(b"").hexdigest(), "complete": False, "secondary": []}
        self.report["binary_checks"].append(row)
        first = None
        fd = None
        digest = hashlib.sha256()
        try:
            before = path.lstat()
            row["before"] = identity(before)
            require(path.resolve(strict=True) == path
                    and path.is_relative_to(self.c.checkout / "codex-rs/target")
                    and stat.S_ISREG(before.st_mode) and before.st_nlink >= 1
                    and before.st_mode & 0o111
                    and 0 < before.st_size <= self.cfg["binary_bytes_max"],
                    "actual Cargo executable location/type/size")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            require(identity(os.fstat(fd)) == row["before"], "binary open identity")
            remaining = before.st_size
            while remaining:
                self.require_time()
                block = os.read(fd, min(65536, remaining))
                require(bool(block), "binary early EOF")
                digest.update(block)
                row["bytes"] += len(block)
                row["sha256"] = digest.hexdigest()
                remaining -= len(block)
            require(os.read(fd, 1) == b"", "binary trailing bytes")
            row["fd_after"] = identity(os.fstat(fd))
            row["path_after"] = identity(path.lstat())
            require(row["fd_after"] == row["path_after"] == row["before"], "binary changed during read")
        except BaseException as error:
            first = error
            row["primary"] = describe(error)
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    row["closed"] = True
                except BaseException as error:
                    row["secondary"].append(describe(error))
                    if first is None:
                        first = error
                        row["primary"] = describe(error)
        if first is not None:
            raise first
        row["complete"] = True
        if "pin" in self.binary:
            require({"bytes": row["bytes"], "sha256": row["sha256"]} == self.binary["pin"]
                    and row["before"] == self.binary["identity"], "built binary changed before/after TEST")
        else:
            self.binary["pin"] = {"bytes": row["bytes"], "sha256": row["sha256"]}
            self.binary["identity"] = row["before"]

    def prepare_fixture(self):
        temp_parent = Path(os.environ["RUNNER_TEMP"])
        require(temp_parent.is_absolute() and ".." not in temp_parent.parts
                and all(not path.is_symlink() for path in (temp_parent, *temp_parent.parents)),
                "physical runner temporary directory")
        run_id, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
        require(run_id.isdecimal() and attempt == "1", "fixed physical operation suffix")
        private = temp_parent / ("pf5-" + run_id + "-" + attempt)
        self.report["private_work_directory"] = str(private)
        self.root = private / "inputs"
        self.report["fixture_output"] = str(self.root)
        self.require_time()
        private.mkdir(mode=0o700)
        self.report["private_directory_created"] = True
        temporary = private / "tmp"
        temporary.mkdir(mode=0o700)
        self.report["temporary_directory_created"] = True
        python = Path(sys.executable).resolve(strict=True)
        python_raw, python_before = exact_read(python, self.cfg["fixture_file_bytes_max"])
        self.report["python_before"] = python_before
        require(python_before["identity"][2] & 0o111, "actual fixture Python executable")
        argv = [str(python), "-B", str(self.c.checkout / "hia/prepare_agentd_fixture_inputs.py"),
                "--repo", str(self.c.checkout), "--output", str(self.root),
                "--socket-parent", str(temp_parent), "--python", str(python)]
        self.report["stages_entered"].append("FIXTURE")
        raw = self.c.command("PREREQ_FIXTURE", argv, self.cfg["fixture_wall_seconds"],
                             self.c.checkout, admitted=False,
                             environment={"TMPDIR": str(temporary), "TMP": str(temporary),
                                          "TEMP": str(temporary)})
        require(0 < len(raw) <= 65536, "fixture final stdout bound")
        summary = json.loads(raw)
        self.report["fixture_summary"] = summary
        require(summary.get("schema") == "codex.hia.agentd-fixture-preparation.v1"
                and summary.get("passed") is True and summary.get("qualification_only") is True
                and summary.get("production_model_binding_qualified") is False
                and summary.get("original_engine_cases") == 7
                and summary.get("original_invalid_payload_cases") == 2,
                "original fixture qualification not complete")
        saved_bundle = self.capture(self.root / "bundle.json", "PREREQ_FIXTURE_BUNDLE.original.json", 1048576)
        bundle_before_identity = self.report["captures"][-1]["before"]
        bundle_raw, _ = exact_read(self.ev.root / "PREREQ_FIXTURE_BUNDLE.original.json", 1048576)
        bundle = json.loads(bundle_raw)
        self.report["bundle"] = bundle
        entries = bundle["entries"]
        require(bundle["schema"] == "codex.hia.agentd-fixture-preparation-bundle.v1"
                and bundle["all_members_read_back"] is True
                and set(entries) == set(self.cfg["fixture_archive_members"]),
                "fixture bundle exact population")
        require(all(expected["path"] == str(self.root / name)
                    for name, expected in entries.items()), "fixture entry path binding")
        archive_path = self.root / "agentd-fixture-preparation.tar.gz"
        require(bundle["archive"]["path"] == str(archive_path), "fixture archive path")
        saved = self.capture(archive_path, "PREREQ_FIXTURE_ARCHIVE.original.tar.gz",
                             self.cfg["fixture_archive_bytes_max"])
        require({key: saved[key] for key in ("bytes", "sha256")} ==
                {key: bundle["archive"][key] for key in ("bytes", "sha256")},
                "fixture archive complete copy pin")
        archive_raw, _ = exact_read(self.ev.root / saved["name"], self.cfg["fixture_archive_bytes_max"])
        with gzip.GzipFile(fileobj=io.BytesIO(archive_raw)) as compressed:
            expanded = compressed.read(self.cfg["fixture_expanded_bytes_max"] + 1)
        require(len(expanded) <= self.cfg["fixture_expanded_bytes_max"], "fixture expanded bound")
        members = []
        self.report["archive_members"] = members
        with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
            for member in archive:
                require(member.isfile() and member.name in entries
                        and member.name not in [item["name"] for item in members],
                        "fixture archive type/name/duplicate")
                expected = entries[member.name]
                require(member.size == expected["bytes"] and member.mode == expected["mode"],
                        "fixture member length/mode")
                with archive.extractfile(member) as stream:
                    content = stream.read(member.size + 1)
                observed = {"name": member.name, **pin(content)}
                members.append(observed)
                require(pin(content) == {"bytes": expected["bytes"], "sha256": expected["sha256"]},
                        "fixture member complete bytes")
        require({item["name"] for item in members} == set(entries), "fixture full archive members")
        self.report["archive_saved"] = True
        preparation = json.loads(self.observe_record(entries["preparation.json"], "PREPARED"))
        environment = preparation["environment"]
        require(preparation.get("schema") == "codex.hia.agentd-fixture-preparation.v1"
                and preparation.get("passed") is True and preparation.get("qualification_only") is True
                and preparation.get("production_model_binding_qualified") is False
                and environment == summary["environment"] and summary["archive"] == bundle["archive"]
                and preparation["source_root"] == str(self.c.checkout)
                and preparation["inputs_unchanged"] is True
                and preparation["actual_current_inspect"] is True
                and preparation["original_engine_cases"] == 7
                and preparation["original_invalid_payload_cases"] == 2
                and preparation["skipped"] == 0, "fixture actual preparation join")
        require(set(environment) == set(self.cfg["fixture_environment_keys"])
                and environment["HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT"] ==
                    str(self.root / "QUALIFICATION_INPUT.json")
                and environment["HEPTA_CANONICAL_GENERATION_QUALIFICATION_SHA256"] ==
                    entries["QUALIFICATION_INPUT.json"]["sha256"]
                and environment["HEPTA_TEST_SOCKET_TMPDIR"] == preparation["socket"]["path"]
                and environment["HIA_VALIDATION_TMP_ROOT"] == preparation["socket"]["path"],
                "fixture environment comes only from original completed producer")
        require(set(preparation["sources"]) == set(self.cfg["fixture_source_paths"]),
                "complete original fixture sources")
        require(preparation["wheel_selection"] == self.cfg["wheel"]
                and {"bytes": entries["python"]["bytes"], "sha256": entries["python"]["sha256"]} == pin(python_raw),
                "original wheel and copied interpreter binding")
        for key, spec in preparation["sources"].items():
            expected = next(item for item in self.cfg["sources"] if item["path"] == key)
            require({"bytes": spec["bytes"], "sha256": spec["sha256"]} == expected["pin"],
                    "fixture original source identity")
        _, python_after = exact_read(python, self.cfg["fixture_file_bytes_max"])
        self.report["python_after"] = python_after
        require(python_after == python_before and preparation["original_python"]["sha256"] == pin(python_raw)["sha256"],
                "fixture original interpreter changed")
        _, bundle_observed = exact_read(self.root / "bundle.json", 1048576)
        require(bundle_observed["pin"] == {key: saved_bundle[key] for key in ("bytes", "sha256")}
                and bundle_observed["identity"] == bundle_before_identity,
                "original fixture bundle changed after its saved readback")
        bundle_stat = (self.root / "bundle.json").lstat()
        bundle_record = {"path": str(self.root / "bundle.json"), **bundle_observed["pin"],
                         "mode": stat.S_IMODE(bundle_stat.st_mode),
                         "identity": bundle_observed["identity"]}
        self.socket_record = preparation["socket"]
        self.fixture_records = {**entries, "agentd-fixture-preparation.tar.gz": bundle["archive"],
                                "bundle.json": bundle_record}
        self.environment = {**environment, "TMPDIR": str(temporary), "TMP": str(temporary),
                            "TEMP": str(temporary)}
        self.check_fixture("AFTER_PREPARATION")
        self.report["stages_completed"].append("FIXTURE")

    def prepare_binary(self):
        self.report["stages_entered"].append("RUNTIME_BINARY")
        workspace = self.c.checkout / "codex-rs"
        raw = self.c.command("PREREQ_CARGO_METADATA",
                             ["cargo", "metadata", "--no-deps", "--format-version=1", "--locked"],
                             30, workspace, admitted=False)
        metadata = json.loads(raw)
        target_path = Path(metadata["target_directory"])
        require(target_path.is_absolute(), "Cargo metadata absolute target directory")
        target_directory = target_path.resolve()
        require(target_directory == (workspace / "target").resolve(),
                "Cargo metadata target directory")
        packages = [item for item in metadata["packages"] if item["name"] == "codex-cli"]
        require(len(packages) == 1, "unique real codex-cli package")
        package = packages[0]
        require(Path(package["manifest_path"]).resolve(strict=True) == workspace / "cli/Cargo.toml",
                "real runtime binary owner manifest")
        targets = [item for item in package["targets"] if item["name"] == "codex" and "bin" in item["kind"]]
        require(len(targets) == 1, "real codex binary target")
        target = targets[0]
        raw = self.c.command("PREREQ_CODEX_BUILD", self.cfg["binary_argv"],
                             self.cfg["binary_wall_seconds"], workspace, admitted=False)
        found = []
        for line in raw.splitlines():
            try:
                item = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if not isinstance(item, dict) or item.get("reason") != "compiler-artifact":
                continue
            actual_target = item.get("target", {})
            if item.get("package_id") != package["id"] or actual_target.get("name") != "codex":
                continue
            require(actual_target.get("kind") == target["kind"]
                    and actual_target.get("src_path") == target["src_path"]
                    and item.get("profile", {}).get("test") is False,
                    "Cargo artifact actual binary target")
            executable = item.get("executable")
            require(isinstance(executable, str) and Path(executable).is_absolute(),
                    "Cargo artifact actual executable")
            candidate = {"path": str(Path(executable).resolve(strict=True)),
                         "package_id": package["id"], "target": "codex",
                         "source_path": target["src_path"], "target_directory": str(target_directory)}
            require(not found or all(candidate == previous for previous in found),
                    "runtime compiler artifacts ambiguous")
            found.append(candidate)
        require(bool(found), "Cargo emitted no actual codex executable")
        self.binary = found[0]
        self.report["binary"] = self.binary
        self.observe_binary("AFTER_BUILD")
        self.environment.update({"CARGO_BIN_EXE_codex": self.binary["path"],
                                 "HEPTA_COGNITIVE_TEST_CODEX_EXE": self.binary["path"]})
        self.report["stages_completed"].append("RUNTIME_BINARY")

    def prepare(self):
        self.report["status"] = "PREPARING"
        self.check_sources("source_before")
        self.prepare_fixture()
        self.prepare_binary()
        self.check_sources("source_after")
        self.report["bound_environment"] = self.environment
        self.report["status"] = "PREPARED_NOT_TESTED"
        self.ev.put("PREREQUISITES_READY.json", (json.dumps(self.report, sort_keys=True) + "\n").encode())

    def check_test_boundary(self, label):
        self.check_sources("source_" + label.lower())
        self.check_fixture(label)
        self.observe_binary(label)
        self.report.setdefault("test_boundary_completed", []).append(label)
        self.ev.put("PREREQ_" + label + ".json",
                    (json.dumps(self.report, sort_keys=True) + "\n").encode())

    def retain_failure_prefix(self):
        if self.root is None or not self.report.get("private_directory_created", False):
            return
        population = self.inventory()
        self.report["failure_population"] = population
        if self.report["archive_saved"]:
            self.report["failure_prefix_scope"] = ("The original complete fixture archive is retained. "
                "This population is a later metadata observation, not a second full file snapshot.")
            return
        allowed = set(self.cfg["fixture_archive_members"]) | {
            "agentd-fixture-preparation.tar.gz", "bundle.json", "engine-tests.stdout", "engine-tests.stderr"}
        require(set(population) <= allowed, "unexpected fixture failure population")
        require(sum(int(row[6]) for row in population.values()) <= self.cfg["failure_prefix_bytes_max"],
                "fixture failure bytes exceed separate observation bound")
        for index, name in enumerate(sorted(population)):
            self.capture(self.root / name, "PREREQ_FAILURE_" + str(index).zfill(2) + ".original",
                         self.cfg["failure_prefix_bytes_max"])
        self.report["failure_prefix_complete"] = True
