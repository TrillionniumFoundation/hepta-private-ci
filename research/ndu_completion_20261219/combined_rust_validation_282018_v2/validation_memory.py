"""Read-only checks of the task-owned cgroup v2 memory boundary."""
class MemoryBoundary:
    FILES = ("memory.max", "memory.swap.max", "memory.oom.group",
             "memory.current", "memory.peak", "memory.events",
             "memory.events.local", "cgroup.events", "cgroup.type")

    def __init__(self, cfg, report):
        self.cfg, self.rows = cfg, []
        report["physical_memory_boundary"] = {
            "mechanism": "cgroup_v2_memory_max", "observations": self.rows,
            "scope": "Owner and inherited descendants share one task scope; privileged escape is outside this trusted CI contract."}
        run = os.environ["GITHUB_RUN_ID"]
        require(run.isdecimal() and os.environ["GITHUB_RUN_ATTEMPT"] == "1",
                "memory scope run identity")
        self.relative = "/system.slice/" + cfg["memory_boundary"]["unit_prefix"] + run + "-1.scope"
        self.root = Path("/sys/fs/cgroup") / self.relative[1:]
        self.uid = int(os.environ["NDU_MEMORY_ORIGINAL_UID"])
        self.gid = int(os.environ["NDU_MEMORY_ORIGINAL_GID"])
        self.groups = sorted(int(x) for x in
            os.environ["NDU_MEMORY_ORIGINAL_GROUPS"].split(",") if x)
        require(self.uid > 0, "CI original user is non-root")
        self.env_keys = json.loads(os.environ["NDU_MEMORY_ENV_KEYS"])
        require(type(self.env_keys) is list and len(self.env_keys) <= 512
                and all(type(x) is str and 0 < len(x) <= 256 for x in self.env_keys)
                and self.env_keys == sorted(set(self.env_keys)), "environment key contract")
        self.env_sha256 = os.environ["NDU_MEMORY_ENV_SHA256"]

    def read(self, path, row, label):
        item = {"label": label, "path": str(path), "raw": None,
                "complete": False, "close_error": None}
        row["reads"].append(item)
        fd, first, chunks, size = None, None, [], 0
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            while True:
                chunk = os.read(fd, min(4096, 65537 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                item["prefix_pin"] = pin(b"".join(chunks))
                require(size <= 65536, "bounded cgroup observation")
            raw = b"".join(chunks)
            item["raw"] = raw.decode("ascii", errors="strict")
            item["pin"], item["complete"] = pin(raw), True
        except BaseException as error:
            first, item["error"] = error, describe(error)
            item["retained_prefix_hex"] = b"".join(chunks).hex()
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    item["close_error"] = describe(error)
                    if first is None:
                        first = error
                    else:
                        first.add_note("cgroup read close: " + json.dumps(describe(error), sort_keys=True))
        if first is not None:
            raise first
        return item["raw"]

    def observe(self, stage):
        row = {"stage": stage, "monotonic_ns": time.monotonic_ns(),
               "pid": os.getpid(), "parent_pid": os.getppid(),
               "reads": [], "verified": False}
        self.rows.append(row)
        row["uid"], row["gid"] = list(os.getresuid()), list(os.getresgid())
        row["groups"] = sorted(os.getgroups())
        require(row["uid"] == [self.uid] * 3 and row["gid"] == [self.gid] * 3
                and row["groups"] == self.groups, "original CI user and groups")
        env_raw = json.dumps([(key, os.environ.get(key)) for key in self.env_keys],
                             ensure_ascii=True, separators=(",", ":")).encode()
        row["environment_sha256"] = pin(env_raw)["sha256"]
        require(row["environment_sha256"] == self.env_sha256,
                "original CI exported environment, excluding only shell underscore")
        membership = self.read(Path("/proc/self/cgroup"), row, "membership")
        require(membership.splitlines() == ["0::" + self.relative],
                "exact unified cgroup membership")
        current = Path("/sys/fs/cgroup")
        for part in self.relative[1:].split("/"):
            current = current / part
            st = current.lstat()
            require(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode),
                    "ordinary cgroup directory ancestry")
        values = {}
        for name in self.FILES:
            values[name] = self.read(self.root / name, row, name).strip()
        row["limits"] = {name: values[name] for name in
                         ("memory.max", "memory.swap.max", "memory.oom.group")}
        require(values["memory.max"] == str(self.cfg["limits"]["physical_memory_bytes"]),
                "actual physical memory limit")
        require(values["memory.swap.max"] == "0", "actual swap limit")
        require(values["memory.oom.group"] == "0", "individual OOM reporting")
        require(values["cgroup.type"] == "domain", "ordinary domain cgroup")
        require(values["memory.current"].isdecimal() and values["memory.peak"].isdecimal(),
                "actual cgroup memory counters")
        row["verified"] = True
        return row
