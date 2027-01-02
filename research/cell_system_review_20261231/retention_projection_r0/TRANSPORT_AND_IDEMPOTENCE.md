# Decode the public reference bundle

PUBLIC_INPUTS_AND_RECORDS_TRANSPORT_R0.json retains the ZIP byte-for-byte as base64 because the publication connector reads UTF-8 text. This transport change does not rerun an experiment.

    import base64, hashlib, json
    from pathlib import Path
    t = json.loads(Path("PUBLIC_INPUTS_AND_RECORDS_TRANSPORT_R0.json").read_text())
    raw = base64.b64decode(t["archive_base64"], validate=True)
    assert len(raw) == t["decoded_bytes"]
    assert hashlib.sha256(raw).hexdigest() == t["decoded_sha256"]
    with Path(t["decoded_filename"]).open("xb") as handle:
        handle.write(raw)

Then follow REPRODUCTION.md. The 437,728-byte ZIP has SHA256 3062549d7e1d577cc9df0524211c513207ec08e84c60bdf8535045773b70f3a0; all 34 members were checked byte-for-byte.

Idempotence applies to the selected probability word. The 96-byte narrow reply also echoes the proposal; this field can change on a second projection. The frozen reference test explicitly accounts for that change.
