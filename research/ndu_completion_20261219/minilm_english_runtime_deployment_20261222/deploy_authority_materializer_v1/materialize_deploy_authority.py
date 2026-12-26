import hashlib, json, os, stat, sys, time
CFG = json.loads("{\"root\":\"/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1\",\"receipt\":\"/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1/DEPLOY_AUTH_MATERIALIZATION_v1.json\",\"source_dir\":\"source_v1\",\"rows\":[{\"directory\":\"transport_v1\",\"name\":\"AUTH.deploy.json\",\"pin\":{\"bytes\":3949,\"sha256\":\"be07b0532fd105ca7922cd3c0910d97a5653afca94aae9de81040bc2954036ec\"},\"content\":\"{\\n  \\\"schema\\\": \\\"hepta.minilm.deployment-authorization.v1\\\",\\n  \\\"approved\\\": true,\\n  \\\"source\\\": \\\"/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1/source_v1\\\",\\n  \\\"source_freeze\\\": {\\n    \\\"bytes\\\": 2015,\\n    \\\"sha256\\\": \\\"1e02e5c0fb9a60fb44e1e347c519ac584555ba214c8a35de837a42bad8cc57fb\\\"\\n  },\\n  \\\"python_pin\\\": {\\n    \\\"bytes\\\": 7477160,\\n    \\\"sha256\\\": \\\"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41\\\"\\n  },\\n  \\\"abi\\\": {\\n    \\\"path\\\": \\\"/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1/observations_v1/ABI.json\\\",\\n    \\\"pin\\\": {\\n      \\\"bytes\\\": 1282,\\n      \\\"sha256\\\": \\\"b61353ddf301ba1cb8ea5f2fd937d03499fe3119037b745540ba3444aefc2ca9\\\"\\n    },\\n    \\\"accepted_by_Root\\\": true,\\n    \\\"H\\\": {\\n      \\\"job_id\\\": \\\"1a2b1f2288a-d253-2ea88\\\",\\n      \\\"request_digest\\\": \\\"ef91c972215cf3ab1e8333e51c0bc1e5aba3490ecb4a911bdb2d4459e049fc2d\\\",\\n      \\\"exit_code\\\": 0,\\n      \\\"complete\\\": true,\\n      \\\"durable\\\": true,\\n      \\\"terminal\\\": true,\\n      \\\"stdout_eof\\\": true,\\n      \\\"stderr_eof\\\": true\\n    },\\n    \\\"publication\\\": {\\n      \\\"repository\\\": \\\"TrillionniumFoundation/hepta-private-ci\\\",\\n      \\\"commit\\\": \\\"c9cae113a56df959dffb768faa698125a55bd69b\\\",\\n      \\\"prefix\\\": \\\"research/ndu_completion_20261219/minilm_english_cpython314_probe_20261222/\\\",\\n      \\\"stdout_name\\\": \\\"ABI_ORIGINAL.json\\\",\\n      \\\"Root_review_blob\\\": \\\"84fc7e9db6c6e1063f16847b49c8779031b63e70\\\",\\n      \\\"Root_review_pin\\\": {\\n        \\\"bytes\\\": 3118,\\n        \\\"sha256\\\": \\\"d91f3b1937c239401bce530c9bd5f26ca772c2250bc391ca15bf76ff19cc8dcc\\\"\\n      }\\n    },\\n    \\\"terminal_projection\\\": \\\"H.terminal projects published Root review H.terminal_confirmed=true; stdout unmodified.\\\"\\n  },\\n  \\\"bootstrap_roots\\\": [\\n    \\\"/usr/lib/python3.14\\\",\\n    \\\"/usr/share/python-wheels\\\"\\n  ],\\n  \\\"original_Owner\\\": {\\n    \\\"blob\\\": \\\"f63107c6786ada223029e7ea0a572b5ed796f783\\\",\\n    \\\"bytes\\\": 18154,\\n    \\\"sha256\\\": \\\"e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16\\\"\\n  },\\n  \\\"retries\\\": 0,\\n  \\\"numeric_epoch_admitted\\\": false,\\n  \\\"model_calls\\\": 0,\\n  \\\"stage\\\": \\\"deploy\\\",\\n  \\\"output\\\": \\\"/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1/deploy_v1\\\",\\n  \\\"resolution\\\": {\\n    \\\"accepted_by_Root\\\": true,\\n    \\\"H\\\": {\\n      \\\"job_id\\\": \\\"1a2b20f68f4-d253-2ee90\\\",\\n      \\\"request_digest\\\": \\\"bcb842f1c28ef16f203b01d09a5f3e21a0a2240282124066199c4675c4850752\\\",\\n      \\\"exit_code\\\": 0,\\n      \\\"complete\\\": true,\\n      \\\"durable\\\": true,\\n      \\\"terminal\\\": true,\\n      \\\"stdout_eof\\\": true,\\n      \\\"stderr_eof\\\": true,\\n      \\\"stdout_bytes\\\": 138,\\n      \\\"stderr_bytes\\\": 0,\\n      \\\"timed_out\\\": false,\\n      \\\"cancelled\\\": false\\n    },\\n    \\\"manifest_pin\\\": {\\n      \\\"bytes\\\": 16663,\\n      \\\"sha256\\\": \\\"4f9a3b2de487de4c7670c299295354356a2360b1e82b34b8bdc78896f0dcf008\\\"\\n    },\\n    \\\"result_pin\\\": {\\n      \\\"bytes\\\": 139166,\\n      \\\"sha256\\\": \\\"6272f7f32fc28f52bcd355d20cd64d194aeb8b1980711f91fbdcb5bd5742eaaa\\\"\\n    },\\n    \\\"resolved_inputs_pin\\\": {\\n      \\\"bytes\\\": 7934,\\n      \\\"sha256\\\": \\\"14716baa42d373cf6984509eee916ead8012e1d56fd12cd09f93b3ff9a70a44e\\\"\\n    },\\n    \\\"publication\\\": {\\n      \\\"repository\\\": \\\"TrillionniumFoundation/hepta-private-ci\\\",\\n      \\\"commit\\\": \\\"257783989b138baacf071ccf99937a5c5899fcdc\\\",\\n      \\\"prefix\\\": \\\"research/ndu_completion_20261219/minilm_english_runtime_deployment_20261222/resolve_actual_v1/\\\"\\n    },\\n    \\\"Root_review\\\": {\\n      \\\"bytes\\\": 12924,\\n      \\\"sha256\\\": \\\"b546b42abd0524d6a0af45771991bec549c75ab53e81c701597d19d97a4e245c\\\"\\n    }\\n  },\\n  \\\"required_Root_review\\\": \\\"Only after complete actual resolve/H/manifest and actual bootstrap source/wheel review. Fill exact prior pins; no metadata prediction.\\\",\\n  \\\"root_boundaries\\\": {\\n    \\\"reads\\\": [\\n      \\\"source_v1\\\",\\n      \\\"observations_v1/ABI.json\\\",\\n      \\\"resolve_v1/* listed by its exact MF\\\",\\n      \\\"/usr/bin/python3.14\\\",\\n      \\\"fixed_local_bootstrap_sources_and_pip\\\"\\n    ],\\n    \\\"writes\\\": [\\n      \\\"deploy_v1\\\",\\n      \\\"wheelhouse_v1\\\",\\n      \\\"model_v1\\\",\\n      \\\"venv_v1\\\"\\n    ],\\n    \\\"network\\\": \\\"20 exact URLs/lengths from approved resolved manifest plus original English6 fixed URLs; no install index/network/dependency search\\\"\\n  }\\n}\\n\"}],\"existing_authority_pin\":{\"bytes\":2639,\"sha256\":\"b35b0f5530b07039d8908cf9b50873e2f3fe3024f0c52baf8eafdccf05ef213c\"},\"source_freeze_sha256\":\"1e02e5c0fb9a60fb44e1e347c519ac584555ba214c8a35de837a42bad8cc57fb\",\"source_publication\":\"2218bd102d40bf5449b18ec4f92a86df979f38b3\",\"approval_publication\":\"2f39f360c4b2874ec1819e6bfe776150342a66a5\",\"read_cap\":65536,\"write_cap\":65536,\"work_seconds\":60}")
START = time.monotonic()
FD = {}
CLEANUP = []
BEFORE = {}
AFTER = {}
WRITES = {}
IO = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0, "write_calls": 0}
FIRST = None

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def tick():
    need(time.monotonic() - START <= CFG["work_seconds"], "materialization_deadline")

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def own(key, fd):
    need(key not in FD, "duplicate_owned_descriptor")
    FD[key] = fd
    return fd

def close(key):
    fd = FD.pop(key, None)
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as e:
            CLEANUP.append({"key": key, "type": type(e).__name__, "message": str(e)})

def read_file(directory, name, wanted):
    tick()
    fd = own("member", os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory))
    try:
        s = os.fstat(fd)
        meta = stamp(s)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1
             and stat.S_IMODE(s.st_mode) == 0o600 and s.st_size == wanted["bytes"],
             "regular_single_0600_member:" + name)
        need(stamp(os.stat(name, dir_fd=directory, follow_symlinks=False)) == meta,
             "initial_path_identity:" + name)
        parts = []
        count = 0
        while count < wanted["bytes"]:
            tick()
            n = min(65536, wanted["bytes"] - count)
            need(IO["read_bytes"] + n <= CFG["read_cap"] and IO["read_calls"] < 4096,
                 "materializer_read_budget")
            raw = os.read(fd, n)
            IO["read_calls"] += 1
            IO["read_bytes"] += len(raw)
            need(bool(raw), "short_source:" + name)
            parts.append(raw)
            count += len(raw)
        need(IO["read_bytes"] + 1 <= CFG["read_cap"] and IO["read_calls"] < 4096,
             "materializer_eof_budget")
        extra = os.read(fd, 1)
        IO["read_calls"] += 1
        IO["read_bytes"] += len(extra)
        need(not extra, "extra_source:" + name)
        raw = b"".join(parts)
        need(pin(raw) == wanted, "full_member_pin:" + name)
        need(stamp(os.fstat(fd)) == meta ==
             stamp(os.stat(name, dir_fd=directory, follow_symlinks=False)),
             "stable_member:" + name)
        return raw, meta
    finally:
        close("member")

def write_new(directory, name, raw):
    tick()
    need(IO["write_bytes"] + len(raw) <= CFG["write_cap"], "materializer_write_budget")
    fd = own("new_member", os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                   os.O_NOFOLLOW, 0o600, dir_fd=directory))
    try:
        view, at = memoryview(raw), 0
        while at < len(view):
            tick()
            n = os.write(fd, view[at:])
            IO["write_calls"] += 1
            need(n > 0 and IO["write_calls"] <= 4096, "materializer_write_call_budget")
            IO["write_bytes"] += n
            at += n
        os.fsync(fd)
    finally:
        close("new_member")

def main():
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1, "isolated_materializer")
    need(len(CFG["rows"]) == 1, "exact_one_deploy_authority")
    row = CFG["rows"][0]
    need(row["directory"] == "transport_v1" and row["name"] == "AUTH.deploy.json",
         "fixed_new_authority_path")
    raw = row["content"].encode("utf-8")
    need(pin(raw) == row["pin"], "embedded_fixed_bytes")
    need(os.path.realpath(CFG["root"]) == CFG["root"], "canonical_fixed_root")
    base = own("base", os.open(CFG["root"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
    for name in ("deploy_v1", "wheelhouse_v1", "model_v1", "venv_v1"):
        need(not os.path.lexists(CFG["root"] + "/" + name), "new_paths_only:" + name)
    need(not os.path.lexists(CFG["receipt"]), "create_only_receipt")
    directory = own("transport", os.open("transport_v1", os.O_RDONLY |
        os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=base))
    need(set(os.listdir(directory)) == {"AUTH.resolve.json"}, "only_prior_resolve_authority")
    previous, meta = read_file(directory, "AUTH.resolve.json", CFG["existing_authority_pin"])
    BEFORE["AUTH.resolve.json"] = {"pin": CFG["existing_authority_pin"], "metadata": meta}
    write_new(directory, row["name"], raw)
    observed, meta = read_file(directory, row["name"], row["pin"])
    need(observed == raw, "new_full_bytes")
    WRITES["transport_v1/AUTH.deploy.json"] = {"pin": row["pin"], "metadata": meta, "complete": True}
    need(set(os.listdir(directory)) == {"AUTH.resolve.json", "AUTH.deploy.json"},
         "exact_authority_inventory")
    os.fsync(directory)
    observed, meta = read_file(directory, row["name"], row["pin"])
    AFTER["transport_v1/AUTH.deploy.json"] = {"pin": row["pin"], "metadata": meta, "complete": True}
    need(AFTER == WRITES, "new_file_final_full_identity")
    previous_after, prior_meta = read_file(directory, "AUTH.resolve.json", CFG["existing_authority_pin"])
    need(previous_after == previous and prior_meta == BEFORE["AUTH.resolve.json"]["metadata"],
         "prior_resolve_authority_unchanged")
    os.fsync(base)
    close("transport")
    need(not CLEANUP, "materialization_close_error")

try:
    main()
except BaseException as e:
    FIRST = {"type": type(e).__name__, "message": str(e)}
finally:
    for key in list(FD):
        if key != "base":
            close(key)
    if CLEANUP and FIRST is None:
        FIRST = {"type": "RuntimeError", "message": "materialization_cleanup_errors"}

result = {"schema": "hepta.root.minilm-deploy-authority-materialization.v1",
          "complete": FIRST is None and len(WRITES) == 1 and AFTER == WRITES,
          "source_root": CFG["root"] + "/" + CFG["source_dir"],
          "source_freeze_sha256": CFG["source_freeze_sha256"],
          "source_publication": CFG["source_publication"],
          "approval_publication": CFG["approval_publication"],
          "new_files": WRITES, "final_readback": AFTER, "previous_authority": BEFORE,
          "first_error": FIRST, "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "old_source_writes": 0, "candidate_imports": 0, "model_calls": 0, "Cargo_calls": 0}
receipt_error = None
try:
    need("base" in FD, "retained_base_descriptor")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    need(len(raw) <= 32768, "bounded_materialization_receipt")
    write_new(FD["base"], os.path.basename(CFG["receipt"]), raw)
    os.fsync(FD["base"])
except BaseException as e:
    receipt_error = {"type": type(e).__name__, "message": str(e)}
finally:
    for key in list(FD):
        close(key)
ok = result["complete"] and not CLEANUP and receipt_error is None
print(json.dumps({"complete": ok, "receipt": CFG["receipt"], "first_error": FIRST,
                  "receipt_error": receipt_error, "cleanup_errors": CLEANUP},
                 sort_keys=True, separators=(",", ":")), flush=True)
sys.exit(0 if ok else 1)
