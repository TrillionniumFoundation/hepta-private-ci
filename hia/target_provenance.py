"""Content-bound ownership of Linux qualification Cargo targets.

Provenance for cooperating qualification runs, not authentication against an
owner who can replace source, cache and receipts together.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import stat
import subprocess
import sys

import build_script_cfg as build_cfg

SCHEMA = "codex.hia.cargo-target.v1"
ORIGIN = ".hia-target-origin.json"
ACTIVE = ".hia-target-active.json"
CACHE = ".hia-target-products.json"
CLIPPY_CONFIGURATION = ("codex-rs/Cargo.toml", "codex-rs/clippy.toml")
CLIPPY_DEP_ENV = ("# env-dep:CLIPPY_ARGS=--no-deps__CLIPPY_HACKERY__",
                  "# env-dep:CLIPPY_CONF_DIR")


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def file_record(path):
    hasher, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for raw in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(raw)
            size += len(raw)
    return {"bytes": size, "sha256": hasher.hexdigest()}


def decode(raw):
    def fields(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate target provenance field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=fields)


def atomic(path, value):
    temporary = path.with_name(path.name + ".new")
    with temporary.open("xb") as output:
        output.write(canonical(value) + b"\n")
        output.flush()
        os.fsync(output.fileno())
    temporary.replace(path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def source_files(repo):
    """Check frozen Git bytes and modes, plus each symlink's followed content."""
    records = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-rz", "HEAD"])
    files = {}
    for item in records.split(b"\0"):
        if not item:
            continue
        metadata, raw_name = item.split(b"\t", 1)
        mode, kind, blob = metadata.decode().split()
        name = os.fsdecode(raw_name)
        path = repo / name
        require(kind == "blob" and mode in ("100644", "100755", "120000"),
                "unsupported frozen source entry: " + name)
        linked = mode == "120000"
        require(path.is_symlink() == linked, "source file type changed: " + name)
        raw = os.fsencode(os.readlink(path)) if linked else path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(actual == blob, "frozen source bytes changed: " + name)
        row = {"mode": mode, "git_blob": blob, "bytes": len(raw), "sha256": digest(raw)}
        if linked:
            resolved = path.resolve(strict=True)
            require(resolved.is_relative_to(repo) and resolved.is_file(),
                    "source link must resolve inside the checkout: " + name)
            row["followed"] = {"path": str(resolved.relative_to(repo)), **file_record(resolved)}
        else:
            require(bool(path.stat().st_mode & 0o111) == (mode == "100755"),
                    "source executable mode changed: " + name)
        files[name] = row
    require(files, "empty frozen source inventory")
    require(all(row.get("followed", {}).get("path", name) in files
                for name, row in files.items()), "source link target is not tracked")
    return files


def source_snapshot(repo):
    repo = repo.resolve(strict=True)
    git = lambda *args: subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()
    state = {"revision": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
             "status": git("status", "--porcelain", "--untracked-files=all")}
    require(not state["status"], "target requires a clean frozen source checkout")
    files = source_files(repo)
    return {"root": str(repo), "git": state, "files": files,
            "files_sha256": digest(canonical(files))}


def toolchain(repo, rustc, env):
    def run(*args):
        return subprocess.check_output(list(args), cwd=repo / "codex-rs", env=env, text=True).strip()
    chosen = str(rustc or env.get("RUSTC") or run("rustup", "which", "rustc"))
    actual = Path(shutil.which(chosen, path=env.get("PATH")) or chosen).resolve(strict=True)
    if actual.name == "rustup":
        actual = Path(run("rustup", "which", "rustc")).resolve(strict=True)
    version = subprocess.check_output([str(actual), "-Vv"], cwd=repo / "codex-rs", env=env, text=True)
    sysroot = Path(run(str(actual), "--print", "sysroot")).resolve(strict=True)
    host = next(line.removeprefix("host: ") for line in version.splitlines() if line.startswith("host: "))
    paths = [actual]
    paths.extend(path for path in (sysroot / "lib").glob("*") if path.is_file())
    paths.extend(path for path in (sysroot / "lib/rustlib" / host / "lib").rglob("*") if path.is_file())
    tools = {}
    for name in ("cargo", "just", "cargo-nextest", "cc", "c++", "ar", "ld", "pkg-config"):
        executable = Path(shutil.which(name, path=env.get("PATH")) or "").resolve(strict=True)
        if executable.name == "rustup":
            executable = Path(run("rustup", "which", name)).resolve(strict=True)
        require(executable.is_file(), "missing qualification tool: " + name)
        tools[name] = str(executable)
        paths.append(executable)
    # A normal Rust target does not require the optional Clippy component.
    # If present, bind both actual tools before any Clippy dep-info can use it.
    clippy = [actual.with_name(name) for name in ("cargo-clippy", "clippy-driver")]
    if all(path.is_file() and not path.is_symlink() for path in clippy):
        for path in clippy:
            tools[path.name] = str(path)
            paths.append(path)
    return {"rustc": str(actual), "version": version, "tools": tools,
            "files": {str(path): file_record(path) for path in sorted(set(paths))}}


def configuration(repo, env):
    paths = [parent / ".cargo" / name for parent in (repo / "codex-rs", repo, *repo.parents)
             for name in ("config", "config.toml")]
    home = Path(env.get("CARGO_HOME", str(Path.home() / ".cargo"))).resolve()
    paths += [home / name for name in ("config", "config.toml")]
    files = {str(path): file_record(path) if path.exists() else None for path in paths}
    names = {"CC", "CXX", "AR", "LD", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_BOOTSTRAP",
             "CARGO_BUILD_TARGET", "CARGO_INCREMENTAL", "LIBCLANG_PATH", "PKG_CONFIG_PATH",
             "RUSTY_V8_ARCHIVE", "RUSTY_V8_SRC_BINDING_PATH", "V8_FROM_SOURCE", "V8_FORCE_DEBUG", "GN_ARGS", "CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS"}
    selected = {name: value for name, value in env.items() if name in names or
                name.startswith(("CARGO_BUILD_", "CARGO_PROFILE_", "CARGO_TARGET_", "CC_", "CXX_", "AR_", "CFLAGS_", "CXXFLAGS_", "CPPFLAGS_", "LDFLAGS_", "RUSTY_V8_")) and name != "CARGO_TARGET_DIR"}
    for name in ("RUSTY_V8_ARCHIVE", "RUSTY_V8_SRC_BINDING_PATH"):
        if name in selected and Path(selected[name]).is_file():
            files[selected[name]] = file_record(Path(selected[name]))
    for name in ("CC", "CXX", "AR", "LD"):
        if selected.get(name):
            executable = shutil.which(shlex.split(selected[name])[0], path=env.get("PATH"))
            require(executable, "missing configured compiler: " + name)
            files[executable] = file_record(Path(executable))
    return {"files": files, "environment": selected}


def native_identity(build, files, root):
    stable = {key: build[key] for key in ("schema", "build_mode", "toolchain", "compiler_sha256")}
    links = [row["codex_link_abi"] for row in build["modules"].values()]
    links += [row["fd_link_abi"] for row in build.get("platform_components", {}).values()]
    archives = {}
    for link in links:
        name = link["archive"]
        row = files[str(Path(root) / name)]
        require(Path(name).name == name and name not in archives and
                row["sha256"] == link["archive_sha256"] and
                row["bytes"] == link.get("archive_bytes", row["bytes"]),
                "native build archive identity differs")
        archives[name] = row
    require(archives and set(archives) == {Path(path).name for path in files if path.endswith(".a")},
            "native archive inventory is incomplete or has unexpected files")
    return {**stable, "archives": archives}


def native_snapshot(repo, native):
    if native is None:
        return None
    native = native.resolve(strict=True)
    # Reuse the current source's complete locked archive/link admission.
    sys.path.insert(0, str(repo / "hia/tests"))
    import test_network_host_abi as admission
    checked = {}
    admission.native_inputs(native / "network_host.so", repo / "hia/network_host.hepta",
                            "current-locked", checked)
    require(admission.recheck_inputs(checked), "native inputs changed during admission")
    files = {str(path): file_record(path) for path in sorted(native.rglob("*")) if path.is_file()}
    build = decode((native / "build.json").read_bytes())
    return {"root": str(native), "files": files, "admitted_inputs": checked["inputs"],
            "identity": native_identity(build, files, native)}


def runtime_configuration(repo, env, rustc):
    files, wrappers = {}, {}
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        if env.get(name):
            path = Path(env[name]).resolve(strict=True)
            files[str(path)] = file_record(path)
            wrappers[name] = {"path": str(path), **files[str(path)]}
    identity = {"wrappers": wrappers, "policy": None}
    if env.get("CODEX_HIA_SIMILAR_POLICY_CONFIG"):
        import unified_policy_ci as policy
        path = Path(env["CODEX_HIA_SIMILAR_POLICY_CONFIG"]).resolve(strict=True)
        value, checked = policy.validate_configuration(repo, Path(rustc), path)
        require(env.get("RUSTC_WRAPPER") == str(repo / "hia/similar_policy.py"),
                "policy configuration requires its checked wrapper")
        files[str(path)] = file_record(path)
        stable = {key: item for key, item in value.items() if key not in ("receipt_root", "extra_inputs")}
        extras = []
        for binding in checked["source_inputs"]:
            item = Path(binding["path"])
            row = file_record(item)
            files[str(item)] = row
            if item.parent == path.parent / "policy-profiles" and item.name in policy.PROFILE_CONFIGS:
                require(item.read_text() == policy.PROFILE_CONFIGS[item.name], "policy profile bytes differ")
                extras.append({"generated_profile": item.name, **row})
            elif item.name == "nextest.toml" and not item.is_relative_to(repo):
                import tomllib
                text = item.read_text()
                parsed = tomllib.loads(text)
                store = parsed.pop("store", {})
                source = (repo / "codex-rs/.config/nextest.toml").read_text()
                require(set(store) == {"dir"} and Path(store["dir"]).is_absolute() and
                        not Path(store["dir"]).is_relative_to(repo) and
                        text == "[store]\ndir = " + json.dumps(store["dir"]) + "\n\n" + source,
                        "nextest policy input differs beyond its output store")
                extras.append({"generated_nextest": digest(source.encode())})
            else:
                extras.append({"path": str(item), **row})
        stable["extra_inputs"] = sorted(extras, key=canonical)
        identity["policy"] = stable
    return {"files": files, "identity": identity}


def snapshot(repo, mode, rustc, env, native=None):
    require(mode in ("default", "native") and (mode == "native") == (native is not None),
            "target mode and native input selection differ")
    source = source_snapshot(repo)
    tools, config, selected = toolchain(repo, rustc, env), configuration(repo, env), native_snapshot(repo, native)
    identity = {"source_root": source["root"], "source": source["git"],
                "source_files_sha256": source["files_sha256"], "mode": mode,
                "tools_sha256": digest(canonical(tools)), "configuration_sha256": digest(canonical(config)),
                "native": selected["identity"] if selected else None}
    runtime = runtime_configuration(repo, env, tools["rustc"])
    identity["runtime_configuration_sha256"] = digest(canonical(runtime["identity"]))
    return {"identity": identity, "source": source, "tools": tools, "configuration": config,
            "runtime_configuration": runtime, "native": selected}


def helper_closures(repo):
    """Resolve supported source edges without treating disabled cfg as active."""
    result = {}
    tracked = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "--name-only", "-rz",
                                       "HEAD", "--", "codex-rs"])
    for name in tracked.split(b"\0"):
        if name.endswith(b"/build.rs"):
            owner = os.fsdecode(name)
            if "hia/cargo_build.rs" in (repo / owner).read_text():
                result[owner] = build_cfg.Closure(repo, owner)
    return result


def dep_paths(text, repo):
    line = text.replace("\\\n", "").splitlines()[0]
    require(": " in line, "invalid Cargo build-script dep-info")
    words = re.findall(r"(?:\\.|[^\s\\])+", line.split(": ", 1)[1])
    return {Path(os.path.normpath(repo / "codex-rs" / re.sub(r"\\(.)", r"\1", word)))
            for word in words}


def build_script_inputs(repo, source_root, owner, text, expected, tools, features=None):
    """Admit the Rust closure and only the observed, proven Clippy config pair."""
    require(owner in expected, "unknown compiled HIA build script")
    rust_names = {str(path.relative_to(repo)) for path in expected[owner].paths(features)}
    wanted = {source_root / name for name in rust_names}
    dependencies = dep_paths(text, source_root)
    require(wanted <= dependencies, "HIA build-script dependency closure differs from current source")
    extra = dependencies - wanted
    clippy = None
    names = rust_names
    if extra:
        require(extra == {source_root / name for name in CLIPPY_CONFIGURATION},
                "HIA build-script dependency closure differs from current source")
        observed_env = tuple(line for line in text.splitlines() if line.startswith("# env-dep:CLIPPY_"))
        require(observed_env == CLIPPY_DEP_ENV, "Clippy configuration lacks its actual dep-info provenance")
        require(tools is not None and "rustc" in tools, "Clippy compiler identity is missing")
        compiler = {}
        for name in ("cargo-clippy", "clippy-driver"):
            path = str(Path(tools["rustc"]).with_name(name))
            row = tools.get("files", {}).get(path)
            require(tools.get("tools", {}).get(name) == path and isinstance(row, dict)
                    and type(row.get("bytes")) is int and row["bytes"] > 0
                    and isinstance(row.get("sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                    "Clippy compiler identity is missing or differs")
            compiler[name] = {"path": path, **row}
        tracked = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-z", "HEAD", "--",
                                           *CLIPPY_CONFIGURATION])
        configuration = {}
        for raw_entry in tracked.split(b"\0"):
            if not raw_entry:
                continue
            metadata, raw_name = raw_entry.split(b"\t", 1)
            mode, kind, blob = metadata.decode().split()
            name = os.fsdecode(raw_name)
            path = repo / name
            require(kind == "blob" and mode in ("100644", "100755")
                    and name in CLIPPY_CONFIGURATION and path.is_file() and not path.is_symlink(),
                    "Clippy configuration must be a frozen regular source file")
            data = path.read_bytes()
            require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob
                    and bool(path.stat().st_mode & 0o111) == (mode == "100755"),
                    "frozen Clippy configuration bytes or mode changed")
            configuration[name] = {"mode": mode, "git_blob": blob,
                                   "bytes": len(data), "sha256": digest(data)}
        require(set(configuration) == set(CLIPPY_CONFIGURATION),
                "Clippy configuration must be a frozen source pair")
        clippy = {"dep_info_environment": list(observed_env), "compiler": compiler,
                  "configuration": configuration}
        names = rust_names | set(CLIPPY_CONFIGURATION)
    return {name: file_record(repo / name) for name in sorted(names)}, clippy


def products(repo, target, tools=None):
    """Freeze target bytes and verify each unit's actual configured source closure."""
    repo, target = repo.resolve(strict=True), target.resolve(strict=True)
    files, closures = {}, {}
    expected = helper_closures(repo)
    for path in sorted(target.rglob("*")):
        if path.parent == target and path.name in (ORIGIN, ACTIVE, CACHE):
            continue
        require(not (path.is_symlink() and path.is_dir()), "target directory link is unsupported")
        if not path.is_file():
            require(path.is_dir(), "non-file target product: " + str(path))
            continue
        row = file_record(path)
        if path.is_symlink():
            row["link"] = os.readlink(path)
        row["executable"] = bool(path.stat().st_mode & 0o111)
        files[str(path.relative_to(target))] = row
    for dep_name in sorted(files):
        path = target / dep_name
        if not (path.name.startswith("build_script") and path.suffix == ".d"):
            continue
        dep_text = path.read_text()
        require(len(dep_text.encode()) == files[dep_name]["bytes"]
                and digest(dep_text.encode()) == files[dep_name]["sha256"],
                "build-script dep-info changed during configuration capture")
        dependencies = dep_paths(dep_text, repo)
        owners = [name for name in expected if repo / name in dependencies]
        if not owners:
            require(not any("hia/cargo_build.rs" in str(path) for path in dependencies),
                    "build-script dep-info names another source checkout")
            continue
        require(len(owners) == 1, "HIA build-script dependency closure differs from current source")
        owner = owners[0]
        binary = path.with_suffix("")
        require(binary.is_file() and not binary.is_symlink(), "build-script binary is missing")
        binary_name = str(binary.relative_to(target))
        require(file_record(binary) == {key: files[binary_name][key] for key in ("bytes", "sha256")},
                "build-script executable changed during configuration capture")
        alias = path.parent / "build-script-build"
        require(not alias.exists() or file_record(alias) == file_record(binary),
                "Cargo executed a different build-script binary")
        configuration = None
        if expected[owner].conditional:
            origin_path = target / ORIGIN
            require(origin_path.is_file() and not origin_path.is_symlink(),
                    "conditional build-script configuration requires its target origin")
            origin = decode(origin_path.read_bytes())
            require(origin.get("schema") == SCHEMA and origin.get("target") == str(target)
                    and origin.get("identity", {}).get("source_root") == str(repo),
                    "build-script configuration target origin differs")
            configuration = build_cfg.read_configuration(
                target, dep_name, binary_name, files=files, tools=tools,
                identity=origin["identity"], owner=owner, dep_text=dep_text, source_root=str(repo))
        features = configuration["features"] if configuration is not None else None
        inputs, clippy = build_script_inputs(repo, repo, owner, dep_text, expected, tools, features)
        closures[dep_name] = {
            "owner": owner, "dep_info": dep_text, "inputs": inputs,
            "binary": binary_name, "binary_sha256": files[binary_name]["sha256"]}
        if clippy is not None:
            closures[dep_name]["clippy"] = clippy
        if configuration is not None:
            closures[dep_name]["configuration"] = configuration
    return {"files": files, "hia_build_scripts": closures}


class Lease:
    def __init__(self, repo, target, mode, rustc, env, report, native=None):
        self.repo, self.target = repo.resolve(strict=True), target.resolve()
        self.mode, self.rustc, self.env, self.native = mode, rustc, env.copy(), native
        require(not report.exists(), "target report already exists; select a fresh report path")
        self.report, self.fd = report, None
        require(not self.target.is_relative_to(self.repo) and not self.repo.is_relative_to(self.target),
                "Cargo target must be outside the source checkout")
        require(not report.resolve().is_relative_to(self.target) and not report.resolve().is_relative_to(self.repo),
                "target report must be outside its cache and source checkout")
        self.record = {"schema": SCHEMA, "status": "refused", "target": str(self.target), "mode": mode}

    def save(self):
        self.report.parent.mkdir(parents=True, exist_ok=True)
        atomic(self.report, self.record)

    def acquire(self):
        try:
            self.target.parent.mkdir(parents=True, exist_ok=True)
            self.fd = os.open(self.target.with_name("." + self.target.name + ".hia-lease"),
                              os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            require(stat.S_ISREG(os.fstat(self.fd).st_mode), "target lease is not a regular file")
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.lock_path = self.target.with_name("." + self.target.name + ".hia-lease")
            self.lock_identity = (os.fstat(self.fd).st_dev, os.fstat(self.fd).st_ino)
            self.target.mkdir(exist_ok=True)
            origin, active, cache = (self.target / name for name in (ORIGIN, ACTIVE, CACHE))
            require(not active.exists(), "target has an interrupted or failed qualification claim")
            entries = list(self.target.iterdir())
            require(not entries or origin.is_file(), "unknown nonempty Cargo target has no verified origin")
            self.before = snapshot(self.repo, self.mode, self.rustc, self.env, self.native)
            identity = self.before["identity"]
            self.record.update(inputs=self.before, reused=bool(entries))
            if entries:
                require(not origin.is_symlink() and decode(origin.read_bytes()) ==
                        {"schema": SCHEMA, "target": str(self.target), "identity": identity},
                        "Cargo target source, path, compiler, mode or configuration differs")
                require(cache.is_file() and not cache.is_symlink(),
                        "target origin lacks a completed qualification")
                require(decode(cache.read_bytes()) == products(self.repo, self.target, self.before["tools"]),
                        "Cargo target products changed outside its completed lease")
            else:
                atomic(origin, {"schema": SCHEMA, "target": str(self.target), "identity": identity})
            claim = {"report": str(self.report.resolve()), "identity_sha256": digest(canonical(identity)),
                     "pid": os.getpid()}
            atomic(active, claim)
            self.metadata = {str(path): file_record(path) for path in (origin, active)}
            self.record["origin"] = {
                "sha256": file_record(origin)["sha256"], "observed_empty": not entries,
                "previous_products_sha256": file_record(cache)["sha256"] if entries else None}
            self.record["status"] = "active"
            self.save()
            return {"report": str(self.report), "identity": identity, "reused": bool(entries)}
        except Exception as error:
            self.record["error"] = str(error)
            try:
                self.save()
            finally:
                self.close()
            raise

    def compile_build_script(self, owner, binary, features=()):
        """Run the bound rustc and retain its actual argv and output binding."""
        require(self.fd is not None and self.record["status"] == "active", "target lease is not active")
        require(owner in helper_closures(self.repo), "unknown direct HIA build script")
        binary = Path(binary).resolve()
        require(binary.is_relative_to(self.target) and binary.name.startswith("build_script_build-")
                and not binary.suffix, "direct build-script output escapes its target")
        depinfo = binary.with_suffix(".d")
        receipt = Path(str(binary) + build_cfg.RECEIPT_SUFFIX)
        require(not any(path.exists() or path.is_symlink() for path in (binary, depinfo, receipt)),
                "direct build-script outputs must be fresh")
        binary.parent.mkdir(parents=True, exist_ok=True)
        compiler = build_cfg.compiler_record(self.before["tools"], "rustc")
        require(file_record(Path(compiler["path"])) == {key: compiler[key] for key in ("bytes", "sha256")},
                "direct build-script compiler bytes changed")
        binary_name, dep_name = str(binary.relative_to(self.target)), str(depinfo.relative_to(self.target))
        features = build_cfg.feature_list(sorted(features))
        argv = build_cfg.direct_argv(compiler, str(self.repo), str(self.target), owner, binary_name, features)
        result = subprocess.run(argv, cwd=self.repo / "codex-rs", env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        require(result.returncode == 0, "direct build-script compilation failed: " + result.stderr.decode(errors="replace"))
        require(binary.is_file() and not binary.is_symlink() and depinfo.is_file() and not depinfo.is_symlink(),
                "direct compiler did not produce regular build-script artifacts")
        require(file_record(Path(compiler["path"])) == {key: compiler[key] for key in ("bytes", "sha256")},
                "direct build-script compiler bytes changed")
        bound = {"schema": build_cfg.RECEIPT_SCHEMA, "owner": owner, "source_root": str(self.repo),
                 "target": str(self.target), "cwd": str(self.repo / "codex-rs"), "argv": argv, "returncode": 0,
                 "compiler": compiler, "identity_sha256": digest(canonical(self.before["identity"])),
                 "dep_info": dep_name, "dep_info_sha256": file_record(depinfo)["sha256"],
                 "binary": binary_name, "binary_sha256": file_record(binary)["sha256"]}
        atomic(receipt, bound)
        return result

    def finish(self, successful):
        try:
            require(self.fd is not None and self.record["status"] == "active", "target lease is not active")
            require((self.lock_path.stat().st_dev, self.lock_path.stat().st_ino) == self.lock_identity,
                    "exclusive target lease file was replaced")
            require(snapshot(self.repo, self.mode, self.rustc, self.env, self.native) == self.before,
                    "target compilation inputs changed while the lease was held")
            require(all(file_record(Path(path)) == row for path, row in self.metadata.items()),
                    "target origin or active claim changed")
            require(successful, "failed command leaves the target claim unqualified")
            frozen = products(self.repo, self.target, self.before["tools"])
            require(products(self.repo, self.target, self.before["tools"]) == frozen,
                    "target products changed during final recheck")
            atomic(self.target / CACHE, frozen)
            self.record.update(status="passed", inputs_unchanged=True, products=frozen)
            self.save()
            (self.target / ACTIVE).unlink()
            return {"report": str(self.report), "sha256": file_record(self.report)["sha256"],
                    "identity": self.before["identity"], "products_sha256": digest(canonical(frozen))}
        except Exception as error:
            self.record.update(status="failed", error=str(error))
            self.save()
            raise

    def abort(self, reason):
        try:
            if self.record["status"] == "active":
                self.record.update(status="failed", error=reason)
                self.save()
        finally:
            self.close()

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def replay(repo, report, source, mode, target, source_root, rust, native_build=None):
    record = decode(report.read_bytes())
    require(record.get("schema") == SCHEMA and record.get("status") == "passed" and
            record.get("inputs_unchanged") is True, "target provenance did not complete")
    before = record["inputs"]
    identity = before["identity"]
    origin = record["origin"]
    require(type(record.get("reused")) is bool and
            origin["observed_empty"] is (not record["reused"]) and
            origin["sha256"] == digest(canonical({"schema": SCHEMA, "target": target,
                                                   "identity": identity}) + b"\n") and
            (bool(re.fullmatch(r"[0-9a-f]{64}", origin["previous_products_sha256"] or "")) ==
             record["reused"]), "target initial-origin evidence differs")
    current = source_files(repo.resolve(strict=True))
    require(record["target"] == target and Path(target).is_absolute() and record["mode"] == mode and
            identity["source_root"] == source_root and Path(source_root).is_absolute() and
            before["source"]["root"] == source_root, "target provenance path or mode differs")
    require(identity["source"] == source == before["source"]["git"] and
            current == before["source"]["files"] and
            identity["source_files_sha256"] == before["source"]["files_sha256"] == digest(canonical(current)),
            "target provenance source bytes differ")
    require(identity["mode"] == mode and
            identity["tools_sha256"] == digest(canonical(before["tools"])) and
            identity["configuration_sha256"] == digest(canonical(before["configuration"])) and
            identity["runtime_configuration_sha256"] ==
            digest(canonical(before["runtime_configuration"]["identity"])),
            "target compiler or configuration proof differs")
    tools = before["tools"]
    require(tools["version"] == rust["version"] and
            tools["files"][tools["rustc"]]["sha256"] == rust["sha256"],
            "target compiler differs from the executed compiler")
    selected = before["native"]
    require((mode == "native") == (selected is not None) and
            identity["native"] == (selected["identity"] if selected else None),
            "default sandbox evidence cannot admit native compilation")
    if selected:
        require(native_build is not None, "native target has no transported build evidence")
        require(file_record(native_build) == selected["files"][str(Path(selected["root"]) / "build.json")],
                "target native build bytes differ from matrix build")
        require(native_identity(decode(native_build.read_bytes()), selected["files"], selected["root"]) ==
                selected["identity"], "target native archive identity differs from matrix build")
    frozen = record["products"]
    expected = helper_closures(repo)
    for dep_name, item in frozen["hia_build_scripts"].items():
        require(item["owner"] in expected, "unknown compiled HIA build script")
        configuration = item.get("configuration")
        if expected[item["owner"]].conditional:
            configuration = build_cfg.replay_configuration(
                configuration, files=frozen["files"], tools=tools, identity=identity,
                owner=item["owner"], dep_name=dep_name, dep_text=item["dep_info"],
                binary=item["binary"], source_root=source_root, target=target)
        else:
            require(configuration is None, "unexpected configuration evidence for an unconditional helper closure")
        features = configuration["features"] if configuration is not None else None
        wanted, clippy = build_script_inputs(repo, Path(source_root), item["owner"],
                                             item["dep_info"], expected, tools, features)
        require(item["inputs"] == wanted and item.get("clippy") == clippy,
                "compiled HIA helper source closure differs")
        require(frozen["files"][item["binary"]]["sha256"] == item["binary_sha256"],
                "compiled HIA build-script artifact differs")
        require(digest(item["dep_info"].encode()) == frozen["files"][dep_name]["sha256"],
                "compiled HIA dep-info bytes differ")
    return {"report": str(report), "sha256": file_record(report)["sha256"],
            "identity": identity, "products_sha256": digest(canonical(frozen))}


def clean_environment(env):
    result = env.copy()
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                 "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CODEX_HIA_SIMILAR_POLICY_CONFIG",
                  "CODEX_HIA_NATIVE_LIB_DIR", "LD_PRELOAD", "CARGO_TARGET_DIR", "RUSTC", "CARGO_BUILD_RUSTC"):
        result.pop(name, None)
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    require(command, "a real Cargo consumer command is required")
    env = clean_environment(os.environ)
    lease = Lease(args.repo, args.target, "default", args.rustc, env, args.report)
    try:
        lease.acquire()
        env["CARGO_TARGET_DIR"] = str(lease.target)
        env["RUSTC"] = lease.before["tools"]["rustc"]
        result = subprocess.run(command, cwd=lease.repo, env=env)
        lease.finish(result.returncode == 0)
        return result.returncode
    finally:
        lease.abort("consumer wrapper did not complete")


if __name__ == "__main__":
    raise SystemExit(main())
