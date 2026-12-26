"""Fixed artificial qualification inputs, never HAR data or parameter search."""
import datetime
import hashlib
import json
import pathlib
import struct
import time

Q = 1 << 24
FEATURE_LIMIT = 349525
SEEDS = [11, 19, 23, 31, 43, 59, 71, 83]


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def pin(path):
    path = pathlib.Path(path).resolve(strict=True)
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write(path, value):
    path = pathlib.Path(path)
    data = value if isinstance(value, bytes) else encoded(value)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        import os
        os.fsync(handle.fileno())
    return pin(path)


def rfc3339(unix_ms):
    return datetime.datetime.fromtimestamp(unix_ms // 1000, datetime.timezone.utc).replace(
        microsecond=(unix_ms % 1000) * 1000).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def shared(root, protocol, producer_source, start_unix_ms):
    """All seven nominal arms and eight declared seeds share these six bytes."""
    root = pathlib.Path(root)
    encodings = {}
    for name in ["encoder", "tokenizer", "normalizer", "quantization", "preprocessing", "adapter"]:
        encodings[name] = write(root / (name + ".json"), {
            "schema": "hepta.research.har.a2.artificial-encoding.v1",
            "source_kind": "artificial_qualification", "role": name,
            "raw_har_rows_read": 0, "one_shared_artifact": True,
        })
    normalizer = write(root / "normalizer-receipt.json", {
        "source_kind": "artificial_qualification", "declared_fit_split": "T1",
        "actual_t1_rows_read": 0, "not_a_real_har_fit": True,
        "normalizer_sha256": encodings["normalizer"]["sha256"],
    })
    profile = {
        "schema": "hepta.research.har.shared-profile.v1", "study_id": "a2.fixed.artificial.qualification",
        "source_kind": "artificial_qualification", "logical_cell_id": "research.har.fixed.reader",
        "protocol_sha256": pin(protocol)["sha256"],
        "source_archive_sha256": hashlib.sha256(b"explicit artificial source; no HAR bytes").hexdigest(),
        "normalizer_fit_receipt": normalizer, "parameter_producer_source": pin(producer_source),
        "normalizer_fit_split": "T1", "shared_across_all_arms_and_seeds": True, "seeds": SEEDS,
        "owner_valid_from_unix_ms": start_unix_ms - 1000,
        "owner_expires_unix_ms": start_unix_ms + 72 * 60 * 60 * 1000 - 1000,
        "encodings": encodings,
    }
    profile_pin = write(root / "SHARED_PROFILE.json", profile)
    heads = {}
    for name, bias in [("low", Q // 4), ("tie", Q // 2), ("high", 3 * Q // 4)]:
        document = {
            "schema": "hepta.sequence-reader.head.v1", "cell_id": profile["logical_cell_id"],
            "modality": "multimodal", "attention": "causal", "bias_q24": bias,
            **{name + "_digest": item["sha256"] for name, item in encodings.items()},
            **{name + "_q24": [0] * 12 for name in ["query", "key", "value", "local"]},
        }
        heads[name] = write(root / ("HEAD_" + name + ".json"), document)
    # Two additional fixed, nonzero heads reach the original HAR-domain score
    # endpoints. These literals were derived before all numerical execution.
    for name, bias, key_sign in [("boundary_low", Q // 4, 1),
                                 ("boundary_high", 3 * Q // 4, -1)]:
        document = {
            "schema": "hepta.sequence-reader.head.v1", "cell_id": profile["logical_cell_id"],
            "modality": "multimodal", "attention": "causal", "bias_q24": bias,
            **{role + "_digest": item["sha256"] for role, item in encodings.items()},
            "query_q24": [Q // 2] * 12, "key_q24": [key_sign * (Q // 2)] * 12,
            "value_q24": [Q] * 12, "local_q24": [Q] * 12,
        }
        heads[name] = write(root / ("HEAD_" + name + ".json"), document)
    return profile_pin, heads


def windows(count, prefix):
    output = []
    for n in range(count):
        # Fixed literal-domain inputs. Zero Q/K/V/local makes the independently
        # declared expected output exactly the bias for every window.
        values = [((row * 12 + col + n) % 7 - 3) * 1024
                  for row in range(16) for col in range(12)]
        raw = struct.pack("<192q", *values)
        output.append({
            "window_id": f"{prefix}.window.{n:03}",
            "source_sha256": hashlib.sha256(b"artificial window source " + raw).hexdigest(),
            "numeric_le_sha256": hashlib.sha256(raw).hexdigest(), "values_q24": values,
        })
    return output


def boundary_windows(count, prefix, sign):
    """No search: each row is the declared original +/-349525 boundary."""
    if sign not in [-1, 1]:
        raise ValueError("literal boundary sign")
    result = windows(count, prefix)
    for row in result:
        row["values_q24"] = [sign * FEATURE_LIMIT] * 192
        raw = struct.pack("<192q", *row["values_q24"])
        row["numeric_le_sha256"] = hashlib.sha256(raw).hexdigest()
        row["source_sha256"] = hashlib.sha256(b"artificial HAR-domain boundary " + raw).hexdigest()
    return result


def invocation(name, mode, count, head, profile, binary_sha, manifest_sha, unit, transport,
               deadline_ns, expiry_ms, generation=1):
    now_ns = time.monotonic_ns()
    remaining = deadline_ns - now_ns
    if remaining <= 0:
        raise TimeoutError("original qualification budget exhausted before input")
    now_ms = time.time_ns() // 1_000_000
    return {
        "schema": "hepta.research.har.a2-invocation.v1", "mode": mode,
        "unit_id": "artificial.fixed.unit", "arm": "frozen", "seed": SEEDS[0],
        "learning_generation": generation, "checkpoint_slot": "qualification",
        "phase": name, "ordinal": 0, "invocation_id": "a2." + name,
        "scope_id": "scope.a2." + name, "run_id": "run.a2." + name,
        "executable_sha256": binary_sha, "frozen_source_manifest_sha256": manifest_sha,
        "profile": profile, "head": head, "windows": windows(count, name),
        "clock": {
            "boot_id": pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "time_namespace": str(pathlib.Path("/proc/self/ns/time").readlink()),
            "caller_monotonic_ns": now_ns, "deadline_monotonic_ns": deadline_ns,
            "remaining_unit_active_ns": remaining, "original_expires_unix_ms": expiry_ms,
            "observed_rfc3339": rfc3339(now_ms), "deadline_rfc3339": rfc3339(expiry_ms),
        },
        "output_directory": str(pathlib.Path(unit) / name),
        "unit_output_directory": str(unit),
        "transport_directory": str(pathlib.Path(transport) / name) if mode == "owned_chunk" else None,
    }
