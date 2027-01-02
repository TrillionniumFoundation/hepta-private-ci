"""Verified command/snapshot controller; uses the entry's pinned I/O namespace."""
class Controller:
    def __init__(self, cfg, checkout, control, evidence, report, deadline):
        self.cfg, self.checkout, self.control = cfg, checkout, control
        self.ev, self.report, self.deadline = evidence, report, deadline
        self.counter = 0
        self.target = Path(os.environ["CARGO_TARGET_DIR"]).resolve(strict=True)
        self.closing = False
        self.close_deadline = None
        self.index_bank = {}
        self.staged_cached_pin = None
        self.effects = PostprocessEffects(self)

    def command(self, name, argv, seconds=20, cwd=None, admitted=True, input_bytes=None, environment=None):
        require(not self.ev.failed, "retention failed before next command")
        require(self.counter < self.cfg["limits"]["command_count_max"], "command count")
        self.counter += 1
        limit = self.close_deadline if self.closing else self.deadline
        remaining = limit - time.monotonic()
        require(remaining > 0, "command deadline exhausted before spawn")
        seconds = min(seconds, remaining)
        item = {"ordinal": self.counter, "name": name, "argv": argv,
                "cwd": str(cwd or self.checkout), "spawn_attempted": False,
                "spawn_returned": False, "pid": None, "returncode": None,
                "stdout_eof": False, "stderr_eof": False, "errors": [], "cleanup": [],
                "group_absent": False, "passed": False, "admitted_phase": admitted}
        if input_bytes is not None:
            require(type(input_bytes) is bytes and len(input_bytes) <= 65536,
                    "bounded regular-file command input")
            item["stdin"] = {"kind": "pinned_readonly_regular_file", "expected": pin(input_bytes),
                             "saved_complete": False, "parent_fd_closed": False,
                             "readback_after_complete": False,
                             "scope": "Finite regular file at offset zero; no synchronous PIPE writer. Protocol EOF is validated from the complete batch response."}
        if environment is not None:
            allowed = {"TMPDIR", "TMP", "TEMP", "HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT",
                       "HEPTA_CANONICAL_GENERATION_QUALIFICATION_SHA256", "HEPTA_TEST_SOCKET_TMPDIR",
                       "HIA_VALIDATION_TMP_ROOT", "CARGO_BIN_EXE_codex", "HEPTA_COGNITIVE_TEST_CODEX_EXE",
                       "CARGO_BIN_EXE_codex-code-mode-host", "CARGO_BIN_EXE_codex_code_mode_host",
                       "CARGO_BIN_EXE_codex-linux-sandbox", "CARGO_BIN_EXE_codex_linux_sandbox",
                       "CARGO_BIN_EXE_test_stdio_server", "CARGO_BIN_EXE_test_streamable_http_server",
                       "CARGO_BIN_EXE_codex-mcp-server", "CARGO_BIN_EXE_codex_mcp_server"}
            require(type(environment) is dict and set(environment) <= allowed
                    and all(type(value) is str and 0 < len(value) <= 4096
                            and not any(ord(char) < 32 or ord(char) == 127 for char in value)
                            for value in environment.values()), "explicit prerequisite environment fields")
            item["environment_overrides"] = dict(environment)
        self.report["commands"].append(item)
        label = str(self.counter).zfill(3) + "_" + name
        self.ev.put(label + ".INTENT.json", (json.dumps(item, sort_keys=True) + "\n").encode())
        sinks = {}
        proc = None
        input_fd = None
        input_path = None
        selector = selectors.DefaultSelector()
        first = None
        observed = {"stdout": hashlib.sha256(), "stderr": hashlib.sha256()}
        observed_sizes = {"stdout": 0, "stderr": 0}
        terminate_at = None
        try:
            for stream in ("stdout", "stderr"):
                sinks[stream] = self.ev.open(label + "." + stream, stream=True)
            if input_bytes is not None:
                input_path = self.ev.root / (label + ".stdin")
                item["stdin"]["saved"] = self.ev.put(label + ".stdin", input_bytes)
                item["stdin"]["saved_complete"] = True
                saved, receipt = exact_read(input_path, 65536)
                item["stdin"]["before"] = receipt
                require(saved == input_bytes, "stdin complete saved readback")
                input_fd = os.open(input_path, os.O_RDONLY | os.O_NOFOLLOW)
                item["stdin"]["fd_opened"] = True
                item["stdin"]["fd_identity"] = identity(os.fstat(input_fd))
                require(item["stdin"]["fd_identity"] == receipt["identity"], "stdin open identity")
                require(os.lseek(input_fd, 0, os.SEEK_CUR) == 0, "stdin initial offset")
            env = dict(os.environ)
            if environment is not None:
                env.update(environment)
            env["GIT_OPTIONAL_LOCKS"] = "0"
            env["GIT_TERMINAL_PROMPT"] = "0"
            item["spawn_attempted"] = True
            owner_pid = os.getpid()
            proc = subprocess.Popen(argv, cwd=cwd or self.checkout, env=env,
                                    stdin=subprocess.DEVNULL if input_fd is None else input_fd,
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True,
                                    preexec_fn=lambda: child_setup(max(1, int(seconds)), self.cfg["limits"]["command_memory_as_bytes"], owner_pid))
            item["spawn_returned"] = True
            item["pid"] = proc.pid
            if input_fd is not None:
                closing_fd, input_fd = input_fd, None
                os.close(closing_fd)
                item["stdin"]["parent_fd_closed"] = True
            for stream, pipe in (("stdout", proc.stdout), ("stderr", proc.stderr)):
                os.set_blocking(pipe.fileno(), False)
                selector.register(pipe, selectors.EVENT_READ, stream)
            stop = time.monotonic() + seconds
            while selector.get_map() or proc.poll() is None:
                now = time.monotonic()
                if now >= stop and first is None:
                    first = Refusal("command wall deadline exceeded")
                    item["errors"].append(describe(first))
                if first is not None and terminate_at is None:
                    terminate_at = now
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    except BaseException as error:
                        item["cleanup"].append(describe(error))
                if terminate_at is not None and now - terminate_at >= self.cfg["limits"]["cleanup_seconds"]:
                    break
                for key, _ in selector.select(0.1):
                    stream = key.data
                    try:
                        raw = os.read(key.fileobj.fileno(), 65536)
                    except BlockingIOError:
                        continue
                    if not raw:
                        item[stream + "_eof"] = True
                        selector.unregister(key.fileobj)
                        continue
                    observed[stream].update(raw)
                    observed_sizes[stream] += len(raw)
                    if first is None:
                        try:
                            self.ev.write(sinks[stream], raw)
                        except BaseException as error:
                            first = error
                            item["errors"].append(describe(error))
            if proc.poll() is not None:
                item["returncode"] = proc.returncode
            else:
                raise Refusal("child termination unknown after cleanup window")
            if first is None:
                require(proc.returncode == 0, "command nonzero exit")
                require(item["stdout_eof"] and item["stderr_eof"], "command streams incomplete")
        except BaseException as error:
            if first is None:
                first = error
                item["errors"].append(describe(error))
            else:
                item["cleanup"].append(describe(error))
        finally:
            if input_fd is not None:
                closing_fd, input_fd = input_fd, None
                try:
                    os.close(closing_fd)
                    item["stdin"]["parent_fd_closed"] = True
                except BaseException as error:
                    item["cleanup"].append(describe(error))
                    if first is None:
                        first = error
            if proc is not None:
                try:
                    if group_present(proc.pid):
                        item["group_cleanup_required"] = True
                        os.killpg(proc.pid, signal.SIGKILL)
                        if first is None:
                            first = Refusal("owned process group remained after normal command return")
                            item["errors"].append(describe(first))
                    proc.wait(timeout=self.cfg["limits"]["cleanup_seconds"])
                    item["returncode"] = proc.returncode
                    item["group_absent"] = not group_present(proc.pid)
                    require(item["group_absent"], "owned process group not confirmed absent")
                except BaseException as error:
                    item["cleanup"].append(describe(error))
                    if first is None:
                        first = error
                for pipe in (proc.stdout, proc.stderr):
                    try:
                        pipe.close()
                    except BaseException as error:
                        item["cleanup"].append(describe(error))
                        if first is None:
                            first = error
            if input_bytes is not None and item["stdin"]["saved_complete"]:
                try:
                    saved, receipt = exact_read(input_path, 65536)
                    item["stdin"]["after"] = receipt
                    require(saved == input_bytes, "stdin content changed")
                    require(receipt == item["stdin"]["before"], "stdin identity changed")
                    item["stdin"]["readback_after_complete"] = True
                except BaseException as error:
                    item["cleanup"].append(describe(error))
                    if first is None:
                        first = error
            try:
                selector.close()
            except BaseException as error:
                item["cleanup"].append(describe(error))
                if first is None:
                    first = error
            for stream, sink in sinks.items():
                item[stream + "_prefix"] = sink["record"]
                item[stream + "_observed"] = {"bytes": observed_sizes[stream],
                                             "sha256": observed[stream].hexdigest()}
                try:
                    self.ev.close(sink)
                except BaseException as error:
                    item["cleanup"].append(describe(error))
                    if first is None:
                        first = error
        item["passed"] = first is None
        try:
            self.ev.put(label + ".RETURN.json", (json.dumps(item, sort_keys=True) + "\n").encode())
        except BaseException as error:
            item["cleanup"].append(describe(error))
            item["passed"] = False
            if first is None:
                first = error
        if first is not None:
            raise first
        return (self.ev.root / (label + ".stdout")).read_bytes()

    def git(self, name, args, input_bytes=None):
        return self.command(name, ["git", "-c", "core.preloadIndex=false",
                                  "-c", "core.fsmonitor=false", *args], admitted=False,
                            input_bytes=input_bytes)

    def snapshot(self, label, expect_clean=False):
        item = {"label": label, "inputs": [], "targets": [], "mismatches": [], "complete": False}
        strict = label != "FAILURE_AFTER"
        self.report["snapshots"].append(item)
        new_targets = [x["path"] for x in self.cfg["changes"] if x["before_absent"]]
        if expect_clean and new_targets:
            rows = self.git(label + "_NEW_TARGET_TREE_ABSENCE",
                            ["ls-tree", "-z", "--full-tree", self.cfg["base_commit"], "--", *new_targets])
            item["new_target_tree_absence"] = {"commit": self.cfg["base_commit"],
                                               "paths": new_targets, "raw_pin": pin(rows),
                                               "empty": rows == b""}
            if rows:
                item["mismatches"].append("new target exists in fixed baseline Git tree")
        head = self.git(label + "_HEAD", ["rev-parse", "HEAD", "HEAD^{tree}"])
        item["head_lines"] = head.decode("ascii").splitlines()
        if item["head_lines"] != [self.cfg["base_commit"], self.cfg["base_tree"]]:
            item["mismatches"].append("validation HEAD/tree changed")
        for name, args in [
            ("STATUS", ["status", "--porcelain=v1", "-z", "--untracked-files=all"]),
            ("CACHED", ["diff", "--cached", "--binary", "--no-ext-diff", "--no-textconv"]),
            ("UNSTAGED", ["diff", "--binary", "--no-ext-diff", "--no-textconv"]),
            ("TOTAL", ["diff", "HEAD", "--binary", "--no-ext-diff", "--no-textconv"]),
            ("NAMES", ["diff", "HEAD", "--name-only", "-z", "--no-ext-diff", "--no-textconv"]),
        ]:
            raw = self.git(label + "_" + name, args)
            item[name.lower() + "_pin"] = pin(raw)
            if name == "CACHED":
                if label == "BASE":
                    self.staged_cached_pin = pin(raw)
                elif not expect_clean:
                    if pin(raw) != self.staged_cached_pin:
                        item["mismatches"].append("Git index staged contents changed")
            if name == "STATUS":
                status_raw = raw
            if name == "NAMES":
                changed_names = [p.decode("utf-8") for p in raw.split(b"\0") if p]
        self.effects.paths(item, label, expect_clean, status_raw, changed_names)
        index_name = self.git(label + "_INDEX_PATH", ["rev-parse", "--git-path", "index"]).decode().strip()
        index_path = Path(index_name)
        if not index_path.is_absolute():
            index_path = self.checkout / index_path
        index_raw, index_receipt = exact_read(index_path, 16777216)
        item["index_receipt"] = index_receipt
        index_sha = index_receipt["pin"]["sha256"]
        if index_sha not in self.index_bank:
            saved_name = label + ".git_index.original"
            self.ev.put(saved_name, index_raw)
            self.index_bank[index_sha] = saved_name
        item["index_complete_original"] = self.index_bank[index_sha]
        if label == "BASE":
            rows = self.git(label + "_INDEX_ROWS", ["ls-files", "--stage", "-z"])
            item["index_rows_pin"] = pin(rows)
        for spec in self.cfg["build_inputs"]:
            raw, receipt = exact_read(self.checkout / spec["path"], 16777216)
            item["inputs"].append(receipt)
            if pin(raw) != {"bytes": spec["bytes"], "sha256": spec["sha256"]}:
                item["mismatches"].append("build input drift: " + spec["path"])
        for spec in self.cfg["changes"]:
            target = self.checkout / spec["path"]
            if spec["before_absent"]:
                try:
                    target.lstat()
                except FileNotFoundError:
                    receipt = absent_target(target, self.checkout)
                    item["targets"].append(receipt)
                    self.ev.put(label + "_" + target.name + ".ABSENCE.json",
                                (json.dumps(receipt, sort_keys=True) + "\n").encode())
                    if not expect_clean:
                        item["mismatches"].append("expected added target is absent: " + spec["path"])
                    continue
                if expect_clean:
                    item["mismatches"].append("new target exists in base filesystem: " + spec["path"])
            raw, receipt = exact_read(target, 1048576)
            item["targets"].append(receipt)
            self.ev.put(label + "_TARGET_" + hashlib.sha256(spec["path"].encode()).hexdigest() + ".rs", raw)
        self.effects.sources(item, label, expect_clean)
        item["complete"] = True
        self.ev.put(label + ".SNAPSHOT.json", (json.dumps(item, sort_keys=True) + "\n").encode())
        if strict:
            require(not item["mismatches"], "snapshot has recorded mismatches")
        return item

