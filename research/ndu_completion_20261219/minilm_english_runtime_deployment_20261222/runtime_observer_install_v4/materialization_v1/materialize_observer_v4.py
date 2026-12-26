"""Create only observer v4 sources/AUTH and the exact original install review sidecar."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4"
SOURCE_COMMIT = "5197d81f35d2e8c68a3683b350eac77702c4a541"
FREEZE_PIN = {"bytes": 2539, "sha256": "8eb6d07f1d1726bcfca75ceb92dd14295065ea1cdb68841baae6dca424fa80c0"}
TEMPLATE_PIN = {"bytes": 11758, "sha256": "822f476e26129d8dc305167be4c2c895a74103ad1bf8ca16448a5fce2e04f379"}
DEPLOYMENT = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2"
REVIEW_DIRECTORY = "transport_v4"
REVIEW_NAME = "ROOT_REVIEW.json"
REVIEW_PATH = DEPLOYMENT + "/" + REVIEW_DIRECTORY + "/" + REVIEW_NAME
REVIEW_PIN = {"bytes": 5373, "sha256": "32b8dde8ae54f69548a88b6847ba027642ea694d3ab671b28df733aecf65cf6f"}
REVIEW_PUBLICATION = "acba85e37d2cb8586640201db761d0da34d57a50"
PRODUCER_AUTH_PIN = {"bytes": 14490, "sha256": "aa66f5613daf946ee175302ce340dd35cb08dff8e2cca41350e965431b3af195"}
PYTHON_NAMES = {"observe_start.py", "run_observe.py", "observe_numeric.py",
    "observe_runtime.py", "byte_inputs.py", "owned_command.py", "recovered_runtime.py",
    "rescore_runtime.py", "bootstrap.py", "qualification/memory-cell-v6/v6/__init__.py",
    "qualification/memory-cell-v6/v6/encoder.py",
    "qualification/memory-cell-v6/v6/minilm_text_frontend.py",
    "qualification/memory-cell-v6/v6/minilm_text_real_checks.py"}
DIRECTORIES = ("source_v1", "transport_v1", "source_v1/qualification",
               "source_v1/qualification/memory-cell-v6",
               "source_v1/qualification/memory-cell-v6/v6",
               "source_v1/qualification/memory-cell-v2")
RECEIPT = "MATERIALIZATION_OBSERVER_SOURCE_v4.json"
OUTPUTS = {"run_v1"}
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
INITIAL, AFTER, CFG, CONFIG_PIN, ROOT_CREATED = {}, {}, {}, None, False
NEW_DIR_IDENTITIES, DIRECTORY_PREFIX, DIRECTORY_MEMBERS = {}, [], {}
TREE_BEFORE, TREE_AFTER = {}, {}
PRODUCER_BEFORE, PRODUCER_AFTER, REVIEW_BEFORE, REVIEW_AFTER = {}, {}, {}, {}
PRODUCER_METADATA, REVIEW_METADATA_BEFORE, REVIEW_METADATA_AFTER = None, None, None
PRODUCER_AUTH_BEFORE, PRODUCER_AUTH_AFTER = None, None
COMPILES = []
IO = {"read_requested": 0, "read_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0,
      "metadata_calls": 0, "directory_entries": 0, "fsync_calls": 0, "mkdir_calls": 0}
FIRST = None

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def tick():
    need(time.monotonic() <= DEADLINE, "materialization_deadline")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def hexword(value, length):
    return type(value) is str and len(value) == length and set(value) <= set("0123456789abcdef") and value != "0" * length

def stamp(s):
    return [str(v) for v in (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
                            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)]

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def remember(error):
    global FIRST
    if FIRST is None:
        FIRST = {"type": type(error).__name__, "message": str(error)}

def open_fd(key, path, flags, mode=0o600, directory=None):
    tick()
    need(key not in FD and IO["opens"] < 128, "descriptor_budget")
    IO["opens"] += 1
    fd = os.open(path, flags | os.O_NOFOLLOW, mode, dir_fd=directory)
    FD[key] = fd
    return fd

def close(key):
    fd = FD.pop(key, None)
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            CLEANUP.append({"key": key, "type": type(error).__name__, "message": str(error)})

def metadata(fd=None, directory=None, name=None):
    tick()
    need(IO["metadata_calls"] < 1024, "metadata_budget")
    IO["metadata_calls"] += 1
    return os.fstat(fd) if fd is not None else os.stat(name, dir_fd=directory, follow_symlinks=False)

def sync(fd):
    tick()
    need(IO["fsync_calls"] < 128, "fsync_budget")
    IO["fsync_calls"] += 1
    os.fsync(fd)

def names(fd):
    tick()
    result = set()
    with os.scandir(fd) as entries:
        for entry in entries:
            tick()
            IO["directory_entries"] += 1
            need(len(result) < 64 and IO["directory_entries"] <= 512, "directory_entry_budget")
            result.add(entry.name)
    return result

def top_inventory(fd):
    result = {}
    for name in sorted(names(fd)):
        s = metadata(directory=fd, name=name)
        need(stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode), "ordinary_old_root_member")
        result[name] = stamp(s)
    return result

def request_read(count):
    tick()
    need(0 <= count and IO["read_requested"] + count <= 1048576
         and IO["read_calls"] < 4096, "materialization_read_budget")
    IO["read_requested"] += count
    IO["read_calls"] += 1

def read_file(directory, name, wanted, expected_meta=None):
    before_cleanup = len(CLEANUP)
    fd = open_fd("member", name, os.O_RDONLY, directory=directory)
    try:
        s = metadata(fd=fd)
        meta = stamp(s)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.geteuid()
             and stat.S_IMODE(s.st_mode) == 0o600 and s.st_size == wanted["bytes"],
             "ordinary_owned_0600_member:" + name)
        need(expected_meta is None or meta == expected_meta, "previous_metadata:" + name)
        need(stamp(metadata(directory=directory, name=name)) == meta, "initial_path_identity:" + name)
        chunks, count = [], 0
        while count < wanted["bytes"]:
            size = min(65536, wanted["bytes"] - count)
            request_read(size)
            raw = os.read(fd, size)
            IO["read_bytes"] += len(raw)
            need(bool(raw), "short_member:" + name)
            chunks.append(raw)
            count += len(raw)
        request_read(1)
        extra = os.read(fd, 1)
        IO["read_bytes"] += len(extra)
        need(not extra, "extra_member:" + name)
        raw = b"".join(chunks)
        need(pin(raw) == wanted, "full_member_pin:" + name)
        need(stamp(metadata(fd=fd)) == meta == stamp(metadata(directory=directory, name=name)),
             "stable_member:" + name)
    finally:
        close("member")
    need(len(CLEANUP) == before_cleanup, "read_close_error:" + name)
    return raw, meta

def write_new(directory, name, raw, key):
    tick()
    need(IO["write_bytes"] + len(raw) <= 524288, "materialization_write_budget")
    row = {"path": key, "expected": pin(raw), "opened": False,
           "written_bytes": 0, "synced": False, "complete": False}
    WRITE_PREFIX.append(row)
    before_cleanup = len(CLEANUP)
    fd = open_fd("new_member", name, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                 directory=directory)
    row["opened"] = True
    try:
        at = 0
        view = memoryview(raw)
        while at < len(view):
            tick()
            need(IO["write_calls"] < 4096, "write_call_budget")
            IO["write_calls"] += 1
            count = os.write(fd, view[at:])
            need(count > 0, "zero_length_write")
            IO["write_bytes"] += count
            row["written_bytes"] += count
            at += count
        sync(fd)
        row["synced"] = True
    finally:
        close("new_member")
    need(len(CLEANUP) == before_cleanup, "write_close_error:" + name)
    row["complete"] = True

def split_directory(path):
    if "/" not in path:
        return "root", path
    return path.rsplit("/", 1)

def create_directory(path):
    tick()
    need(path in DIRECTORIES and IO["mkdir_calls"] < 7, "fixed_directory_creation")
    parent, name = split_directory(path)
    row = {"path": path, "created": False, "opened": False, "complete": False}
    DIRECTORY_PREFIX.append(row)
    IO["mkdir_calls"] += 1
    os.mkdir(name, 0o700, dir_fd=FD[parent])
    row["created"] = True
    fd = open_fd(path, name, os.O_RDONLY | os.O_DIRECTORY, directory=FD[parent])
    row["opened"] = True
    s = metadata(fd=fd)
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid()
         and stat.S_IMODE(s.st_mode) == 0o700
         and stamp(metadata(directory=FD[parent], name=name)) == stamp(s),
         "owned_new_directory:" + path)
    NEW_DIR_IDENTITIES[path] = stamp(s)[:5]
    row["complete"] = True

def verify_new_tree():
    result = {}
    for path in DIRECTORIES:
        parent, name = split_directory(path)
        current = stamp(metadata(fd=FD[path]))
        need(current == stamp(metadata(directory=FD[parent], name=name))
             and current[:5] == NEW_DIR_IDENTITIES[path],
             "fixed_new_directory_identity:" + path)
        members = names(FD[path])
        need(members == DIRECTORY_MEMBERS[path], "exact_new_directory_inventory:" + path)
        result[path] = {"metadata": current, "members": sorted(members)}
    return result

def verify_old_root(include_receipt=False):
    global AFTER
    additions = {"source_v1", "transport_v1"} | ({RECEIPT} if include_receipt else set())
    need(names(FD["root"]) == set(INITIAL) | additions, "only_fixed_root_additions")
    for name in ("source_v1", "transport_v1"):
        need(stamp(metadata(directory=FD["root"], name=name))[:5] == NEW_DIR_IDENTITIES[name],
             "new_directory_path_identity:" + name)
    AFTER = {name: stamp(metadata(directory=FD["root"], name=name)) for name in sorted(INITIAL)}
    need(AFTER == INITIAL, "old_top_level_metadata_unchanged")
    need(stamp(metadata(fd=FD["root"])) ==
         stamp(metadata(directory=FD["parent"], name=os.path.basename(ROOT))), "root_path_binding")

def prepare_review_parent(parent):
    global PRODUCER_BEFORE, REVIEW_BEFORE, PRODUCER_METADATA
    global REVIEW_METADATA_BEFORE, PRODUCER_AUTH_BEFORE
    need(os.path.dirname(DEPLOYMENT) == os.path.dirname(ROOT), "fixed_shared_cache_parent")
    deployment = open_fd("deployment", os.path.basename(DEPLOYMENT),
                         os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    s = metadata(fd=deployment)
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid()
         and stamp(s) == stamp(metadata(directory=parent, name=os.path.basename(DEPLOYMENT))),
         "existing_owned_deployment_directory")
    PRODUCER_METADATA = stamp(s)
    PRODUCER_BEFORE = top_inventory(deployment)
    need(REVIEW_DIRECTORY in PRODUCER_BEFORE, "original_transport_v4_must_exist")
    review = open_fd("review_parent", REVIEW_DIRECTORY, os.O_RDONLY | os.O_DIRECTORY,
                     directory=deployment)
    s = metadata(fd=review)
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid()
         and stamp(s) == stamp(metadata(directory=deployment, name=REVIEW_DIRECTORY)),
         "existing_owned_review_parent")
    REVIEW_METADATA_BEFORE = stamp(s)
    REVIEW_BEFORE = top_inventory(review)
    need(len(REVIEW_BEFORE) <= 63 and REVIEW_NAME not in REVIEW_BEFORE
         and "AUTH.install.json" in REVIEW_BEFORE, "new_sidecar_only_original_authority_present")
    _, meta = read_file(review, "AUTH.install.json", PRODUCER_AUTH_PIN)
    PRODUCER_AUTH_BEFORE = {"pin": PRODUCER_AUTH_PIN, "metadata": meta, "complete": True}


def verify_review_parent(full=False):
    global PRODUCER_AFTER, REVIEW_AFTER, REVIEW_METADATA_AFTER, PRODUCER_AUTH_AFTER
    need(stamp(metadata(fd=FD["deployment"])) == PRODUCER_METADATA ==
         stamp(metadata(directory=FD["parent"], name=os.path.basename(DEPLOYMENT))),
         "unchanged_deployment_root_identity")
    current = stamp(metadata(fd=FD["review_parent"]))
    need(current == stamp(metadata(directory=FD["deployment"], name=REVIEW_DIRECTORY))
         and current[:6] == REVIEW_METADATA_BEFORE[:6], "only_review_directory_content_change")
    if full:
        producer = top_inventory(FD["deployment"])
        need(set(producer) == set(PRODUCER_BEFORE), "no_deployment_top_level_addition")
        for name, before in PRODUCER_BEFORE.items():
            need(producer[name][:6] == before[:6] if name == REVIEW_DIRECTORY
                 else producer[name] == before, "original_deployment_top_level:" + name)
        need(names(FD["review_parent"]) == set(REVIEW_BEFORE) | {REVIEW_NAME},
             "only_one_review_sidecar_added")
        original = {name: stamp(metadata(directory=FD["review_parent"], name=name))
                    for name in sorted(REVIEW_BEFORE)}
        need(original == REVIEW_BEFORE, "original_transport_members_unchanged")
        _, meta = read_file(FD["review_parent"], "AUTH.install.json",
                            PRODUCER_AUTH_PIN, PRODUCER_AUTH_BEFORE["metadata"])
        PRODUCER_AUTH_AFTER = {"pin": PRODUCER_AUTH_PIN, "metadata": meta, "complete": True}
        need(PRODUCER_AUTH_AFTER == PRODUCER_AUTH_BEFORE, "original_authority_full_first_last")
        PRODUCER_AFTER, REVIEW_AFTER = producer, original
        REVIEW_METADATA_AFTER = current
    else:
        need(REVIEW_METADATA_AFTER is not None and current == REVIEW_METADATA_AFTER,
             "review_directory_unchanged_after_full_inventory")
        for name, before in PRODUCER_AFTER.items():
            need(stamp(metadata(directory=FD["deployment"], name=name)) == before,
                 "late_deployment_metadata:" + name)
        for name, before in REVIEW_AFTER.items():
            need(stamp(metadata(directory=FD["review_parent"], name=name)) == before,
                 "late_transport_metadata:" + name)
    need(REVIEW_PATH in FINAL and stamp(metadata(directory=FD["review_parent"],
         name=REVIEW_NAME)) == FINAL[REVIEW_PATH]["metadata"], "final_new_review_identity")


def approved_authority(auth, template, review):
    need(type(auth) is dict and type(template) is dict
         and template["schema"] == "hepta.minilm.runtime-observation-authority.v4"
         and template["approved"] is False
         and template["deployment"]["accepted_by_Root"] is False
         and review["schema"] == "hepta.root.actual-minilm-offline-install.v4"
         and review["accepted"] is True, "original_template_and_actual_Root_review")
    expected = parse(json.dumps(template, allow_nan=False).encode("utf-8"))
    expected["approved"] = True
    deployment = expected["deployment"]
    deployment["accepted_by_Root"] = True
    need(all(value is None for value in deployment["H"].values()),
         "original_future_H_slots_only")
    deployment["H"] = {key: review["H"][key] for key in deployment["H"]}
    need(deployment["H"]["exit_code"] == 0 and all(deployment["H"][key] is True
         for key in ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")),
         "actual_accepted_v4_install_H0")
    for role, field in (("result", "result_pin"), ("manifest", "manifest_pin"),
                        ("installed_tree", "installed_tree_pin"),
                        ("resolved_inputs", "resolved_inputs_pin")):
        need(deployment["inputs"][role]["pin"] is None, "original_actual_pin_slot:" + role)
        deployment["inputs"][role]["pin"] = review[field]
    need(deployment["inputs"]["root_review"] == {"path": None, "pin": None},
         "original_review_slot")
    deployment["inputs"]["root_review"] = {"path": REVIEW_PATH, "pin": REVIEW_PIN}
    need(auth == expected, "only_declared_Root_slots_match_exact_accepted_install")
    need(auth["source"] == ROOT + "/source_v1" and auth["output"] == ROOT + "/run_v1"
         and auth["source_freeze"] == FREEZE_PIN
         and auth["numeric_epoch_admitted"] is False, "observer_only_authority")


def preflight():
    global CFG, CONFIG_PIN
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1, "isolated_materializer")
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and hexword(sys.argv[2], 64),
         "exact_configuration_arguments")
    size = int(sys.argv[1])
    need(1 <= size <= 393216, "bounded_configuration")
    request_read(size + 1)
    raw_cfg = sys.stdin.buffer.read(size + 1)
    IO["read_bytes"] += len(raw_cfg)
    CONFIG_PIN = pin(raw_cfg)
    need(len(raw_cfg) == size and sha(raw_cfg) == sys.argv[2], "full_configuration_identity")
    parsed = parse(raw_cfg)
    need(type(parsed) is dict and set(parsed) == {"schema", "materialization_approved",
         "root", "source_publication", "approval_publication", "rows", "authority_template",
         "authority", "root_review"}, "exact_configuration_object")
    CFG = parsed
    need(CFG["schema"] == "hepta.minilm.observer-materialization-config.v4"
         and CFG["materialization_approved"] is True and CFG["root"] == ROOT
         and hexword(SOURCE_COMMIT, 40) and CFG["source_publication"] == SOURCE_COMMIT
         and hexword(CFG["approval_publication"], 40), "exact_Root_configuration")
    rows = CFG["rows"]
    need(type(rows) is list and len(rows) == 17, "fixed_seventeen_sources")
    values, expected = {}, set()
    for row in rows:
        need(type(row) is dict and set(row) == {"name", "directory", "content", "pin"}
             and type(row["content"]) is str, "exact_source_row")
        directory, name = row["directory"], row["name"]
        need(type(name) is str and name not in ("", ".", "..")
             and "/" not in name and "\\" not in name
             and directory in DIRECTORIES and directory != "transport_v1",
             "fixed_source_parent_and_basename")
        key = directory + "/" + name
        relative = key[len("source_v1/"):]
        need(key not in values and key.startswith("source_v1/"), "unique_source_member")
        raw = row["content"].encode("utf-8", errors="strict")
        need(pin(raw) == row["pin"], "embedded_source_bytes:" + relative)
        values[key] = raw
        expected.add(relative)
    need(sum(len(raw) for raw in values.values()) == 167729, "fixed_source_bytes")
    need(pin(values["source_v1/SOURCE_FREEZE.json"]) == FREEZE_PIN, "exact_frozen_manifest")
    freeze = parse(values["source_v1/SOURCE_FREEZE.json"])
    need(type(freeze) is dict and set(freeze) == {"schema", "source_root", "files"}
         and freeze["schema"] == "hepta.minilm.runtime-observer-freeze.v1"
         and freeze["source_root"] == ROOT + "/source_v1"
         and set(freeze["files"]) == expected - {"SOURCE_FREEZE.json"}, "exact_freeze_inventory")
    for name, expected_pin in freeze["files"].items():
        need(pin(values["source_v1/" + name]) == expected_pin, "source_freeze_join:" + name)
    need(type(CFG["authority_template"]) is str, "authority_template_text")
    template_raw = CFG["authority_template"].encode("utf-8", errors="strict")
    need(pin(template_raw) == TEMPLATE_PIN, "original_authority_template")
    template = parse(template_raw)
    item = CFG["root_review"]
    need(type(item) is dict and set(item) == {"publication", "content", "pin"}
         and item["publication"] == REVIEW_PUBLICATION and item["pin"] == REVIEW_PIN
         and type(item["content"]) is str, "exact_original_review_row")
    review_raw = item["content"].encode("utf-8", errors="strict")
    need(pin(review_raw) == REVIEW_PIN, "complete_original_review_bytes")
    review = parse(review_raw)
    authority = CFG["authority"]
    need(type(authority) is dict and set(authority) == {"directory", "name", "content", "pin"},
         "exact_authority_row")
    need(authority["directory"] == "transport_v1" and authority["name"] == "AUTH.observe.json"
         and type(authority["content"]) is str, "exact_authority_target")
    auth_raw = authority["content"].encode("utf-8", errors="strict")
    need(1 <= len(auth_raw) <= 65536 and pin(auth_raw) == authority["pin"], "approved_authority_bytes")
    auth = parse(auth_raw)
    approved_authority(auth, template, review)
    values["transport_v1/AUTH.observe.json"] = auth_raw
    values[REVIEW_PATH] = review_raw
    for directory in DIRECTORIES:
        DIRECTORY_MEMBERS[directory] = set()
    for directory in DIRECTORIES:
        parent, name = split_directory(directory)
        if parent != "root":
            DIRECTORY_MEMBERS[parent].add(name)
    for row in rows + [authority]:
        DIRECTORY_MEMBERS[row["directory"]].add(row["name"])
    need({name for name in expected if name.endswith(".py")} == PYTHON_NAMES,
         "exact_thirteen_Python_sources")
    for name in sorted(PYTHON_NAMES):
        tick()
        key = "source_v1/" + name
        row = {"path": key, "pin": pin(values[key]), "attempted": True, "complete": False}
        COMPILES.append(row)
        code = compile(values[key], ROOT + "/" + key, "exec", dont_inherit=True, optimize=0)
        del code
        row["complete"] = True
        tick()
    return values, expected, authority


def main():
    global INITIAL, ROOT_CREATED, TREE_BEFORE, TREE_AFTER
    values, expected, authority = preflight()
    parent = open_fd("ancestor0", "/", os.O_RDONLY | os.O_DIRECTORY)
    for number, part in enumerate(os.path.dirname(ROOT).strip("/").split("/"), 1):
        key = "parent" if number == 3 else "ancestor" + str(number)
        parent = open_fd(key, part, os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    prepare_review_parent(parent)
    try:
        s = metadata(directory=parent, name=os.path.basename(ROOT))
    except FileNotFoundError:
        tick()
        need(IO["mkdir_calls"] < 7, "fixed_root_creation_budget")
        IO["mkdir_calls"] += 1
        os.mkdir(os.path.basename(ROOT), 0o700, dir_fd=parent)
        ROOT_CREATED = True
    else:
        need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid(), "ordinary_existing_owned_root")
    root = open_fd("root", os.path.basename(ROOT), os.O_RDONLY | os.O_DIRECTORY, directory=parent)
    root_stat = metadata(fd=root)
    need(stat.S_ISDIR(root_stat.st_mode) and root_stat.st_uid == os.geteuid()
         and stamp(root_stat) == stamp(metadata(directory=parent, name=os.path.basename(ROOT))),
         "opened_root_path_identity")
    INITIAL = top_inventory(root)
    need(len(INITIAL) <= 61, "bounded_previous_root_inventory")
    need(not set(INITIAL) & (OUTPUTS | {"source_v1", "transport_v1", RECEIPT}),
         "create_only_source_authority_and_absent_runner_outputs")
    for directory in DIRECTORIES:
        create_directory(directory)
    rows = CFG["rows"] + [authority]
    for row in rows:
        directory, name = row["directory"], row["name"]
        key = directory + "/" + name
        write_new(FD[directory], name, values[key], key)
        raw, meta = read_file(FD[directory], name, row["pin"])
        need(raw == values[key], "first_full_readback:" + key)
        WRITES[key] = {"pin": row["pin"], "metadata": meta, "complete": True}
    write_new(FD["review_parent"], REVIEW_NAME, values[REVIEW_PATH], REVIEW_PATH)
    raw, meta = read_file(FD["review_parent"], REVIEW_NAME, REVIEW_PIN)
    need(raw == values[REVIEW_PATH], "first_full_review_readback")
    WRITES[REVIEW_PATH] = {"pin": REVIEW_PIN, "metadata": meta, "complete": True}
    TREE_BEFORE = verify_new_tree()
    for directory in reversed(DIRECTORIES):
        sync(FD[directory])
    sync(FD["review_parent"])
    for row in rows:
        directory, name = row["directory"], row["name"]
        key = directory + "/" + name
        raw, meta = read_file(FD[directory], name, row["pin"], WRITES[key]["metadata"])
        FINAL[key] = {"pin": row["pin"], "metadata": meta, "complete": True}
        need(raw == values[key] and FINAL[key] == WRITES[key], "last_full_readback:" + key)
    raw, meta = read_file(FD["review_parent"], REVIEW_NAME, REVIEW_PIN,
                         WRITES[REVIEW_PATH]["metadata"])
    FINAL[REVIEW_PATH] = {"pin": REVIEW_PIN, "metadata": meta, "complete": True}
    need(raw == values[REVIEW_PATH] and FINAL[REVIEW_PATH] == WRITES[REVIEW_PATH],
         "last_full_review_readback")
    TREE_AFTER = verify_new_tree()
    need(TREE_AFTER == TREE_BEFORE, "whole_new_tree_metadata_and_inventory_unchanged")
    verify_review_parent(full=True)
    verify_old_root()
    sync(root)
    sync(parent)
    for directory in reversed(DIRECTORIES):
        close(directory)
    need(not CLEANUP, "materialization_close_error")


try:
    main()
except BaseException as error:
    remember(error)
finally:
    DEADLINE = START + 50
    for key in list(FD):
        if key not in ("root", "parent", "deployment", "review_parent"):
            close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("materialization_cleanup_errors"))

result = {"schema": "hepta.minilm.observer-source-materialization.v4",
          "complete": FIRST is None and len(WRITES) == 19 and FINAL == WRITES
              and TREE_AFTER == TREE_BEFORE and len(COMPILES) == 13
              and all(row["complete"] for row in COMPILES) and not CLEANUP,
          "root": ROOT, "root_created": ROOT_CREATED, "source": ROOT + "/source_v1",
          "authority": ROOT + "/transport_v1/AUTH.observe.json", "config_pin": CONFIG_PIN,
          "source_publication": CFG.get("source_publication"),
          "approval_publication": CFG.get("approval_publication"), "source_freeze": FREEZE_PIN,
          "old_top_level_before": INITIAL, "old_top_level_after": AFTER,
          "new_directory_identities": NEW_DIR_IDENTITIES, "directory_prefix": DIRECTORY_PREFIX,
          "source_tree_before": TREE_BEFORE, "source_tree_after": TREE_AFTER,
          "compile_only": COMPILES,
          "producer": {"root": DEPLOYMENT, "metadata": PRODUCER_METADATA,
              "old_top_level_before": PRODUCER_BEFORE, "old_top_level_after": PRODUCER_AFTER,
              "review_parent_before": REVIEW_METADATA_BEFORE,
              "review_parent_after": REVIEW_METADATA_AFTER,
              "old_transport_members_before": REVIEW_BEFORE,
              "old_transport_members_after": REVIEW_AFTER,
              "authority_before": PRODUCER_AUTH_BEFORE, "authority_after": PRODUCER_AUTH_AFTER},
          "review_copy": {"path": REVIEW_PATH, "pin": REVIEW_PIN,
              "original_publication": REVIEW_PUBLICATION, "create_only": True,
              "old_install_output_manifest_changed": False},
          "new_files": WRITES, "final_readback": FINAL, "written_prefix": list(WRITE_PREFIX),
          "first_error": FIRST, "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "old_files_opened_for_write": 0, "candidate_imports": 0, "candidate_exec": 0,
          "network_calls": 0, "subprocesses": 0, "model_calls": 0,
          "runner_outputs_created": 0, "installed_environment_writes": 0}
receipt_pin, receipt_error, final_inventory_complete = None, None, False
try:
    need("root" in FD, "root_descriptor_for_failure_receipt")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    need(len(raw) <= 65536, "bounded_materialization_receipt")
    write_new(FD["root"], RECEIPT, raw, RECEIPT)
    returned, _ = read_file(FD["root"], RECEIPT, pin(raw))
    need(returned == raw, "receipt_full_readback")
    receipt_pin = pin(raw)
    sync(FD["root"])
    if result["complete"]:
        verify_old_root(include_receipt=True)
        verify_review_parent(full=False)
        final_inventory_complete = True
except BaseException as error:
    receipt_error = {"type": type(error).__name__, "message": str(error)}
    remember(error)
finally:
    for key in list(FD):
        close(key)
    if CLEANUP and FIRST is None:
        remember(RuntimeError("late_materialization_cleanup_errors"))
ok = result["complete"] and final_inventory_complete and FIRST is None and not CLEANUP and receipt_error is None
summary = {"schema": "hepta.minilm.observer-materialization-summary.v4", "complete": ok,
           "receipt": ROOT + "/" + RECEIPT, "receipt_pin": receipt_pin,
           "first_error": FIRST, "receipt_error": receipt_error, "cleanup_errors": CLEANUP,
           "final_inventory_complete": final_inventory_complete, "IO": IO,
           "written_prefix": WRITE_PREFIX, "compile_only": COMPILES,
           "review_copy": {"path": REVIEW_PATH, "pin": REVIEW_PIN},
           "elapsed_seconds": time.monotonic() - START}
print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
sys.exit(0 if ok else 1)
