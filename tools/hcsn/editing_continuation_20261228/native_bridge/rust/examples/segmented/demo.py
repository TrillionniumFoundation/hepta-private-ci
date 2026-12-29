"""Generate in-memory qualification examples with both parities of signed Q24 half-steps."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

Q = 1 << 24


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def bits(value):
    return int.from_bytes(struct.pack("<f", value / Q), "little")


def packet(payload):
    return struct.pack("<I", len(payload)) + payload


def case(width, span):
    weights = [[m * (Q // 2) if k % 1024 == 0 else 0 for k in range(width)]
               for m in [1, -1, 3, -3]]
    bias = [5, -7, 2, -1]
    hidden = [[t] * width for t in [1, -1, 3, -3, 5, -5, 7]]
    dots = [[sum(w * v for w, v in zip(row, vector, strict=True))
             for row in weights] for vector in hidden]
    expected = [[round(Fraction(n, Q)) + b for n, b in zip(row, bias, strict=True)]
                for row in dots]
    target = [[bits(n / Q + b) for n, b in zip(row, bias, strict=True)] for row in dots]
    checkpoint = digest(canonical([weights, bias]))
    source = digest(b"controlled-columns-example")
    profile = digest(b"exact-f32-half-step-case")
    context = dict(checkpoint=checkpoint, source=source, profile=profile,
                   session="signed-half", generation=1, start_event=0, steps=7,
                   before_state=digest(b"test-start"), after_state=digest(b"test-end"))
    members = []
    payloads = []
    for off in range(0, width, span):
        n = min(span, width - off)
        frame = canonical(dict(
            schema="hepta.hcsn.native-event-frame.v1", context=dict(context, width=n),
            inputs=[bits(0)] * (32 * 7),
            hidden=[bits(v) for axis in hidden for v in axis[off:off + n]],
        ))
        projection = canonical(dict(
            schema="hepta.hcsn.native-act-projection.v1", checkpoint=checkpoint,
            source=source, profile=profile, head="ACT", width=n, outputs=4,
            weights=[bits(v) for row in weights for v in row[off:off + n]],
            bias=[bits(b) for b in bias] if off == 0 else [0] * 4,
        ))
        members.append(dict(offset=off, width=n, frame=digest(frame), projection=digest(projection)))
        payloads.extend([frame, projection])
    raw_pin = digest(b"".join(v.to_bytes(16, "little", signed=True) for r in dots for v in r))
    output_pin = digest(b"".join(struct.pack("<q", v) for r in expected for v in r))
    plan = canonical(dict(
        schema="research.native-act-members.v1", width=width, span=span,
        first=dict(context, width=span), members=members, target=target,
        raw_le128=raw_pin, output_le64=output_pin,
    ))
    return digest(plan), b"".join(packet(v) for v in [plan, *payloads]), raw_pin, output_pin


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--prepared"], ["--compare"]):
        raise SystemExit("python3 demo.py PATH_TO_SEGMENTED_EXAMPLE [--prepared|--compare]")
    program = Path(sys.argv[1]).resolve(strict=True)
    for width in [1024, 2048, 2560]:
        for span in [1024, 512]:
            plan, data, raw, output = case(width, span)
            reply = subprocess.check_output([program, plan, *sys.argv[2:]], input=data, timeout=30)
            result = json.loads(reply)
            if (result["raw_le128"], result["output_le64"]) != (raw, output):
                raise ValueError("independent complete-row reference")
            if result["maximum_f32_error"] > 0.5 / Q:
                raise ValueError("signed nearest-even example")
            print(json.dumps({k: v for k, v in result.items() if not k.endswith("_ns")},
                             sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
