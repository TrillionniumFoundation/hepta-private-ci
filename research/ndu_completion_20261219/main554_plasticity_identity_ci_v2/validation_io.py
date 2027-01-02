"""Verified control fragments; loaded from exact bytes by RUN_VALIDATION."""
class Evidence:
    def __init__(self, root, limits, report):
        root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.root, self.limits, self.report = root, limits, report
        self.used = 0
        self.stream_used = 0
        self.failed = False
        report["file_prefixes"] = []

    def open(self, name, stream=False):
        require("/" not in name and name not in ("", ".", ".."), "evidence name")
        item = {"name": name, "stream": stream, "bytes": 0,
                "sha256": hashlib.sha256(b"").hexdigest(), "closed": False, "errors": []}
        self.report["file_prefixes"].append(item)
        try:
            fd = os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except BaseException as error:
            self.failed = True
            item["errors"].append(describe(error))
            raise
        return {"fd": fd, "hash": hashlib.sha256(), "record": item}

    def write(self, sink, raw, final=False):
        require(not self.failed or final, "evidence failure latch")
        reserve = 0 if final else self.limits["final_reserve_bytes"]
        room = self.limits["evidence_bytes_total"] - reserve - self.used
        if sink["record"]["stream"]:
            room = min(room, self.limits["stream_bytes_total"] - self.stream_used)
        require(room >= 0, "negative evidence room")
        permitted = memoryview(raw)[:room]
        try:
            while permitted:
                n = os.write(sink["fd"], permitted)
                require(n > 0, "zero evidence write")
                block = permitted[:n]
                sink["hash"].update(block)
                sink["record"]["bytes"] += n
                sink["record"]["sha256"] = sink["hash"].hexdigest()
                self.used += n
                if sink["record"]["stream"]:
                    self.stream_used += n
                permitted = permitted[n:]
            require(len(raw) <= room, "evidence/stream byte limit: allowed prefix retained")
        except BaseException as error:
            self.failed = True
            sink["record"]["errors"].append(describe(error))
            raise

    def close(self, sink):
        first = None
        try:
            os.fsync(sink["fd"])
            sink["record"]["fsync_complete"] = True
        except BaseException as error:
            first = error
            self.failed = True
            sink["record"]["errors"].append(describe(error))
        try:
            os.close(sink["fd"])
            sink["record"]["closed"] = True
        except BaseException as error:
            self.failed = True
            sink["record"]["errors"].append(describe(error))
            if first is None:
                first = error
        if first is not None:
            raise first

    def put(self, name, raw, final=False):
        sink = self.open(name)
        first = None
        try:
            self.write(sink, raw, final=final)
        except BaseException as error:
            first = error
        try:
            self.close(sink)
        except BaseException as error:
            if first is None:
                first = error
            else:
                self.report["secondary"].append(describe(error))
        if first is not None:
            raise first
        return sink["record"]

def group_present(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False

def child_setup(seconds, memory, owner):
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 5))
    os.nice(15)
    require(os.getppid() == owner, "parent changed before resource setup")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
    if os.getppid() != owner:
        raise Refusal("parent changed before exec")

def replace_exact(path, raw, receipt):
    require(identity(path.lstat()) == receipt["identity"], "base target changed before copy")
    temp = path.with_name(path.name + ".main554-private-new")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    first = None
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            require(n > 0, "zero patch write")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error:
        first = error
    try:
        os.close(fd)
    except BaseException as error:
        if first is None:
            first = error
        else:
            first.add_note("patch close secondary: " + json.dumps(describe(error)))
    if first is not None:
        raise first
    require(identity(path.lstat()) == receipt["identity"], "base target changed before replace")
    os.replace(temp, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    first = None
    try:
        os.fsync(directory)
    except BaseException as error:
        first = error
    try:
        os.close(directory)
    except BaseException as error:
        if first is None:
            first = error
        else:
            first.add_note("directory close secondary: " + json.dumps(describe(error)))
    if first is not None:
        raise first

