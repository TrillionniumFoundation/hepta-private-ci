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

KEY = "wsp-bd719729-schur-two-field-original-consumer-once-v1"
MIB = 1024**2
RESOURCE = {'worker_work_seconds': 240, 'worker_total_seconds': 250, 'worker_cpu_soft_seconds': 120, 'worker_cpu_hard_seconds': 122, 'worker_address_space_bytes': 536870912, 'owner_success_seconds': 290, 'owner_hard_seconds': 295, 'owner_cpu_soft_seconds': 20, 'owner_cpu_hard_seconds': 22, 'owner_address_space_bytes': 268435456, 'provider_seconds': 300, 'evidence_bytes': 16777216, 'file_bytes': 4194304, 'row_bytes': 65536, 'log_bytes': 1048576, 'evidence_file_count': 256}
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
        "hepta.schur-two-field-consumer.execution-config.v1")
    need(cfg.get("execution_id") == KEY and cfg.get("science_key") == KEY
         and cfg.get("automatic_retry") is False and cfg.get("resources") == RESOURCE,
         "unique execution and immutable resources")
    root = Path(cfg["package_root"]).resolve(strict=True)
    need(Path(path).resolve().parent == root, "config is inside its bound package")
    sf, sd = bind_document(root/"SOURCE_FREEZE.json", cfg["source_freeze_sha256"],
        "hepta.schur-two-field-consumer.source-freeze.v1")
    inf, ind = bind_document(root/"INPUT_FREEZE.json", cfg["input_freeze_sha256"],
        "hepta.schur-two-field-consumer.input-freeze.v1")
    env, ed = bind_document(root/"RUNTIME_ADMISSION.json", cfg["runtime_admission_sha256"],
        "hepta.schur-two-field-consumer.runtime-admission.v1")
    rev, rd = bind_document(root/"FINAL_SOURCE_REVIEW.json", cfg["review_sha256"],
        "hepta.schur-two-field-consumer.final-source-review.v1")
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
    need(set(roles)=={"stage_a","exposed64","direct","bp","baseline_cache"}
         and len(by_path)==5 and set(roles.values())==set(by_path),"five fixed saved input roles")
    prior,vd=read_json(root/"reference/SCHUR_FIELDS_PROVENANCE.json")
    expected_fields={
        "direct":{"bytes":384,"sha256":"94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf"},
        "bp":{"bytes":384,"sha256":"45f7fc9d9c900193e0d15f38dfe9d84dba60e2c7e555ef10a804ffb55292fea6"}}
    need(prior["schema"]=="hepta.schur-two-field.prior-completion-projection.v1"
         and prior["projection_not_original_result"] is True
         and prior["original_result"]=={"bytes":18804,"sha256":"08bad8248f0629a42c337bfc9ee329464e7c06a427ae4ebb9f13e094bb722d74"}
         and prior["both_optimizer_paths_completed"] is True
         and prior["primary_method_comparison_status"]=="COMPLETED_COMPARABLE"
         and prior["original_C_score_calls"]==0 and prior["exposed64_semantic_reads"]==0
         and set(prior["fields"])==set(expected_fields),
         "fixed completed same12 producer; no new proof or optimizer execution")
    for role,payload in expected_fields.items():
        f=prior["fields"][role]
        need(f["payload"]==payload and f["producer_status"]=="COMPLETED"
             and f["full379_physical_checks_recorded"]==379
             and f["old48_bit_equal_reported"] is True
             and f["same_original379_domain_reported"] is True
             and f["original_parent_budget_4"] is True,
             "both fixed producer fields retain original379/parent qualification")
    need(rev.get("fixed_fields_provenance_sha256")==vd["sha256"]
         and rev.get("fixed_fields_original_result_sha256")==prior["original_result"]["sha256"]
         and rev.get("fixed_fields_external_success_verified_by_root") is True
         and rev.get("original_baseline_external_success_verified_by_root") is True
         and rev.get("original_baseline_result_sha256")=="6afce08fa1c4c3f644559c1078a73d573e9798abd9a241f562d4b525a4f7ebc3",
         "Root binds both original executions; projections are not admission issuers")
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
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            need(n>0,"short output write")
            view=view[n:]
        os.fsync(fd)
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
    """Unbuffered complete rows; durable checkpoints every32 rows and on close.

    Written counters are not durable counters. A hard exit can retain a tail
    after the latest checkpoint; recovery must distinguish it. Checkpoint
    identity covers exactly the fsynced prefix, not a claimed full table.
    """
    def __init__(self,path,schema,rows,ledger):
        self.path=Path(path);self.schema=schema;self.expected_rows=rows
        need(type(rows) is int and 1<=rows<=384,"fixed row count")
        self.fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.count=self.bytes=self.reserved_bytes=0
        self.durable_rows=self.durable_bytes=self.checkpoint_count=0
        self.digest=hashlib.sha256();self.closed=False;self.poisoned=False
        self.ledger=ledger;self.write_wall=0.0;self.fsync_wall=0.0
        self.checkpoint_wall=0.0
        fsync_dir(self.path.parent)

    def append(self,value):
        need(not self.closed and not self.poisoned and self.count<self.expected_rows
             and value.get("schema")==self.schema and type(value.get("index")) is int
             and value["index"]==self.count,"ordered complete rows")
        raw=wire(value)
        need(len(raw)<=RESOURCE["row_bytes"] and self.reserved_bytes+len(raw)<=RESOURCE["file_bytes"],
             "row and reserved file cap")
        self.reserved_bytes+=len(raw)  # reserve before a possibly partial syscall
        began=time.monotonic()
        try:
            view=memoryview(raw)
            while view:
                n=os.write(self.fd,view);need(n>0,"complete row write")
                view=view[n:]
            self.digest.update(raw);self.bytes+=len(raw);self.count+=1
            self.write_wall+=time.monotonic()-began
            if self.count%32==0 or self.count==self.expected_rows:
                self.checkpoint()
        except BaseException:
            self.poisoned=True
            raise

    def checkpoint(self):
        need(not self.closed and not self.poisoned,"open unpoisoned checkpoint")
        if self.count==self.durable_rows:
            return
        began=time.monotonic();os.fsync(self.fd)
        self.fsync_wall+=time.monotonic()-began
        payload=dict(schema="hepta.schur-two-field-consumer.table-prefix.v1",
            table=self.path.name,rows_complete_written=self.count,
            prefix_bytes=self.bytes,prefix_sha256=self.digest.hexdigest(),
            original_C_score_entered=self.ledger.get("original_C_score_entered",0),
            original_C_score_returned=self.ledger.get("original_C_score_returned",0),
            original_C_score_raised=self.ledger.get("original_C_score_raised",0),
            complete_table=self.count==self.expected_rows,
            excludes_later_uncommitted_tail=True)
        began=time.monotonic()
        create(self.path.parent/"CHECKPOINTS"/(self.path.stem+".%04d.json"%self.count),wire(payload))
        self.checkpoint_wall+=time.monotonic()-began
        self.durable_rows=self.count;self.durable_bytes=self.bytes
        self.checkpoint_count+=1

    def close(self):
        if not self.closed:
            try:
                if not self.poisoned:self.checkpoint()
            finally:
                os.close(self.fd);self.closed=True
                fsync_dir(self.path.parent)

    def observation(self):
        return dict(path=self.path.name,rows_complete_written=self.count,
            reserved_bytes=self.reserved_bytes,complete_written_bytes=self.bytes,
            durable_checkpoint_rows=self.durable_rows,
            durable_checkpoint_bytes=self.durable_bytes,
            completed_checkpoints=self.checkpoint_count,poisoned=self.poisoned,
            write_wall_seconds=self.write_wall,table_fsync_wall_seconds=self.fsync_wall,
            checkpoint_publication_wall_seconds=self.checkpoint_wall,
            uncheckpointed_tail_may_exist=self.count!=self.durable_rows or self.poisoned)

    def complete(self):
        self.close()
        need(not self.poisoned and self.count==self.expected_rows==self.durable_rows,
             "complete durable table")
        d=describe(self.path)
        need(d==dict(bytes=self.bytes,sha256=self.digest.hexdigest()),"complete table readback")
        return dict(path=self.path.name,rows=self.count,**d)


def read_rows(path, expected):
    raw = read_bound(Path(path).parent,expected)
    lines = raw.splitlines(keepends=True)
    need(len(lines) == expected["rows"] and all(s.endswith(b"\n") for s in lines), "all complete published records")
    return tuple(loads(s) for s in lines)
