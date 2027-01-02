"""Verified command/snapshot controller; uses the entry's pinned I/O namespace."""
class Controller:
    def __init__(self, cfg, checkout, control, evidence, report, deadline):
        self.cfg, self.checkout, self.control = cfg, checkout, control
        self.ev, self.report, self.deadline = evidence, report, deadline
        self.counter = 0
        self.closing = False
        self.close_deadline = None
        self.index_bank = {}
        self.staged_cached_pin = None

    def command(self, name, argv, seconds=20, cwd=None, admitted=True):
        require(not self.ev.failed, "retention failed before next command")
        require(self.counter < 128, "command count")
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
        self.report["commands"].append(item)
        label = str(self.counter).zfill(3) + "_" + name
        self.ev.put(label + ".INTENT.json", (json.dumps(item, sort_keys=True) + "\n").encode())
        sinks = {}
        proc = None
        selector = selectors.DefaultSelector()
        first = None
        observed = {"stdout": hashlib.sha256(), "stderr": hashlib.sha256()}
        observed_sizes = {"stdout": 0, "stderr": 0}
        terminate_at = None
        try:
            for stream in ("stdout", "stderr"):
                sinks[stream] = self.ev.open(label + "." + stream, stream=True)
            env = dict(os.environ)
            env["GIT_OPTIONAL_LOCKS"] = "0"
            env["GIT_TERMINAL_PROMPT"] = "0"
            item["spawn_attempted"] = True
            owner_pid = os.getpid()
            proc = subprocess.Popen(argv, cwd=cwd or self.checkout, env=env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True,
                                    preexec_fn=lambda: child_setup(max(1, int(seconds)), self.cfg["limits"]["command_memory_as_bytes"], owner_pid))
            item["spawn_returned"] = True
            item["pid"] = proc.pid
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

    def git(self, name, args):
        return self.command(name, ["git", "-c", "core.preloadIndex=false",
                                  "-c", "core.fsmonitor=false", *args], admitted=False)

    def snapshot(self, label, expect_clean=False):
        item = {"label": label, "inputs": [], "targets": [], "mismatches": [], "complete": False}
        strict = label != "FAILURE_AFTER"
        self.report["snapshots"].append(item)
        head = self.git(label + "_HEAD", ["rev-parse", "HEAD", "HEAD^{tree}"])
        item["head_lines"] = head.decode("ascii").splitlines()
        if item["head_lines"][0] != self.cfg["base_commit"]:
            item["mismatches"].append("validation HEAD changed")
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
                if label == "STAGED":
                    self.staged_cached_pin = pin(raw)
                elif not expect_clean:
                    if pin(raw) != self.staged_cached_pin:
                        item["mismatches"].append("staged patch changed")
            if name == "STATUS":
                if expect_clean and raw:
                    item["mismatches"].append("base checkout not clean")
                elif not expect_clean:
                    allowed = {x["path"].encode() for x in self.cfg["changes"]}
                    for row in [x for x in raw.split(b"\0") if x]:
                        if row[:3] not in (b"M  ", b" M ", b"MM ") or row[3:] not in allowed:
                            item["mismatches"].append("unexpected tracked or untracked status entry")
            if name == "NAMES":
                item["changed_paths"] = [p.decode("utf-8") for p in raw.split(b"\0") if p]
                expected = sorted(x["path"] for x in self.cfg["changes"])
                if sorted(item["changed_paths"]) != ([] if expect_clean else expected):
                    item["mismatches"].append("unexpected source delta")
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
        if label in ("BASE", "STAGED"):
            rows = self.git(label + "_INDEX_ROWS", ["ls-files", "--stage", "-z"])
            item["index_rows_pin"] = pin(rows)
        for spec in self.cfg["build_inputs"]:
            raw, receipt = exact_read(self.checkout / spec["path"], 16777216)
            item["inputs"].append(receipt)
            if pin(raw) != {"bytes": spec["bytes"], "sha256": spec["sha256"]}:
                item["mismatches"].append("build input drift: " + spec["path"])
        for spec in self.cfg["changes"]:
            raw, receipt = exact_read(self.checkout / spec["path"], 1048576)
            item["targets"].append(receipt)
            self.ev.put(label + "_" + Path(spec["path"]).name, raw)
        item["complete"] = True
        self.ev.put(label + ".SNAPSHOT.json", (json.dumps(item, sort_keys=True) + "\n").encode())
        if strict:
            require(not item["mismatches"], "snapshot has recorded mismatches")
        return item

