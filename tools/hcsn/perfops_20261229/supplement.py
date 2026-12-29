"""Install two public, pinned root-level Rust compile inputs in an isolated tree."""
import hashlib
import json
from pathlib import Path
import re
import sys
import deps

COMMIT = "f564ad396e3142fa306b6a40305c6c24b33f539d"
ITEMS = {
    deps.CATALOG: ("hepta-fleet/src/module_catalog.rs","0790a39596629b0d042cd1a343688f9f1cb43400",
                   15,'include_str!("../../../docs/modules/MODULES.json")',
                   deps.OBJECT, deps.SHA, 60117),
    "apps/hepta-ui-shared/chat_transport.rs": (
        "hepta-matrixd/src/chat.rs", "f17f6778230181146cf600cb1642753966a89149",
        17, '#[path = "../../../apps/hepta-ui-shared/chat_transport.rs"]',
        "05bd5e8f1ed33ba98d1c0eaddea0157e72a8fc6a",
        "c878e1ec581247f92c5c5db2c6ff1f4bb537b83153ed1b2dda52ca249bc282d5", 8938),
}


def blob_id(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()


def check(ok, label):
    if not ok:
        raise ValueError(label)


def read(path):
    check(path.is_file() and path.resolve()==path, "source path")
    return path.read_bytes()


def dependencies(pinned, root):
    results = []
    for relative, (source, oid, line, marker, expected, sha, n) in ITEMS.items():
        rs = read(root/"codex-rs"/source)
        content = read(pinned/relative)
        check(blob_id(rs) == oid and marker in rs.decode().splitlines()[line-1], "import")
        check(blob_id(content) == expected and len(content)==n
              and hashlib.sha256(content).hexdigest() == sha, "dependency")
        if relative == deps.CATALOG:
            check(isinstance(json.loads(content),dict), "catalog")
        else:
            check(not deps.MACRO.search(content.decode())
                  and not re.search(rb"#\[\s*path\s*=",content), "nested references")
        results.append(dict(file=relative, bytes=n, blob=expected, sha256=sha, importer=source,
                            importer_blob=oid, line=line))
    return results


def install(pinned, root):
    check(root != pinned, "use a dedicated reconstruction directory")
    report = deps.scan(deps.files(root))
    check(report["sources"] == 6843 and
          report["outside"] == [(ITEMS[deps.CATALOG][0], 15, deps.CATALOG)]
          and report["other_literals"] == [list(ITEMS)[1]], "reconstruction")
    return place(pinned, root)


def place(pinned, root):
    plan = dependencies(pinned, root)
    for row in plan:
        p = root/row["file"]
        check(p.resolve()==p and not p.is_symlink(), "destination")
        if p.exists():
            check(read(p)==read(pinned/row["file"]), "refuse replacement")
    for row in plan:
        p = root/row["file"]
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            body = read(pinned/row["file"])
            check(hashlib.sha256(body).hexdigest()==row["sha256"], "source drift")
            with p.open("xb") as output:
                output.write(body)
    check(dependencies(root, root)==plan, "postcheck")
    return plan


def output(rows):
    return dict(commit=COMMIT, required_tree=deps.TRIAL, inputs=rows,
                source_verified=True, qualification=False)


if __name__ == "__main__":
    _, mode, source, *args = sys.argv
    src = Path(source).resolve(strict=True)
    if mode == "verify" and not args:
        result = dependencies(src,src)
    elif mode == "install" and len(args)==1:
        result = install(src, Path(args[0]).resolve(strict=True))
    else:
        raise SystemExit("verify SOURCE or install SOURCE RECONSTRUCTION")
    print(json.dumps(output(result),sort_keys=True,indent=2))
