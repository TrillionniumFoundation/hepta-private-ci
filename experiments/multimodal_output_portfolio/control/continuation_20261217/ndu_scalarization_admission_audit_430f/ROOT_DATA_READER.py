import hashlib, json, re
from pathlib import Path
root = Path("/dev/shm/hepta-ndu-root-reception-20261218")
data = json.loads((root/"scalarization_packet.json").read_bytes())
checks = []
def need(ok, name):
    if not ok:
        raise ValueError(name)
    checks.append(name)
def identity(text):
    raw = text.encode()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
pieces = data["diff"].split("diff --git ")[1:]
need(len(pieces) == len(data["files"]) == 5, "exact five-file patch")
records, adds, removes = [], 0, 0
for record, piece in zip(data["files"], pieces):
    lines = piece.splitlines(keepends=True)
    need(lines[0].rstrip() == "a/"+record["path"]+" b/"+record["path"], "exact path")
    old = record["old_text"].splitlines(keepends=True)
    have = identity(record["old_text"])
    need(have["git_blob"] == record["preimage"], "fresh old Git identity")
    after = identity(record["new_text"])
    need(all(after[k] == record[k] for k in after), "new full byte identity")
    result, cursor, seen_hunk = [], 0, False
    for line in lines[1:]:
        if line.startswith("@@"):
            m = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n", line)
            need(m is not None, "canonical hunk header")
            start = int(m[1])-1
            need(start >= cursor, "nonoverlapping hunk")
            result.extend(old[cursor:start])
            cursor, seen_hunk = start, True
        elif not seen_hunk:
            need(line.startswith(("index ", "--- ", "+++ ")), "patch framing")
        elif line[0] in (" ", "-"):
            need(cursor < len(old) and old[cursor] == line[1:], "exact hunk preimage")
            if line[0] == " ":
                result.append(line[1:])
            else:
                removes += 1
            cursor += 1
        elif line[0] == "+":
            result.append(line[1:])
            adds += 1
        else:
            raise ValueError("unexpected patch record")
    result.extend(old[cursor:])
    need("".join(result) == record["new_text"], "full patch reconstruction")
    records.append(dict(path=record["path"], before=have, after=after))
need((adds, removes) == (116, 10), "exact added removed lines")
report = dict(schema="root-scalarization-text-preimage-v1", ref=data["ref"],
              passed=True, checks=checks, check_count=len(checks), files=records,
              added_lines=adds, removed_lines=removes, candidate_execution=False,
              compile=False, tests=False, fmt=False)
(root/"SCALARIZATION_ROOT_DATA_CHECK.json").write_text(json.dumps(report, indent=2)+"\n")
print(json.dumps(report))
