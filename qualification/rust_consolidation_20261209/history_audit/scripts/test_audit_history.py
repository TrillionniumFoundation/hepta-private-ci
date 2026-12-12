"""Real Git regressions for history/path classification; tiny isolated repo."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile


SCRIPT = Path(__file__).with_name("audit_history.py")


def main():
    with tempfile.TemporaryDirectory(prefix="hepta-history-audit-") as temp:
        root = Path(temp)
        repo = root / "repo"
        repo.mkdir()

        def git(*args, stdin=None):
            return subprocess.check_output(["git", "-C", str(repo), *args], input=stdin, stderr=subprocess.PIPE).decode().strip()

        def put(name, content):
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

        def commit(message):
            git("add", "-A")
            git("commit", "-m", message)
            return git("rev-parse", "HEAD")

        git("init", "-b", "main")
        git("config", "user.name", "Audit fixture")
        git("config", "user.email", "audit-fixture@example.invalid")
        put("initial.rs", "fn initial() {}\n")
        pre_hia = commit("initial")
        put("hia/module.rs", "fn hia_baseline() {}\n")
        common = commit("shared baseline")
        put("a.rs", "fn a() {}\n")
        a = commit("a")
        git("checkout", "--detach", common)
        put("b.rs", "fn b() {}\n")
        b = commit("b")
        git("checkout", "--detach", a)
        git("merge", "--no-ff", b, "-m", "first criss-cross merge")
        base = git("rev-parse", "HEAD")
        git("branch", "-f", "main", base)
        git("checkout", "-b", "ordinary", base)
        put("ordinary.rs", "fn ordinary() {}\n")
        ordinary = commit("ordinary Rust")
        git("checkout", "-b", "renamed-out", base)
        (repo / "normal").mkdir()
        git("mv", "hia/module.rs", "normal/module.rs")
        commit("rename HIA source away")
        git("checkout", "-b", "added-deleted", base)
        put("transient.HIA", "temporary\n")
        commit("add transient HIA")
        git("rm", "transient.HIA")
        commit("delete transient HIA")
        git("checkout", "-b", "baseline-import", pre_hia)
        put("old-branch.rs", "fn old_branch() {}\n")
        commit("old ordinary branch")
        git("merge", "--no-ff", base, "-m", "import common baseline")
        git("checkout", "--detach", base)
        put("only-at-merge.hia", "merge-specific HIA\n")
        git("add", "only-at-merge.hia")
        special_tree = git("write-tree")
        multi = git("commit-tree", special_tree, "-p", b, "-p", a, stdin=b"second criss-cross merge\n")
        git("branch", "multiple-bases", multi)
        git("reset", "--hard", base)
        git("checkout", "-b", "guard-HIA-source", ordinary)
        put("named-only.rs", "fn named_only() {}\n")
        named = commit("named source with ordinary paths")
        git("branch", "ordinary-alias", named)
        git("checkout", "-b", "named-descendant", named)
        put("later.rs", "fn later() {}\n")
        commit("ordinary descendant of protected tip")
        git("branch", "guard-HIA-shared-base", base)
        git("branch", "frozen-excluded", ordinary)
        git("checkout", "--orphan", "unrelated")
        git("rm", "-rf", ".")
        put("isolated.rs", "fn isolated() {}\n")
        commit("independent repository root")
        snapshot = root / "heads.tsv"
        snapshot.write_text(git("for-each-ref", "--format=%(objectname)\t%(refname)", "refs/heads") + "\n")
        previous = root / "previous.json"
        previous.write_text(json.dumps([
            {"name": "main", "sha": base, "classification": "keep_main"},
            {"name": "frozen-excluded", "sha": base, "classification": "protect_hia_delta"},
        ]))
        spec = importlib.util.spec_from_file_location("history_audit", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.BASE = base
        sys.argv = [str(SCRIPT), "--repo", str(repo), "--out", str(root / "out"),
                    "--snapshot", str(snapshot), "--previous", str(previous), "--candidate", ordinary]
        module.main()
        rows = {row["name"]: row for row in json.loads((root / "out/history-branch-classification.json").read_text())}
        assert rows["ordinary"]["classification"] == "ordinary_rust_history"
        assert rows["baseline-import"]["classification"] == "ordinary_rust_history"
        assert rows["renamed-out"]["hia_witness"]["path"] == "hia/module.rs"
        assert rows["added-deleted"]["classification"] == "protected_hia"
        assert rows["multiple-bases"]["classification"] == "protected_hia"
        assert set(rows["multiple-bases"]["merge_bases"]) == {a, b}
        assert rows["multiple-bases"]["hia_witness"]["path"] == "only-at-merge.hia"
        assert rows["ordinary-alias"]["classification"] == "protected_hia"
        assert rows["named-descendant"]["classification"] == "protected_hia"
        assert rows["guard-HIA-shared-base"]["classification"] == "protected_hia"
        assert rows["frozen-excluded"]["classification"] == "protected_hia"
        assert rows["unrelated"]["classification"] == "review_unrelated_history"
        assert rows["unrelated"]["merge_bases"] == []
        assert rows["main"]["classification"] == "keep_main"
        print("PASS: ordinary baseline; rename source; add/delete history; baseline import; multiple merge bases; merge-only HIA; named alias and descendant; unrelated root; frozen prior exclusion")


if __name__ == "__main__":
    main()
