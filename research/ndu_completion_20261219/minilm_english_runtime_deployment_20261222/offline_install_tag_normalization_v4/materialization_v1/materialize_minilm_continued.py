"""Create only the frozen offline-install v4 source and exact approved authority."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2"
SOURCE_COMMIT = "6517df39b3cd36e9633bbcb901957e8f0990d7e4"
FREEZE_PIN = {"bytes": 2893, "sha256": "85f168e3bd8174d4003f981695c38409168e27dbb1ef08afe13cb2186713d37e"}
TEMPLATE_PIN = {"bytes": 13672, "sha256": "fb1cc83645c04ae8379a12e2be3fe5e05b96f7da29f0ee6a3a46c21b9742f74b"}
PREVIOUS_AUTH_PIN = {"bytes": 9278, "sha256": "9ab1f5ce3b937d1ebaeeeea0285c6df7dc2b8e79431a0b69ef9a8a0129e00f33"}
PYTHON_NAMES = {"run_minilm_continued.py", "deploy_network.py", "deploy_wheels.py",
                "deploy_support.py", "inspect_minilm_install.py", "byte_inputs.py",
                "owned_command.py"}
RECEIPT = "MATERIALIZATION_OFFLINE_INSTALL_SOURCE_v4.json"
OUTPUTS = {"install_v4", "venv_v1"}
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
INITIAL, AFTER, CFG, CONFIG_PIN, ROOT_CREATED = {}, {}, {}, None, False
NEW_DIR_IDENTITIES = {}
COMPILES = []
IO = {"read_requested": 0, "read_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0,
      "metadata_calls": 0, "directory_entries": 0, "fsync_calls": 0}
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
