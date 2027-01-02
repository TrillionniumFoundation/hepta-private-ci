#!/usr/bin/env python3
"""Risk-directed HOST checks; no actual026 or Android qualification."""
import hashlib, io, json, subprocess, sys, time, types, warnings, zipfile
from pathlib import Path

base = Path(__file__).resolve().parent
out = base / "host-qualification-r1"
out.mkdir()
source = base / "inspect_retirement026.py"
raw = source.read_bytes()
m = types.ModuleType("inspector_exact_source")
m.__file__ = str(source)
exec(compile(raw, str(source), "exec"), m.__dict__)
checks, commands = [], []

def record(name, body):
    began = time.monotonic_ns()
    try:
        detail = body()
        row = {"name": name, "passed": True, "detail": detail}
    except Exception as error:
        row = {"name": name, "passed": False, "error": repr(error)}
    row["duration_ns"] = time.monotonic_ns() - began
    checks.append(row)

def rejects(body):
    try: body()
    except ValueError as error: return str(error)
    raise AssertionError("expected rejection")

src = out / "source/fixture"
src.mkdir(parents=True)
(src / "Legacy.java").write_text('package fixture; public final class Legacy { public int value() { return 7; } }\n')
(src / "Keep.java").write_text('package fixture; public final class Keep { public Legacy[] field; '
    'public java.util.function.IntSupplier lambda() { return () -> new Legacy().value(); } '
    'public String metadata() { return "libhepta_model_import.so 中"; } }\n')
classes = out / "classes"
classes.mkdir()
argv = ["/usr/bin/java", "-Xmx128m", "--module", "jdk.compiler/com.sun.tools.javac.Main",
        "-source", "8", "-target", "8", "-encoding", "UTF-8", "-d", str(classes),
        str(src / "Legacy.java"), str(src / "Keep.java")]
start = time.monotonic_ns()
p = subprocess.run(argv, capture_output=True, timeout=60)
for stream in ("stdout", "stderr"): (out / ("compile." + stream)).write_bytes(getattr(p, stream))
commands.append({"argv": argv, "returncode": p.returncode, "duration_ns": time.monotonic_ns()-start,
    "stdout": m.pin(p.stdout), "stderr": m.pin(p.stderr)})
if p.returncode: raise RuntimeError("real HOST javac fixture failed; raw logs retained")
binary = (classes / "fixture/Keep.class").read_bytes()

def parse_fixture():
    value = m.class_references(binary)
    assert value["major"] == 52 and value["name"] == "fixture/Keep"
    assert "fixture/Legacy" in value["class_references"]
    assert any(v["owner"] == "fixture/Legacy" and v["name"] == "value" for v in value["constant_pool_member_references"])
    assert any("libhepta_model_import.so" in s for s in value["review_string_matches"])
    assert any(v["owner"] == "java/lang/invoke/LambdaMetafactory" for v in value["constant_pool_member_references"])
    original = base.parent / "root-inputs/support/build_candidate016-r2.py"
    original_raw = original.read_bytes()
    assert hashlib.sha256(original_raw).hexdigest() == "faa86d378c96b0f22c1235051262528118a455721829e5e5920b1f63361b4969"
    old = types.ModuleType("actual_frozen_original_class_reader")
    old.__file__ = str(original)
    exec(compile(original_raw, str(original), "exec"), old.__dict__)
    actual = old.class_info(binary)
    assert {k:value[k] for k in ("name", "major", "fields", "methods")} == {k:actual[k] for k in ("name", "major", "fields", "methods")}
    (out / "CLASS-READBACK.json").write_bytes(m.encoded(value))
    return {"class": m.pin(binary), "matched_original_reader": True, "lambda_and_descriptor_edges": True}

def archive(rows):
    buf = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(buf, "w") as z:
            for name, data in rows: z.writestr(name, data)
    return buf.getvalue()

record("actual_java8_metadata_and_original_reader_agree", parse_fixture)
record("truncated_class_is_rejected", lambda: rejects(lambda:m.class_references(binary[:-1])))
record("duplicate_zip_is_rejected", lambda: rejects(lambda:m.zip_items(archive([("a", b"1"), ("a", b"2")]))))
record("escaping_zip_is_rejected", lambda: rejects(lambda:m.zip_items(archive([("../a", b"1")]))))
record("exact_zip_bytes_preserved", lambda: m.need(m.zip_items(archive([("fixture/Keep.class", binary)])) == {"fixture/Keep.class": binary}, "ZIP bytes differ"))
result = {"schema":"hepta.retirement-inspector-host-qualification.v1", "scope":"HOST_FIXTURE_ONLY",
          "passed":all(v["passed"] for v in checks), "checks":checks, "commands":commands,
          "source":m.pin(raw), "actual026_inspected":False, "phone_operations":0,
          "old_llm_retirement_qualified":False}
assert source.read_bytes() == raw
(out / "RESULT.json").write_bytes(m.encoded(result))
print(json.dumps({"passed":result["passed"], "cases":len(checks), "output":str(out)}))
sys.exit(0 if result["passed"] else 1)
