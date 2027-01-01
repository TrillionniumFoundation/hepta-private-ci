"""Read immutable Git trees and HIA dependency declarations without checking out blobs."""

import json
from pathlib import Path, PurePosixPath
import re
import subprocess


class SourceInspectionError(ValueError):
    """A source observation was incomplete or a declared path was invalid."""


def repository_path(value: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or "\\" in value
        or "\0" in value
        or PurePosixPath(value).is_absolute()
        or any(part in ("", ".", "..") for part in value.split("/"))
    ):
        raise SourceInspectionError(f"Invalid repository path: {value!r}")
    return value


class SourceIndex:
    """Cache tree identities across branch tips; never follow filesystem symlinks."""

    def __init__(self, root: Path):
        self.root = root
        self.process = subprocess.Popen(
            ["git", "-C", str(root), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.trees = {}
        self.commits = {}
        self.protected = {}
        self.manifests = {}
        self.hia_history = {}
        self.changed_history = {}
        self.dependency_guards = {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        self.process.stdout.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=5)

    def read(self, oid: str, *, limit: int = 16 * 1024 * 1024) -> tuple[str, bytes]:
        if not isinstance(oid, str) or re.fullmatch(r"[0-9a-f]{40}", oid) is None:
            raise SourceInspectionError("A full immutable object SHA is required")
        self.process.stdin.write((oid + "\n").encode())
        self.process.stdin.flush()
        header = self.process.stdout.readline().split()
        if len(header) != 3 or not header[2].isdigit():
            raise SourceInspectionError(f"Cannot read Git object {oid}")
        size = int(header[2])
        if size > limit:
            raise SourceInspectionError(f"Git object exceeds inspection bound: {oid}")
        body = self.process.stdout.read(size)
        if len(body) != size or self.process.stdout.read(1) != b"\n":
            raise SourceInspectionError(f"Incomplete Git object: {oid}")
        return header[1].decode(), body

    def tree(self, commit: str) -> str:
        if commit not in self.commits:
            kind, body = self.read(commit)
            if kind != "commit" or not body.startswith(b"tree "):
                raise SourceInspectionError(f"Not a commit: {commit}")
            self.commits[commit] = body.splitlines()[0][5:].decode()
        return self.commits[commit]

    def entries(self, tree: str) -> dict[str, tuple[str, str]]:
        if tree not in self.trees:
            kind, body = self.read(tree)
            if kind != "tree":
                raise SourceInspectionError(f"Not a tree: {tree}")
            entries = {}
            position = 0
            while position < len(body):
                end = body.index(0, position)
                mode, name = body[position:end].split(b" ", 1)
                oid = body[end + 1 : end + 21].hex()
                if len(oid) != 40:
                    raise SourceInspectionError(f"Incomplete tree entry: {tree}")
                entries[name.decode("utf-8", "surrogateescape")] = (mode.decode(), oid)
                position = end + 21
            self.trees[tree] = entries
        return self.trees[tree]

    def lookup(self, tree: str, path: str) -> tuple[str, str] | None:
        parts = repository_path(path).split("/")
        current = ("40000", tree)
        for part in parts:
            if current[0] != "40000":
                return None
            current = self.entries(current[1]).get(part)
            if current is None:
                return None
        return current

    def hia_paths(self, tree: str) -> tuple[str, ...]:
        if tree not in self.protected:
            paths = []
            for name, (mode, oid) in self.entries(tree).items():
                folded = name.casefold()
                marked = re.search(r"(^|[_.-])hia($|[_.-])", folded)
                if folded.endswith((".hepta", ".hia")) or marked:
                    paths.append(name)
                if mode == "40000":
                    paths.extend(f"{name}/{path}" for path in self.hia_paths(oid))
            self.protected[tree] = tuple(sorted(paths))
        return self.protected[tree]

    def hia_reason(self, commit: str, baseline: str | None = None) -> str | None:
        """Distinguish inherited HIA only against an explicitly validated baseline."""
        source_has_hia = bool(self.hia_paths(self.tree(commit)))
        if baseline is None:
            return "hia_source_tree" if source_has_hia else None
        if not isinstance(baseline, str) or re.fullmatch(r"[0-9a-f]{40}", baseline) is None:
            raise SourceInspectionError("HIA history requires an immutable baseline SHA")
        key = (baseline, commit)
        if key not in self.hia_history:
            def git(*args: str, accepted=(0,)):
                result = subprocess.run(
                    ["git", "-C", str(self.root), *args], capture_output=True, text=True,
                    encoding="utf-8", errors="surrogateescape", timeout=300,
                )
                if result.returncode not in accepted:
                    raise SourceInspectionError("Cannot determine HIA preservation history")
                return result

            if git("merge-base", "--is-ancestor", commit, baseline, accepted=(0, 1)).returncode == 0:
                # A post-merge baseline cannot establish the branch's original scope.
                reason = "hia_source_tree" if source_has_hia else None
            else:
                bases = git("merge-base", "--all", baseline, commit, accepted=(0, 1))
                if len(bases.stdout.splitlines()) != 1:
                    reason = "hia_scope_unproven"
                else:
                    changed_paths = git(
                        "log", "--format=", "--no-ext-diff", "--no-textconv", "--no-renames",
                        "--diff-merges=first-parent", "--root", "--ignore-submodules=none",
                        "--name-only", "-z", f"{baseline}..{commit}", "--",
                    ).stdout.split("\0")
                    self.changed_history[key] = tuple(path for path in changed_paths if path)
                    reason = "hia_source_changes" if any(
                        "hia" in path.casefold() or path.casefold().endswith((".hepta", ".hia"))
                        for path in changed_paths
                    ) else None
            self.hia_history[key] = reason
        return self.hia_history[key]

    def dependency_changes(self, commit: str, baseline: str, paths: tuple[str, ...]) -> bool:
        """Do not excuse branch-authored dependency work merely because main retains it."""
        self.hia_reason(commit, baseline)
        if paths not in self.dependency_guards:
            ancestors = set()
            for path in paths:
                parts = path.split("/")
                ancestors.update("/".join(parts[:length]) for length in range(1, len(parts) + 1))
            self.dependency_guards[paths] = (frozenset(paths), ancestors)
        exact, ancestors = self.dependency_guards[paths]
        for changed in self.changed_history.get((baseline, commit), ()):
            if changed in ancestors:
                return True
            parts = changed.split("/")
            if any("/".join(parts[:length]) in exact for length in range(1, len(parts))):
                return True
        return False

    def dependency_paths(self, commits) -> set[str]:
        """Collect migration consumers and build inputs above actual native sources."""
        paths = set()
        for commit in sorted(set(commits)):
            tree = self.tree(commit)
            directories = set()
            for path in self.hia_paths(tree):
                entry = self.lookup(tree, path)
                if entry[0] == "40000":
                    directories.add(path)
                # A plain directory containing a .hepta/.hia file also declares
                # dependencies. Never require "hia" in its name.
                directories.update(
                    "" if parent == PurePosixPath(".") else str(parent)
                    for parent in PurePosixPath(path).parents
                )
            for directory in sorted(directories):
                manifest_path = f"{directory}/migration.json" if directory else "migration.json"
                declaration = self.lookup(tree, manifest_path)
                if declaration is None:
                    continue
                mode, oid = declaration
                if mode not in ("100644", "100755"):
                    raise SourceInspectionError("HIA migration declaration is not a regular blob")
                if oid not in self.manifests:
                    _, body = self.read(oid, limit=2 * 1024 * 1024)
                    self.manifests[oid] = self._dependencies(json.loads(body))
                declared = self.manifests[oid]
                paths.add(manifest_path)
                paths.update(declared)
                for source in declared:
                    for parent in PurePosixPath(source).parents:
                        if parent == PurePosixPath("."):
                            continue
                        manifest = str(parent / "Cargo.toml")
                        if self.lookup(tree, manifest):
                            for name in ("Cargo.toml", "build.rs", "BUILD.bazel"):
                                candidate = str(parent / name)
                                if self.lookup(tree, candidate):
                                    paths.add(candidate)
                for candidate in ("codex-rs/Cargo.lock", "MODULE.bazel", "MODULE.bazel.lock"):
                    if self.lookup(tree, candidate):
                        paths.add(candidate)
        return paths

    @staticmethod
    def _dependencies(document: dict) -> set[str]:
        if not isinstance(document, dict):
            raise SourceInspectionError("HIA migration declaration must be an object")
        paths = set()
        modules = document.get("candidate_modules", [])
        if not isinstance(modules, list):
            raise SourceInspectionError("HIA candidate_modules must be a list")
        for module in modules:
            if not isinstance(module, dict):
                raise SourceInspectionError("HIA candidate module must be an object")
            for field in ("hia_source", "source_path"):
                if field in module:
                    paths.add(repository_path(module[field]))
            for field in ("tests", "dependencies"):
                values = module.get(field, [])
                if not isinstance(values, list):
                    raise SourceInspectionError(f"HIA {field} must be a list of paths")
                paths.update(repository_path(value) for value in values)
        for section, fields in (
            ("native_link_gate", ("helper", "builder", "tests")),
            ("toolchain", ("lock",)),
        ):
            values = document.get(section, {})
            if not isinstance(values, dict):
                raise SourceInspectionError(f"HIA {section} must be an object")
            for field in fields:
                if field in values:
                    paths.add(repository_path(values[field]))
        return paths


def preservation_reason(
    root: Path, name: str, sha: str, preserved: set[str], *,
    source_index: SourceIndex | None = None, main: str | None = None,
    protected_paths: tuple[str, ...] = (),
    baseline: str | None = None,
) -> str | None:
    """Preserve HIA sources at any depth and differing declared dependency inputs."""
    if name in preserved:
        return "explicit_preservation"
    if "hia" in name.casefold():
        return "hia_branch_name"
    if source_index is None:
        with SourceIndex(root) as index:
            return preservation_reason(
                root, name, sha, preserved, source_index=index,
                main=main, protected_paths=protected_paths,
                baseline=baseline,
            )
    tree = source_index.tree(sha)
    hia_reason = source_index.hia_reason(sha, baseline)
    if hia_reason:
        return hia_reason
    if protected_paths:
        if main is None:
            raise SourceInspectionError("Dependency protection requires an immutable main")
        if baseline is not None and source_index.dependency_changes(sha, baseline, protected_paths):
            return "hia_dependency_changes"
        main_tree = source_index.tree(main)
        if any(source_index.lookup(tree, path) != source_index.lookup(main_tree, path)
               for path in protected_paths):
            return "hia_dependency_delta"
    return None


def retirement_disposition(name: str, default: str, included: bool, keep: str | None, has_pr: bool) -> str:
    if name == "main":
        return "keep_main"
    if name == default:
        return "keep_default"
    if keep:
        return "keep_preserved"
    if has_pr:
        return "keep_pull_request"
    return "eligible_merged" if included else "keep_unmerged"


def alias_groups(rows: list[dict]) -> dict:
    groups = {"sameCommit": {}, "sameTree": {}}
    for field, key in (("sha", "sameCommit"), ("tree", "sameTree")):
        for row in rows:
            groups[key].setdefault(row[field], []).append(row["branch"])
        groups[key] = {identity: names for identity, names in groups[key].items() if len(names) > 1}
    return groups
