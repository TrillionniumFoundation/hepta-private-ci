"""Verify retained cloud bytes and saved result consistency; never import tested code."""
from pathlib import Path, PurePosixPath
from fractions import Fraction as F
from collections import Counter
import gzip, hashlib, io, json, tarfile

ROOT = Path(__file__).resolve().parent
COLLECTED = ROOT / "collected"
VERIFIED = ROOT / "verified"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def pin(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def retain(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == data, "existing retained bytes differ: " + str(path))
    else:
        with path.open("xb") as stream:
            stream.write(data)


manifest_bytes = (COLLECTED / "CLOUD_MANIFEST.json").read_bytes()
require(pin(manifest_bytes) == dict(bytes=3198, sha256="845a83d5613baf1449f555ccea961f505579692e7ab2802678c1004eb945604a"),
        "cloud manifest router identity")
manifest = json.loads(manifest_bytes)
chunks = sorted((COLLECTED / "chunks").glob("*.bin"))
require(len(chunks) == 45, "exact chunk count")
for i, path in enumerate(chunks):
    require(path.name == f"{i * 60000:09d}.bin", "contiguous byte ranges")
    require(path.stat().st_size == (60000 if i < 44 else 25138), "chunk size")
packed = b"".join(path.read_bytes() for path in chunks)
require(pin(packed) == manifest["archive"], "complete archive identity")
require(pin(packed) == dict(bytes=2665138, sha256="6cf83c891dd6034dd76782bb2c658a2a53be715365eb8797c467c12bd712eee0"),
        "original router archive identity")
retain(COLLECTED / "CLOUD_OUTPUTS.tar.gz", packed)
files = {}
with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as archive:
    for member in archive.getmembers():
        p = PurePosixPath(member.name)
        require(member.isfile() and not p.is_absolute() and ".." not in p.parts
                and member.name not in files, "safe unique regular member")
        data = archive.extractfile(member).read()
        require(pin(data) == manifest["files"][member.name], "member identity")
        files[member.name] = data
        retain(VERIFIED / "retained" / member.name, data)
require(set(files) == set(manifest["files"]), "all manifest members present")
require(files["CLOUD_EXECUTION.json"] == (COLLECTED / "CLOUD_EXECUTION.json").read_bytes(),
        "wrapper bytes equal separately collected bytes")
require(files["SOURCE_PAYLOAD.tar.gz"] == (ROOT / "SOURCE_V1_BEFORE_EXECUTION.tar.gz").read_bytes(),
        "original frozen source payload")
science = ROOT.parent / "cell-latest/research/cell_system_audit_20261223/model_error_bounds_v1"
source_manifest = json.loads(files["payload/model_error_bounds_v1/SOURCE_MANIFEST_V1.json"])
require(files["payload/model_error_bounds_v1/SOURCE_MANIFEST_V1.json"] ==
        (science / "SOURCE_MANIFEST_V1.json").read_bytes(), "frozen source manifest")
for name, expected in source_manifest["source_files"].items():
    data = files["payload/model_error_bounds_v1/" + name]
    require(pin(data) == expected and data == (science / name).read_bytes(), "all seven frozen sources")
result = json.loads(files["capture/qualification/RESULT.json"])
execution = json.loads(files["CLOUD_EXECUTION.json"])
protocol = json.loads(files["capture/qualification/PROTOCOL_AT_START.json"])
require(result["status"] == execution["status"] == "PASS"
        and result["sources_unchanged"] and result["manifest_unchanged"], "terminal scientific result")
require(result["completed_counts"] == execution["completed_counts"] ==
        protocol["expected_completed_counts"], "three independent retained counter copies")
for name, expected in result["artifacts"].items():
    require(pin(files["capture/qualification/" + name]) == expected, "qualified output identity")
counts, stages, infinite, rejects_gamma, two, zero, bad_inputs = Counter(), 0, 0, 0, 0, 0, 0
largest_linear_ratio = (F(0), None)
small_example = None
with gzip.GzipFile(fileobj=io.BytesIO(files["capture/qualification/CASE_RECORDS.jsonl.gz"])) as stream:
    for line in stream:
        row = json.loads(line)
        counts[row["kind"]] += 1
        if row["kind"] == "grid":
            cap, ec, tv, gamma = map(F, row["args"][:4])
            horizon = row["args"][4]
            value = F(row["finite"]["error"])
            require(value == F(row["literal_value"]), "saved closed/literal equality")
            require(len(row["literal_steps"]) == horizon + 1, "saved stage count")
            require(F(0) <= value <= F(row["finite"]["tighter_linear_upper"]) <= F(row["finite"]["linear_upper"]),
                    "saved finite comparison bounds")
            stages += len(row["literal_steps"])
            for index, good, bad, weight, stage in row["literal_steps"]:
                require(F(good) + F(bad) == 1 and F(good) >= 0 and F(bad) >= 0,
                        "saved probability mass")
            if gamma == 1:
                require(row["infinite"]["type"] == row["action"]["type"] == "ValueError", "gamma=1 rejects")
                rejects_gamma += 1
            else:
                inf = row["infinite"]
                require((F(inf["error"]), F(inf["remaining_error"])) ==
                        tuple(map(F, row["oracle_infinite"])), "saved infinite/Bellman equality")
                require(F(inf["error"]) == value + F(inf["remaining_error"]), "saved remainder decomposition")
                require(F(0) <= F(inf["remaining_error"]) <= F(inf["maximum_tail"]), "saved remainder bounds")
                if F(inf["error"]):
                    ratio = F(inf["linear_upper"]) / F(inf["error"])
                    if ratio > largest_linear_ratio[0]:
                        largest_linear_ratio = (ratio, row["args"])
                infinite += 1
            if row["lambda"] == "1/100" and row["error_ratio"] == "1/1000" and tv == F(1, 1000) and gamma == F(99, 100) and horizon == 64:
                small_example = row
        elif row["kind"] == "two_error":
            require(F(row["regret"]) == 2 * F(row["error"]) > F(row["bound"]["error"]),
                    "retained two-error counterexample")
            two += 1
        elif row["kind"] == "zero_cap":
            require(all(F(v) == 0 for obj in row["values"] for v in obj.values()), "saved zero-cap result")
            zero += 1
        elif row["kind"] == "rejection":
            require(row["outcome"]["type"] in ("ValueError", "BudgetExceeded"), "saved input rejection")
            bad_inputs += 1
        else:
            raise ValueError("unknown saved record")
require(dict(counts) == {"grid":4320, "two_error":12, "zero_cap":2, "rejection":26}
        and sum(counts.values()) == 4360 and stages == 72900 and infinite == 3456
        and rejects_gamma == 864, "independently counted retained records")
report = dict(schema="hepta.model-error.collection-check.v1", status="PASS",
              tested_sources_imported=False, qualification_rerun=False, native_calls=0, owner_calls=0,
              archive=pin(packed), member_count=len(files), source_count=len(source_manifest["source_files"]),
              record_counts=dict(counts), total_rows=sum(counts.values()), literal_stage_rows=stages,
              infinite_rows=infinite, gamma_one_rows=rejects_gamma,
              maximum_linear_to_exact_infinite_ratio=str(largest_linear_ratio[0]),
              maximum_ratio_case=largest_linear_ratio[1], frozen_example=small_example,
              result=result, execution=execution)
retain(VERIFIED / "COLLECTION_CHECK.json", (json.dumps(report, indent=2) + "\n").encode())
print(json.dumps({key: report[key] for key in ("status","archive","member_count","source_count","record_counts",
       "total_rows","literal_stage_rows","infinite_rows","gamma_one_rows","maximum_linear_to_exact_infinite_ratio")}))
