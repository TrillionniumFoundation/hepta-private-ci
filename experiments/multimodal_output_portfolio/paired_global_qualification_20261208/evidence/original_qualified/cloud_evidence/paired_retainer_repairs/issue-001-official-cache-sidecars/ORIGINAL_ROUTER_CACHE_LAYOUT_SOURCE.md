# Official router cache provenance

Public hepta-runtime commit 69b34953bc4fd3bedc2170374a993df08c2fad69, tools/cloud-compute/hepta_compute.py; local complete source SHA256 14a351e982a17e6b3bd141b387e12c91d4f0c8fa44ee463b056cdc1178475cd1.

The matching observed cache has the same documented sidecars; public source is not asserted to be the complete current deployed SDK.

```python
                if "close_unstarted" in record["effects"]:
                    return self.cleanup_unstarted(record, observe_only=True)
                return self.observe_locked(record)

    def kaggle_logs(self, record, directory, max_bytes):
        cursor, pages, chunks, replaced = None, [], [], 0
        while len(pages) < 1024:
            args = ["batch", "logs", "--request-id", record["provider_request_id"], "--limit", "65536"]
            if cursor:
                args.extend(["--cursor", cursor])
            try:
                page = self.call(record, args)
            except RouterError as exc:
                if exc.code == "LOG_REPLACED" and exc.details.get("next_cursor") and replaced < 2:
                    cursor, pages, chunks = exc.details["next_cursor"], [], []
                    replaced += 1
                    continue
                raise
            size = page.get("snapshot_bytes")
            text = page.get("text")
            following = page.get("next_cursor")
            if not isinstance(size, int) or size < 0 or size > max_bytes or not isinstance(text, str):
                raise RouterError("LOG_SIZE_OR_SCHEMA_INVALID")
            if not isinstance(following, str) or not re.fullmatch(r"\d+:\d+", following):
                raise RouterError("LOG_CURSOR_INVALID")
            if cursor and page.get("cursor") != cursor:
                raise RouterError("LOG_CURSOR_IDENTITY_CHANGED")
            pages.append(page)
            chunks.append(text.encode())
            if sum(map(len, chunks)) > max_bytes:
                raise RouterError("LOG_COLLECTION_LIMIT")
            if page.get("eof") is True:
                payload = b"".join(chunks)
                redacted = any(item.get("redacted") is True for item in pages)
                if not redacted and (len(payload) != size or digest(payload) != page.get("snapshot_sha256")):
                    raise RouterError("LOG_INTEGRITY_MISMATCH")
                atomic_write(directory / "stdout.log", payload)
                atomic_write(directory / "provider-log-pages.json", canonical(pages) + b"\n")
                return {"path": str(directory / "stdout.log"), "bytes": len(payload), "sha256": digest(payload),
                        "redacted": redacted, "provider_snapshot_sha256": page.get("snapshot_sha256"), "complete": True}

    def finish_collection(self, record, directory):
        record["state"] = "COLLECTED"
        record["lease_until"] = 0
        self.store.save(record, {"event": "complete_and_resources_reconciled"})
        atomic_write(directory / "router-receipt.json", canonical(record) + b"\n")
        return record
```
