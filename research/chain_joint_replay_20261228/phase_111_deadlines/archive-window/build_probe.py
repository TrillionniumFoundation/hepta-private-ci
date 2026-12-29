"""Regenerate test-only markers without touching a project checkout."""
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "archive-local"
FILES = HERE / "records"
SRC = Path("trillionnium/crates/trnm-data-availability/src/cell")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()


def raw(release):
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / SRC
        shutil.copytree(OLD / "base" / SRC, dest)
        shutil.copyfile(FILES / "retention.rs", dest / "retention.rs")
        if release != "A":
            patch = OLD / "source95.patch" if release == "B" else FILES / "archive43.patch"
            subprocess.run(["git", "apply", "--check", patch], cwd=tmp, check=True)
            subprocess.run(["git", "apply", patch], cwd=tmp, check=True)
        return {f.name: f.read_text() for f in dest.iterdir()}


def sub(s, a, b):
    need(s.count(a) == 1, a)
    return s.replace(a, b)


def before(s, original, label, function="tests::meter96::mark"):
    indent = original[:len(original)-len(original.lstrip())]
    marker = f'{indent}#[cfg(test)]\n{indent}{function}("{label}");\n'
    return sub(s, original, marker + original)


def after(s, original, label, function="tests::meter96::mark"):
    indent = original[:len(original)-len(original.lstrip())]
    marker = f'\n{indent}#[cfg(test)]\n{indent}{function}("{label}");'
    return sub(s, original, original + marker)


def instrument(clean, traced, arm):
    # Keep the actual archived test function and its original timing points.
    tests = traced["archive_tests.rs"].replace("meter43", "meter96").replace(
        "archive43", "archive96").replace("ARCH43 ", "ARCH96 ").replace("ARCHIVE43", "ARCHIVE96")
    tests = sub(tests, "        lost: usize,", "        lost: usize,\n        first: bool,")
    tests = sub(tests, "                    lost: 0,", "                    lost: 0,\n                    first: false,")
    tests = sub(tests, "                if trace.events.len() < 128 {", """                match label {
                    "attempt" => trace.first = true,
                    "returned" => trace.first = false,
                    _ => {}
                }
                if trace.events.len() < 128 {""")
    tests = sub(tests, "    impl Drop for Scope {", """    pub(in crate::cell::archive) fn first(label: &'static str) {
        let enabled = LOG.with(|log| log.borrow().as_ref().is_some_and(|trace| trace.first));
        if enabled {
            mark(label);
        }
    }

    impl Drop for Scope {""")
    if arm == "B":
        base_text = raw("A")["archive_tests.rs"]
        need(clean["archive_tests.rs"].startswith(base_text), "test extension")
        tests += clean["archive_tests.rs"][len(base_text):]
    s = clean["archive.rs"]
    r = clean["retention.rs"]
    s = sub(s, '        check_deadline(deadline)?;\n        write_catalog_until(&mut self.catalog, deadline, |tx| {\n' + (
        '            let ids = audit(tx, &self.config, deadline)?;' if arm == "A" else
        '            let before = audit_catalog(tx, &self.config, deadline, Some(&contract))?;'),
        '        check_deadline(deadline)?;\n        #[cfg(test)]\n        tests::meter96::mark("intent_begin");\n        write_catalog_until(&mut self.catalog, deadline, |tx| {\n' + (
        '            let ids = audit(tx, &self.config, deadline)?;' if arm == "A" else
        '            let before = audit_catalog(tx, &self.config, deadline, Some(&contract))?;'))
    s = before(s, "        self.check(deadline)?;\n        let durable = required_row(&self.catalog, &self.config, contract.operation)?;", "intent_return")
    s = before(s, "        let objects = if BATCHED {", "intent_reread")
    s = before(s, "                let readback = self.retention.reserve_until(object.clone(), deadline)?;", "physical_begin")
    s = after(s, "                let readback = self.retention.reserve_until(object.clone(), deadline)?;", "physical_ok")
    start = s.index("fn write_catalog_until<")
    stop = s.index("fn check_directory(")
    helper = s[start:stop]
    tx = "        let transaction =\n            connection.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;"
    helper = before(helper, tx, "catalog_begin")
    helper = after(helper, tx, "catalog_acquired")
    helper = after(helper, "        let result = write(&transaction)?;", "catalog_body_ok")
    helper = before(helper, "        transaction.commit()?;", "catalog_commit")
    helper = after(helper, "        transaction.commit()?;", "catalog_committed")
    helper = before(helper, "        Ok(result)", "catalog_on_time")
    s = s[:start] + helper + s[stop:]
    early = "tests::meter96::first"
    s = before(s, "                self.retention\n                    .check_reservation_set(&contract.objects, deadline)?;", "preflight_begin", early)
    s = before(s, "                write_row(\n                    tx,\n                    &DutyRow {", "write_begin", early)
    s = before(s, "    let actual: (Vec<u8>, Vec<u8>, u8, Vec<u8>) = connection.query_row(", "raw_readback", early)
    s = before(s, "    Ok(ids)\n}\n\nfn read_row(" if arm == "A" else
               "    Ok(CatalogAudit { ids, target })\n}\n\nfn read_row(", "scan_done", early)
    marker = "    let raw = connection.query_row(\n        \"SELECT funding,CASE WHEN length(wire)"
    s = sub(s, marker, """    #[cfg(test)]
    tests::meter96::first(if connection.is_autocommit() {
        "outside_lookup"
    } else {
        "transaction_lookup"
    });
""" + marker)
    s = before(s, '        return Ok(None);\n    };\n    let wire = wire.ok_or(CellErrorV1::Invalid("archive contract size"))?;', "lookup_miss", early)
    s = before(s, "    Ok(Some(DutyRow { contract, status }))", "lookup_hit", early)
    s += """
#[cfg(test)]
pub(super) fn mark_physical96(label: &'static str) {
    tests::meter96::first(label);
}
"""
    start = r.index("fn write_transaction_controlled<")
    stop = r.index("fn configure(", start)
    helper = r[start:stop]
    hook = "super::archive::mark_physical96"
    helper = before(helper, tx, "physical_lock_begin", hook)
    helper = after(helper, tx, "physical_lock_acquired", hook)
    helper = before(helper, "    connection.busy_timeout(original_busy)?;", "physical_tx_return", hook)
    r = r[:start] + helper + r[stop:]
    return {"archive.rs": s, "archive_tests.rs": tests, "retention.rs": r}


def make(arm):
    clean, traced = raw(arm), raw("43")
    source45 = json.loads((FILES / "source45.json").read_text())
    for name, t in traced.items():
        need(blob(t.encode()) == source45["objects"][name].get("unformatted", source45["objects"][name]["before"]), name)
    modified = instrument(clean, traced, arm)
    chunks = []
    for name in sorted(modified):
        a, b = clean[name], modified[name]
        path = (SRC / name).as_posix()
        diff = list(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a/" + path, "b/" + path))
        newer = iter(b.splitlines(True))
        need(all(original in newer for original in a.splitlines(True)), "all original lines retained " + name)
        chunks += [f"diff --git a/{path} b/{path}\n", f"index {blob(a.encode())}..{blob(b.encode())} 100644\n", *diff]
    data = "".join(chunks).encode()
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / SRC
        target.mkdir(parents=True)
        for name, text in clean.items():
            (target / name).write_text(text)
        subprocess.run(["git", "apply", "--check", "-"], cwd=tmp, input=data, check=True)
        subprocess.run(["git", "apply", "-"], cwd=tmp, input=data, check=True)
        need(all((target / n).read_text() == s for n, s in modified.items()), "round trip")
        subprocess.run(["git", "apply", "--reverse", "--check", "-"], cwd=tmp, input=data, check=True)
    return data


if __name__ == "__main__":
    need(sys.argv[1:] in [[], ["--check"]], "usage")
    for arm in "AB":
        patch = make(arm)
        dest = HERE / f"trace96-{arm}.patch"
        if sys.argv[1:]:
            need(dest.read_bytes() == patch, dest)
        else:
            dest.open("xb").write(patch)
        print(dest.name, hashlib.sha256(patch).hexdigest())
