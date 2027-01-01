"""Deterministic format regression; no actors, RNG, provider or saved-state run."""
import hashlib
import json
from pathlib import Path
import sys

from protocol_copy import check_protocol_copy

source = Path(sys.argv[1])
output = Path(sys.argv[2])
original = source.read_bytes()
digest = "c09ad228b649ee8c9844457f60ba35287c4c5c554c9952d7d868f26c1789b85a"
assert hashlib.sha256(original).hexdigest() == digest
value = json.loads(original)
copied = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
result = check_protocol_copy(original, copied, digest)
assert original != copied
checks = ["real frozen input passes its exact driver copy", "old raw-equality check fails the expected canonical copy"]
changed = dict(value)
changed["stage"] = "changed-after-freeze"
variants = [original, copied[:-1], b" " + copied,
            json.dumps(changed, sort_keys=True, separators=(",", ":")).encode() + b"\n"]
for variant in variants:
    try:
        check_protocol_copy(original, variant, digest)
    except ValueError:
        pass
    else:
        raise AssertionError("noncanonical or changed copied protocol accepted")
checks.append("four altered copies rejected, including same-object whitespace")
for raw in (b'{"x":1,"x":1}', b'{"x":NaN}', b'\xff'):
    try:
        check_protocol_copy(raw, b'{}\n', hashlib.sha256(raw).hexdigest())
    except (ValueError, UnicodeError):
        pass
    else:
        raise AssertionError("malformed original accepted")
checks.append("duplicate keys, nonfinite values and invalid UTF8 rejected")
try:
    check_protocol_copy(original + b"\n", copied, digest)
except ValueError:
    pass
else:
    raise AssertionError("changed original identity accepted")
checks.append("changed original input identity rejected")
record = dict(schema="hepta.new-seed.protocol-copy.regression.r0", status="passed", checks=checks,
              binding=result, source_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                             for name in ("protocol_copy.py", "verify_protocol_copy.py")},
              scientific_actor_calls=0, random_draws=0, original_result_modified=False,
              original_outer_failure_preserved=True, scope="future validator regression only")
with output.open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print(json.dumps(dict(status="passed",checks=len(checks),binding=result)))
