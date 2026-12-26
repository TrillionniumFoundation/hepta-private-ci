"""Read-only literal MEM/frame checks. No tested Rust, HIA or kernel imports."""

from hashlib import sha256
import json
import struct

LIBRARY = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"
BRIDGE = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1 << 20,
            "bounded regular artifact: " + str(path))
    return json.loads(path.read_bytes())


def byte_list(value, size):
    require(type(value) is list and len(value) == size
            and all(type(x) is int and 0 <= x <= 255 for x in value), "byte array")
    return bytes(value)


def journal(data):
    require(data[:8] == b"HPTACJ04" and len(data) >= 40, "original CJ04 header")
    previous, offset, frames = sha256(data[:40]).digest(), 40, []
    while offset < len(data):
        require(offset + 4 <= len(data), "frame prefix")
        size = int.from_bytes(data[offset:offset+4], "big")
        end = offset + 4 + size
        require(0 < size <= 131072 and end + 32 <= len(data), "bounded complete frame")
        payload = data[offset+4:end]
        digest = sha256(b"hepta.cell.journal.frame.v1" + previous + (len(frames)+1).to_bytes(8, "big")
                        + size.to_bytes(8, "big") + payload).digest()
        require(digest == data[end:end+32], "whole journal chain")
        frames.append(payload)
        previous, offset = digest, end+32
    return frames, previous.hex()


def material(data):
    require(120 <= len(data) <= 16384 and data[:16] == b"HPTAMR01HPTACJ04", "retained material header")
    a, b = struct.unpack(">II", data[80:88])
    require(0 < a <= 4096 and 0 < b <= 8192 and 88+a+b+32 == len(data), "material segments")
    require(sha256(data[:-32]).digest() == data[-32:], "material full bytes")
    inp, raw = json.loads(data[88:88+a]), data[88+a:-32]
    require(raw[0] == 5, "original MEM tag")
    commit = json.loads(raw[1:])
    require(json.dumps(inp, separators=(",", ":")).encode() == data[88:88+a]
            and json.dumps(commit, separators=(",", ":")).encode() == raw[1:], "canonical original bytes")
    require(set(inp) == set("agent cell run principal definition frontier epoch revision checkpoint operation sequence action value".split())
            and set(commit) == set("kind index operation request returns elapsed".split()), "full codec fields")
    scope = b"hepta.cell.scope.v1"
    for name in ("agent", "cell", "run"):
        value = inp[name].encode()
        scope += len(value).to_bytes(4, "big") + value
    scope += byte_list(inp["principal"], 32)
    identity = (b"hepta.cell.mem-pair.request.v1" + sha256(scope).digest()
                + byte_list(inp["definition"], 32) + byte_list(inp["frontier"], 32)
                + sha256(byte_list(inp["checkpoint"], 160)).digest()
                + struct.pack(">QQQBi", inp["epoch"], inp["revision"], inp["sequence"], inp["action"], inp["value"])
                + inp["operation"].encode())
    require(sha256(identity).digest() == data[48:80] == byte_list(commit["request"], 32), "complete request binding")
    require(commit["kind"] == "commit_v1" and commit["index"] == 0 and commit["operation"] == inp["operation"],
            "original commit operation")
    return inp, commit, raw


def actual(pair):
    require(len(pair) == 160 and pair[:8] == b"HPTAMP01", "full actual pair")
    registers = [struct.unpack("<8Qi", pair[start:start+68]) for start in (24, 92)]
    require(registers[0][6] == registers[1][6], "paired actual validity")
    require(all(r[8] % 8192 == 0 and -2048 <= r[8]//8192 <= 2048 and (r[6] or r[8] == 0)
                for r in registers), "exact Q24 grid")
    return (registers[0][8]//8192, registers[1][8]//8192, registers[0][6])


def check_phase(phase):
    request = load(phase / "MEM_INPUT.json")
    old = bytes.fromhex(request["snapshot"]["checkpoint_hex"])
    frames = [old[24:92], old[92:160]]
    first = struct.unpack("<8Qi", frames[0])
    action, value = request["action_tag"], request["value_q24"]
    schedule = []
    if action == 1:
        if not first[6]:
            schedule.append((0, 1, value))
        schedule += [(1, 4, 0), (1, 1, value)]
    elif action == 2:
        schedule += [(0, 4, 0), (1, 4, 0)]
    else:
        require(action == value == 0, "HOLD encoding")
    schedule += [(0, 3, 0), (1, 3, 0)]
    paths = sorted(phase.glob("mem-*/ORIGINAL_MEM_STDOUT.raw"))
    require(len(paths) <= len(schedule), "no redispatched MEM microstep")
    rows = []
    for path, (slot, operation, write) in zip(paths, schedule):
        row = load(path)
        source = frames[slot]
        before = struct.unpack("<8Qi", source)
        command = struct.pack("<8Qi", 1, operation, before[2], before[3], before[4], before[4]+1,
                              before[3]+int(operation == 4), 0, write)
        next_state = list(before)
        next_state[3] += int(operation == 4)
        next_state[4] += 1
        next_state[5] = next_state[4]
        if operation == 1:
            next_state[6], next_state[8] = 1, write
        elif operation == 4:
            next_state[6], next_state[8] = 0, 0
        next_state = struct.pack("<8Qi", *next_state)
        prefix = struct.pack("<QQ", before[6], before[3]) if operation == 3 else bytes(16)
        output = prefix + next_state + struct.pack("<i", before[8] if operation == 3 else 0)
        require(row["library_sha256"] == LIBRARY and row["bridge_sha256"] == BRIDGE
                and row["buffers_preserved"] is True and row["status"] == 88, "true frozen MEM return")
        require(byte_list(row["source"], 68) == source and byte_list(row["command"], 68) == command
                and byte_list(row["output"], 88) == output, "literal complete MEM transition")
        transport = load(path.parent / "REQUEST.json")
        require(transport["source"] == row["source"] and transport["command"] == row["command"], "actual IPC binding")
        require(type(row["native_ns"]) is int and row["native_ns"] >= 0, "kernel time")
        frames[slot] = byte_list(row["output"], 88)[16:84]
        rows.append(row)
    admitted, _ = journal((phase / "ADMITTED.journal").read_bytes())
    admit = json.loads(admitted[-1][1:])
    require(admitted[-1][0] == 5 and admit["kind"] == "admit_v1" and admit["index"] == 0
            and admit["operation"] == request["operation_id"] and admit["action"] == action
            and admit["value"] == value and bytes(admit["request"]).hex() == request["operation_digest"], "durable actual admission")
    result = {"raw_calls": len(rows), "kernel_ns": sum(r["native_ns"] for r in rows), "committed": False}
    if (phase / "COMMITTED.json").exists():
        require(len(rows) == len(schedule), "complete macro must have all real calls")
        data = (phase / "MEM_RESULT.bin").read_bytes()
        inp, commit, raw = material(data)
        require(data[8:48] == (phase / "ADMITTED.journal").read_bytes()[:40]
                and inp["checkpoint"] == list(old) and inp["action"] == action and inp["value"] == value
                and inp["operation"] == request["operation_id"], "sealed full original input")
        require(commit["returns"] == [{"status": row["status"], "output": row["output"]} for row in rows],
                "material consumes original actual outputs")
        final_pair = old[:8] + struct.pack("<QQ", struct.unpack("<Q", old[8:16])[0]+1, request["macro_sequence"]) + b"".join(frames)
        record = load(phase / "COMMITTED.json")
        receipt = record["receipt"]
        after = {**request["snapshot"], "revision": request["snapshot"]["revision"]+1, "checkpoint_hex": final_pair.hex()}
        require(receipt == {"operation_id": inp["operation"], "operation_digest": data[48:80].hex(),
                "before": request["snapshot"], "after": after, "native_calls": len(rows),
                "dispatch_wall_nanos": commit["elapsed"]}, "entire committed receipt")
        history, anchor = journal((phase / "COMMITTED.journal").read_bytes())
        require(history == admitted + [raw], "one original commit frame, including exact readback")
        observed = record["witnessed"]
        require(observed["snapshot"] == after and observed["receipt"] == receipt
                and observed["header_digest"] == sha256(data[8:48]).hexdigest()
                and observed["shared_frame_anchor"] == {"sequence": len(history), "checkpoint_digest": anchor},
                "complete witnessed owner observation")
        result.update(committed=True, actual=actual(final_pair), receipt=receipt, witnessed=observed)
    return result
