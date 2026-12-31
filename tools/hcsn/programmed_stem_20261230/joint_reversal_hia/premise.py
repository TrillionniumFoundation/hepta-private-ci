"""Fixed observation-only input and signed PST4 contract."""
from pathlib import Path
import base64
import gzip
import hashlib
import json
import re
import struct
import sys
import zipfile

D = Path(__file__).resolve().parent
E = D.parent
WORK = E.parent / "work"
SCRATCH = WORK / "joint_reversal_hia"
H = WORK / "lp25"
sys.path[:0] = [str(WORK/"np"), str(E/"joint_fact_memory")]
import numpy as np

PINS = [[0,"static_iid",64,"efecfa5c4876897208422791b6dc2dc5eced2c9c636629db4997be68f9412c83"],[1,"markov_iid",64,"ef61af2b709e32eeb76c351b07a1d05fdc0fe4861d9f341dd7f883034ecd15f3"],[2,"forced_iid",64,"47c8bd1967b1b06bd5de273ee1025c049229de1fa2bdbb7d06efc09fdad824af"],[3,"static_long_shift",128,"b22008c0e1893f5f63a7f316c86004a3297fe98459de109d4ee1d9e6e9a06d4b"],[4,"markov_high_hazard",64,"112e2ba5f3a7c5bd14cd12b1ffb7378dd58a333229181f4b8f8291fee38014b7"],[5,"double_switch",96,"72b439eb7bd3fd0311d2fdc288d74a5dcfaab1b7f1291e3e3857a6577ad55f73"],[6,"static_noisy",96,"6a345623b5b6785a9b15e997ab25b68dac720549cadf810e7a07e73a1a409cd3"],[7,"markov_noisy",80,"bb725ad7599bb6ad498ccfdc9930be3063f9761ed9c9cfe018b55f10b51917ee"],[8,"late_single",72,"bdf098676db1861302f15bde10e0acb53dfa660da4d7ee4a1cc144d488a3f703"],[9,"late_double",96,"4fa68b1c153f361e5c001e2f286eee45b87ee2443dcb9bf2bc95c8c554fdecd8"],[10,"static_weak",80,"dc91ea5a954a1a00f7c6844437b9783a743a9b56f1c150ca65d55db9ca481cdb"],[11,"rapid",128,"49c94b74cd7a425379ccd3b0e280e1db9a7c86f267288e6311a7f8f161b91985"],[12,"triple",96,"9a58992c0ef119c1cf4a289261bd0c9d16028a085ed853e848ed53e55a0a6b36"],[13,"last_eight",128,"c6bbd5f57639835bb360e2c27a1851a5205aa862f9c4c7fe663387b4f2b7402c"],[14,"counter",128,"9769b9c0e50fdc9f3f39d93ba9d14bc8596f7e262dccea2fd320187bb295ed74"],[15,"counter",128,"2561d1074b1cc46dd0338dd2b3394e2acbf25566ff027ecfb46167b6f91f0324"],[16,"counter",128,"fd785c306c22580747230be6a48209c4942895a444b0ec1937962a0b5e4e4f65"]]
TRAIN = "3ee6ec43ab3e590eef63a73e3c0cb9028300bf816d345b986d18d537725f6851"
PACKET = "a00d36b11c6aafe73cb36cdd44b1b735d1516902cead813de4ccdcfaf0882882"
LIMBS = 26
BITS = 50
MASK = (1<<BITS)-1
WIDTH = LIMBS*8


def check(value, msg="PST4 contract"):
    if not value:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, pin):
    raw = path.read_bytes()
    check(sha(raw) == pin, path.name)
    return raw


def packet():
    store = pinned(E/"joint_persist/FIELDS.json", "5c4569a8eec40e268975782cee123f453d0744f31294f189475298331c970d25")
    obs = base64.b64decode(json.loads(store)["fields"]["observe"]["f32le"], validate=True)
    pst = pinned(E/"joint_belief_reversal/FIELDS.json", "11eeda98f3c75ed177d16ddc0acb125d2923f79642c9966221d927afdaa95eea")
    selector = bytes.fromhex(json.loads(pst)["selector"])
    combined = obs+selector
    check(len(obs)==128 and len(selector)==14)
    validate(combined)
    return combined


def validate(raw):
    check(type(raw) is bytes and len(raw)==142 and sha(raw)==PACKET)
    coeff = np.frombuffer(raw, "<f4", 32).reshape(2, 4, 2, 2).astype(float)
    scaled = coeff*1024
    check(np.array_equal(scaled, scaled.astype(int)) and scaled.min()>=0)
    check(np.all(scaled.sum(axis=(0,2))==1024))
    return scaled.astype("<u8"), struct.unpack_from("<4s10B", raw, 128)


def panels():
    # The upstream train member interleaves fields. Extract only binary observations.
    archive = H/"r2.zip"
    check(sha(archive.read_bytes())=="7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9")
    with zipfile.ZipFile(archive) as z:
        compressed = z.read("results/TRAIN_EPISODES.jsonl.gz")
    check(sha(compressed)=="4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea")
    strings = re.findall(rb'"observations"\s*:\s*"([+-]+)"', gzip.decompress(compressed))
    x = np.array([[1 if token==43 else -1 for token in s] for s in strings], dtype="i1")
    check(x.shape==(384,64) and sha(x.tobytes())==TRAIN)
    yield -1, "TRAIN", x
    for i, name, horizon, pin in PINS:
        with np.load(H/"reversal"/(str(i)+".npz"), allow_pickle=False) as z:
            x = z["x"]
        check(x.dtype == np.int8 and x.shape == (32768 if i<14 else 8192, horizon))
        check(sha(x.tobytes())==pin and np.all(abs(x)==1))
        yield i, name, x
