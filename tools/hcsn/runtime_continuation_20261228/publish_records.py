"""Archive captured UTF-8 records and publish path-only projections.

This utility does not invoke a model, native kernel, or remote process. JSON is
parsed by Python so large integral request fingerprints remain exact.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def publish(payload, private, public):
    private.mkdir(parents=True, exist_ok=True)
    public.mkdir(parents=True, exist_ok=True)
    manifest = {"schema": "hepta.hcsn.runtime.public-projections.v1", "records": []}
    replacements = sorted(payload["replacements"].items(), key=lambda x: -len(x[0]))
    for row in payload["records"]:
        raw = row["text"].encode("utf-8")
        if row.get("sha256") is not None and sha(raw) != row["sha256"]:
            raise ValueError("captured bytes do not match recorded SHA: " + row["name"])
        name = Path(row["name"])
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("unsafe relative artifact name")
        original = private / name
        original.parent.mkdir(parents=True, exist_ok=True)
        with original.open("xb") as stream:
            stream.write(raw)
        changes = []

        def text_value(value, location):
            changed = value
            for before, after in replacements:
                changed = changed.replace(before, after)
            # Unexpected user-home/workspace paths are rejected for review.
            if re.search(r"/(?:home|workspace)/", changed):
                raise ValueError("unmapped private path in " + row["name"])
            if changed != value:
                changes.append({"location": location,
                                "original_value_sha256": sha(value.encode("utf-8")),
                                "public_value": changed})
            return changed

        def walk(value, location="$"):
            if isinstance(value, str):
                return text_value(value, location)
            if isinstance(value, list):
                return [walk(v, location + "/" + str(i)) for i, v in enumerate(value)]
            if isinstance(value, dict):
                return {k: walk(v, location + "/" + str(k)) for k, v in value.items()}
            return value

        if row["kind"] == "json":
            source = json.loads(row["text"])
            projected = walk(source)
            output = raw if not changes else (json.dumps(projected, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        elif row["kind"] == "text":
            output = text_value(row["text"], "$").encode("utf-8")
        else:
            raise ValueError("unknown record kind")
        if re.search(rb"/(?:home|workspace)/", output):
            raise ValueError("private path remains in projected bytes")
        target = public / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(output)
        manifest["records"].append({"name": str(name), "provenance": row["provenance"],
                                    "original_bytes": len(raw), "original_sha256": sha(raw),
                                    "public_bytes": len(output), "public_sha256": sha(output),
                                    "changed_string_values": changes,
                                    "non_string_values_unchanged": True})
    destination = public / payload["manifest_name"]
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("payload", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("public", type=Path)
    args = parser.parse_args()
    result = publish(json.loads(args.payload.read_text()), args.private, args.public)
    print(json.dumps({"records": len(result["records"]),
                      "changed_string_values": sum(len(x["changed_string_values"]) for x in result["records"])}))
