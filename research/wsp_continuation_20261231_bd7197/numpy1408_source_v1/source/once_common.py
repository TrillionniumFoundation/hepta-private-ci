"""Bounded utilities for one representation48 diagnostic, not an admission issuer."""
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time

KEY = "wsp-bd719729-hcsn-kkt-fixed-consumer-once-v1"
MIB = 1024**2
RESOURCE = dict(worker_work_seconds=28, worker_total_seconds=30,
                worker_cpu_soft_seconds=20, worker_cpu_hard_seconds=22,
                worker_address_space_bytes=512*MIB,
                owner_success_seconds=44, owner_hard_seconds=48,
                owner_cpu_soft_seconds=10, owner_cpu_hard_seconds=12,
                owner_address_space_bytes=256*MIB, provider_seconds=50,
                evidence_bytes=8*MIB, file_bytes=4*MIB, row_bytes=65536,
                log_bytes=MIB, evidence_file_count=256)
FORBIDDEN_TOP = {"torch","jax","tensorflow","cupy","hepta","heptaruntime"}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def loads(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def relative(value):
    need(type(value) is str and 0 < len(value) <= 512, "bounded relative path")
    p = Path(value)
    need(not p.is_absolute() and p.as_posix() == value
         and all(x not in (".","..","") for x in p.parts), "canonical relative path")
    return p


def read_json(path, cap=4*MIB):
    d = describe(path, cap)
    raw = Path(path).read_bytes()
    need(dict(bytes=len(raw), sha256=sha(raw)) == d, "JSON consumed-byte identity")
    return loads(raw), d


def bind_document(path, digest, schema):
    value, d = read_json(path)
    need(type(digest) is str and len(digest) == 64 and d["sha256"] == digest,
         "root-bound document identity")
    need(value.get("schema") == schema, "typed document schema")
    return value, d


def read_config(path, expected_sha):
    cfg, identity = bind_document(path, expected_sha,
        "hepta.hcsn-kkt-consumer.execution-config.v1")
    need(cfg.get("execution_id") == KEY and cfg.get("science_key") == KEY
         and cfg.get("automatic_retry") is False and cfg.get("resources") == RESOURCE,
         "unique execution and immutable resources")
    root = Path(cfg["package_root"]).resolve(strict=True)
    need(Path(path).resolve().parent == root, "config is inside its bound package")
    sf, sd = bind_document(root/"SOURCE_FREEZE.json", cfg["source_freeze_sha256"],
        "hepta.hcsn-kkt-consumer.source-freeze.v1")
    inf, ind = bind_document(root/"INPUT_FREEZE.json", cfg["input_freeze_sha256"],
        "hepta.hcsn-kkt-consumer.input-freeze.v1")
    env, ed = bind_document(root/"RUNTIME_ADMISSION.json", cfg["runtime_admission_sha256"],
        "hepta.hcsn-kkt-consumer.runtime-admission.v1")
    rev, rd = bind_document(root/"FINAL_SOURCE_REVIEW.json", cfg["review_sha256"],
        "hepta.hcsn-kkt-consumer.final-source-review.v1")
    need(rev.get("source_review_pass") is True and rev.get("scientific_execution_admitted") is True
         and rev.get("execution_id") == KEY
         and rev.get("source_freeze_sha256") == sd["sha256"]
         and rev.get("input_freeze_sha256") == ind["sha256"]
         and rev.get("runtime_admission_sha256") == ed["sha256"], "root final review binding")
    need(env.get("qualified") is True and env.get("runtime",{}).get("distribution_versions",{}).get("numpy") == "2.3.5"
         and env.get("task_model_calls") == 0, "independent runtime qualification")
    need(sf.get("execution_id") == inf.get("execution_id") == KEY, "fixed source/input roles")
    source_paths = {d["path"] for d in sf["files"]}
    input_paths = {d["path"] for d in inf["files"]}
    need(not source_paths & input_paths, "separate source and selected-data inventories")
    need(all(p.startswith("inputs/") for p in input_paths), "fixed saved-input domain")
    check_inventory(root,sf)
    check_inventory(root,inf)
    need(sum(d["bytes"] for d in sf["files"]+inf["files"]) <= 8*MIB,
         "combined frozen scientific package cap")
    roles=inf["roles"];by_path={d["path"]:d for d in inf["files"]}
    need(set(roles)=={"stage_a","exposed64","l1","l2","baseline_cache"}
         and len(by_path)==5 and set(roles.values())==set(by_path),"five fixed saved input roles")
    verifier,vd=read_json(root/"reference/VERIFIER_ACTUAL_PUBLIC.json")
    need(verifier["schema"]=="hepta.saved-fields.actual-public-projection.v1"
         and verifier["status"]=="COMPLETED_INDEPENDENT_SAVED_FIELD_VERIFICATION"
         and verifier["projection_not_original_result"] is True
         and verifier["original_result"]=={"bytes":10011,"sha256":"5e112b28a9deac6d7606d5543bcd4f356a1015281bfe1bd15c2f7579373e0cb0"},
         "saved verifier public projection scope")
    want={"HCSN_L1":"f49753b6379fe87a5ae2655ca6ca5fd80a63131e0cf3e16b6191b5ea8de0f65f",
          "HCSN_L2":"f441055f3a1f3bf830a7a154866ee25f9018bf8cb4a76780c4625040f5fd4571"}
    need(len(verifier["fields"])==2 and {x["label"] for x in verifier["fields"]}==set(want),"two verified fields")
    for f in verifier["fields"]:
        need(f["payload"]=={"bytes":384,"sha256":want[f["label"]]}
             and f["all379_pass"] is True and f["old48_words_bit_equal"] is True,
             "original field-verifier observed facts")
    need(rev.get("fixed_verifier_public_projection_sha256")==vd["sha256"]
         and rev.get("fixed_verifier_original_result_sha256")==verifier["original_result"]["sha256"]
         and rev.get("fixed_verifier_external_success_verified_by_root") is True
         and rev.get("original_baseline_external_success_verified_by_root") is True
         and rev.get("original_baseline_result_sha256")=="6afce08fa1c4c3f644559c1078a73d573e9798abd9a241f562d4b525a4f7ebc3",
         "Root separately binds prior external success; public projection is not a new execution")
    return root,cfg,sf,inf,env,dict(config=identity,source_freeze=sd,
        input_freeze=ind,runtime_admission=ed,final_review=rd)


def describe(path, cap=4*MIB):
    p = Path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular file")
        h = hashlib.sha256()
        n = 0
        with os.fdopen(fd,"rb",closefd=False) as f:
            while True:
                b = f.read(MIB)
                if not b:
                    break
                n += len(b)
                need(n <= cap, "bounded stable file read")
                h.update(b)
        after = os.fstat(fd)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
             == (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
             and n == before.st_size, "file changed while hashing")
        return dict(bytes=n,sha256=h.hexdigest())
    finally:
        os.close(fd)


def read_bound(root, d, cap=4*MIB):
    need(type(d) is dict and type(d.get("bytes")) is int
         and 0 <= d["bytes"] <= cap, "typed bound descriptor")
    p = Path(root)/relative(d["path"])
    need(describe(p,cap) == dict(bytes=d["bytes"],sha256=d["sha256"]), "descriptor mismatch")
    raw = p.read_bytes()
    need(len(raw) == d["bytes"] and sha(raw) == d["sha256"], "consumed bytes mismatch")
    return raw


def fsync_dir(path):
    fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, raw, cap=4*MIB):
    p = Path(path)
    need(type(raw) is bytes and len(raw) <= cap, "bounded output")
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd = os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            need(f.write(raw) == len(raw), "short output write")
            f.flush()
            os.fsync(f.fileno())
    finally:
        os.close(fd)
    fsync_dir(p.parent)
    return dict(bytes=len(raw),sha256=sha(raw))


def check_inventory(root, document, *, maximum_files=256, maximum_total=8*MIB):
    files = document["files"]
    need(type(files) is list and 1 <= len(files) <= maximum_files, "bounded file inventory")
    paths = [d["path"] for d in files]
    need(len(set(paths)) == len(paths), "unique frozen input paths")
    need(sum(d["bytes"] for d in files) <= maximum_total, "frozen total extent")
    for d in files:
        read_bound(root,d)
    return len(files)


def tree_inventory(root):
    root = Path(root)
    rows = []
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "no evidence symlink")
        if p.is_file():
            rows.append(dict(path=p.relative_to(root).as_posix(),**describe(p)))
    need(len(rows) <= RESOURCE["evidence_file_count"]
         and sum(x["bytes"] for x in rows) <= RESOURCE["evidence_bytes"], "complete evidence count/byte cap")
    return rows


class SourceOnly(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Only the pinned task modules use this loader. No .pyc access or rewrite."""
    def __init__(self, root, descriptors):
        self.root = Path(root)
        self.modules = {}
        self.packages = set()
        for d in descriptors:
            p = d["path"]
            if p.startswith("upstream_original/tools/") and p.endswith(".py"):
                name = p.removeprefix("upstream_original/").removesuffix(".py").replace("/",".")
                package = name.endswith(".__init__")
                if package:
                    name = name.removesuffix(".__init__")
                self.modules[name] = (d,package)
            elif p.startswith("source/") and p.endswith(".py"):
                name = Path(p).stem
                if name not in ("once_common","run_owner","run_worker","prepare_saved_custody_once"):
                    self.modules[name] = (d,False)
            elif p == "upstream_gaussian/gaussian_node_filter.py":
                self.modules["_repr48_original_gaussian"] = (d,False)
        for name in self.modules:
            parts = name.split(".")
            self.packages.update(".".join(parts[:k]) for k in range(1,len(parts)))

    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in FORBIDDEN_TOP:
            raise ImportError("forbidden task runtime: "+fullname)
        if fullname in self.modules:
            return importlib.util.spec_from_loader(fullname,self,is_package=self.modules[fullname][1])
        if fullname in self.packages:
            return importlib.util.spec_from_loader(fullname,self,is_package=True)
        if fullname == "tools" or fullname.startswith("tools."):
            raise ImportError("task dependency absent from frozen source closure: "+fullname)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = module.__name__
        if name not in self.modules:
            module.__path__ = []
            return
        d, package = self.modules[name]
        raw = read_bound(self.root,d)
        module.__file__ = str(self.root/d["path"])
        if package:
            module.__path__ = [str((self.root/d["path"]).parent)]
        exec(compile(raw,module.__file__,"exec",dont_inherit=True,optimize=0),module.__dict__)


class RowWriter:
    def __init__(self, path, schema, rows):
        self.path = Path(path)
        self.schema = schema
        need(type(rows) is int and 1 <= rows <= 384, "fixed row count")
        self.expected_rows = rows
        self.stream = self.path.open("xb")
        os.fchmod(self.stream.fileno(),0o600)
        self.count = 0
        self.bytes = 0
        self.digest = hashlib.sha256()
        self.closed = False

    def append(self, value):
        need(not self.closed and self.count < self.expected_rows and value.get("schema") == self.schema
             and type(value.get("index")) is int and value["index"] == self.count, "ordered durable rows")
        raw = wire(value)
        need(len(raw) <= RESOURCE["row_bytes"] and self.bytes+len(raw) <= RESOURCE["file_bytes"], "row/file cap")
        need(self.stream.write(raw) == len(raw), "complete row write")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.digest.update(raw)
        self.bytes += len(raw)
        self.count += 1

    def close(self):
        if not self.closed:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
            fsync_dir(self.path.parent)
            self.closed = True

    def complete(self):
        self.close()
        need(self.count == self.expected_rows, "complete predeclared row publication")
        d = describe(self.path)
        need(d == dict(bytes=self.bytes,sha256=self.digest.hexdigest()), "durable row readback")
        return dict(path=self.path.name,rows=self.count,**d)


def read_rows(path, expected):
    raw = read_bound(Path(path).parent,expected)
    lines = raw.splitlines(keepends=True)
    need(len(lines) == expected["rows"] and all(s.endswith(b"\n") for s in lines), "all complete published records")
    return tuple(loads(s) for s in lines)
