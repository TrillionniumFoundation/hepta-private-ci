"""Read-only bounded metadata views; no scientific imports or binary deserialization."""
import json
from pathlib import Path
from actions_io import bounded_read, inventory, pin
from transport_binding import require


def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "DUPLICATE_JSON_KEY")
        value[key] = item
    return value


def json_bytes(raw):
    def reject(value):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject)


class View:
    def __init__(self, fetch, rows):
        self.fetch = fetch
        self.rows = {}
        for row in rows:
            name = row["path"]
            require(type(name) is str and name and name.isascii() and len(name) <= 240
                    and not name.startswith("/") and not any(x in ("", ".", "..") for x in name.split("/"))
                    and name not in self.rows, "VIEW_MEMBER_NAME")
            require(type(row["bytes"]) is int and 0 <= row["bytes"] <= 4194304
                    and type(row["sha256"]) is str and len(row["sha256"]) == 64
                    and all(x in "0123456789abcdef" for x in row["sha256"]), "VIEW_MEMBER_PIN")
            self.rows[name] = {k: row[k] for k in ("bytes", "sha256")}

    def raw(self, name, limit=4194304):
        require(name in self.rows and self.rows[name]["bytes"] <= limit, "VIEW_MEMBER_LIMIT")
        body = self.fetch(name, limit)
        require(pin(body) == self.rows[name], "VIEW_READBACK_CHANGED")
        return body

    def json(self, name, limit=262144):
        return json_bytes(self.raw(name, limit))

    def identity(self, name):
        require(name in self.rows, "VIEW_IDENTITY_NAME")
        return self.rows[name]

    def subset(self, prefix):
        rows = [{"path": name[len(prefix):], **row} for name, row in sorted(self.rows.items())
                if name.startswith(prefix)]
        return View(lambda name, limit: self.raw(prefix + name, limit), rows)


class DiskView(View):
    def __init__(self, root):
        self.root = Path(root)
        rows, _ = inventory(self.root)
        super().__init__(lambda name, limit: bounded_read(self.root / name, limit), rows)

    def unchanged(self):
        rows, _ = inventory(self.root)
        require({r["path"]: {k: r[k] for k in ("bytes", "sha256")} for r in rows}
                == self.rows, "DISK_VIEW_AFTER_EXACT")
