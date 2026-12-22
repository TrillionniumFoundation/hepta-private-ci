def dependency_environment():
    environment = compiler_environment()
    environment.update(CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="1",
        CARGO_TARGET_DIR=str(ROOT / "cargo-target"), CARGO_TERM_COLOR="never",
        CARGO_TERM_PROGRESS_WHEN="never", RUSTC=str(RUST_BIN / "rustc"),
        RUSTDOC=str(RUST_BIN / "rustdoc"),
        RUSTC_WRAPPER=str(ROOT / "CARGO_RUSTC_WRAPPER.py"), RUSTC_WORKSPACE_WRAPPER="",
        CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_DEV_INCREMENTAL="false",
        CARGO_PROFILE_DEV_CODEGEN_UNITS="1",
        CARGO_ENCODED_RUSTFLAGS="\x1f".join(["-C", "debuginfo=0", "-C", "opt-level=0",
            "-C", "codegen-units=1", "-C", "linker=/usr/bin/cc",
            "-C", "link-arg=-Wl,--threads=1"]))
    return environment

def dependency_source_state():
    return [{"path": row["path"], **verify(ROOT / "dependency_workspace" / row["path"], row)}
            for row in cfg["dependency_sources"] + [cfg["dependency_workspace_manifest"]]]

def verify_registry_archive(package, allowed):
    import io, tarfile
    remaining()
    home = Path("/home/qian-qi/.cargo")
    registry = home / "registry"
    manifest = Path(package["manifest_path"])
    source = manifest.parent
    need(source.name == package["name"] + "-" + package["version"] and
         source.parent.parent == registry / "src" and
         source.resolve() == source and manifest.resolve() == manifest,
         "ordinary original Cargo registry source, not a substitute")
    archive = registry / "cache" / source.parent.name / (source.name + ".crate")
    raw = read_regular(archive, SPOOL_LIMIT)
    need(pin(raw)["sha256"] == allowed["checksum"], "original Cargo.lock release archive checksum")
    all_members, records, total = set(), [], 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for index, member in enumerate(tar):
            remaining()
            need(index < 4096 and not member.issym() and not member.islnk(),
                 "bounded ordinary original release members")
            parts = Path(member.name).parts
            need(parts and parts[0] == source.name and not Path(member.name).is_absolute()
                 and ".." not in parts and "\\" not in member.name,
                 "release member remains in its own source package")
            relative = Path(*parts[1:])
            if member.isdir():
                continue
            need(member.isfile() and relative.parts and relative.as_posix() not in all_members,
                 "unique ordinary release source file")
            all_members.add(relative.as_posix())
            need(0 <= member.size <= MAX_FILE, "bounded release source member")
            total += member.size
            need(total <= 32 * 1024 * 1024, "bounded expanded release source")
            stream = tar.extractfile(member)
            need(stream is not None, "actual release source stream")
            with stream:
                body = stream.read(MAX_FILE + 1)
            need(len(body) == member.size, "whole release source member")
            path = source / relative
            need(path.resolve().is_relative_to(source), "source cache file cannot escape package")
            actual = file_pin(path, MAX_FILE)
            need(actual == pin(body), "existing compiled dependency source equals original release")
            records.append({"relative": relative.as_posix(), **actual})
    actual_files = set()
    for index, path in enumerate(source.rglob("*")):
        remaining()
        need(index < 8192 and not path.is_symlink(), "bounded ordinary dependency source inventory")
        if path.is_file():
            actual_files.add(path.relative_to(source).as_posix())
    need(actual_files - all_members <= {".cargo-checksum.json", ".cargo-ok"},
         "no extra compiled source or build script in dependency cache")
    return {"name": package["name"], "version": package["version"], "source": package["source"],
            "archive_path": str(archive), "archive": pin(raw), "source_root": str(source),
            "source_files": records, "source_total_bytes": total,
            "no_fetch_or_install": True}

def prepare_actual_dependencies():
    import tomllib
    workspace = ROOT / "dependency_workspace" / "codex-rs"
    cargo = str(RUST_BIN / "cargo")
    result["cargo_tool_before"] = tool_state(cargo)
    need(result["cargo_tool_before"]["resolved"] == cargo, "direct installed Cargo, no rustup shim")
    rc, out, err = capture("cargo_version", [cargo, "--version"], ROOT, 10)
    need(rc == 0 and out.startswith(b"cargo 1.96.0 "), "actual existing Cargo release")
    wrapper_row = cfg["cargo_rustc_wrapper"]
    need(wrapper_row["path"] == "CARGO_RUSTC_WRAPPER.py" and
         pin(wrapper_row["content"].encode()) == expected(wrapper_row), "fixed forwarding source")
    wrapper = ROOT / wrapper_row["path"]
    write_new(wrapper, wrapper_row["content"].encode())
    os.chmod(wrapper, 0o700)
    verify(wrapper, wrapper_row)
    result["cargo_rustc_wrapper_before"] = tool_state(str(wrapper))
    need(result["cargo_rustc_wrapper_before"]["mode"] == 0o700 and
         result["cargo_rustc_wrapper_before"]["uid"] == os.getuid(),
         "private executable forwarding wrapper")
    write_new(ROOT / "CARGO_RUSTC_EXEC.jsonl", b"")
    environment = dependency_environment()
    result["dependency_stage"] = "OFFLINE_METADATA"
    argv = [cargo, "metadata", "--offline", "--format-version", "1",
            "--filter-platform", "x86_64-unknown-linux-gnu",
            "--manifest-path", str(workspace / "Cargo.toml")]
    rc, out, err = capture("cargo_offline_metadata", argv, workspace, 30, environment)
    need(rc == 0, "DEPENDENCY_OFFLINE_METADATA_FAILED; not a semantic test failure")
    metadata = json.loads(out)
    need(metadata["version"] == 1 and type(metadata["packages"]) is list and
         2 <= len(metadata["packages"]) <= 64, "complete bounded real dependency metadata")
    allowed = {(p["name"], p["version"]): p for p in cfg["dependency_allowed_packages"]}
    need(len(allowed) == len(cfg["dependency_allowed_packages"]), "unique original dependency versions")
    packages = {p["id"]: p for p in metadata["packages"]}
    need(len(packages) == len(metadata["packages"]) and
         {packages[p]["name"] for p in metadata["workspace_members"]} ==
         {"codex-hepta-types", "codex-hepta-plasticity"}, "exact two actual workspace members")
    need(metadata["resolve"] is not None and
         {n["id"] for n in metadata["resolve"]["nodes"]} <= set(packages),
         "actual complete resolved dependency graph")
    local = {}
    registry_receipts = []
    for package in metadata["packages"]:
        key = (package["name"], package["version"])
        need(key in allowed and package["source"] == allowed[key]["source"],
             "resolved dependency has original name/version/source")
        if package["source"] is None:
            need(package["name"] in ("codex-hepta-types", "codex-hepta-plasticity"),
                 "no substitute local dependency")
            directory = "hepta-types" if package["name"] == "codex-hepta-types" else "hepta-plasticity"
            need(Path(package["manifest_path"]) == workspace / directory / "Cargo.toml",
                 "actual immutable local crate manifest")
            local[package["name"]] = package["id"]
        else:
            need(package["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                 and re.fullmatch(r"[0-9a-f]{64}", allowed[key]["checksum"]) is not None,
                 "original registry release identity")
            registry_receipts.append(verify_registry_archive(package, allowed[key]))
    need(set(local) == {"codex-hepta-types", "codex-hepta-plasticity"},
         "both real production crates resolved")
    lock_raw = read_regular(workspace / "Cargo.lock")
    lock = tomllib.loads(lock_raw.decode("utf-8"))
    need(lock["version"] == 4 and 2 <= len(lock["package"]) <= len(allowed),
         "bounded original lock projection")
    for package in lock["package"]:
        key = (package["name"], package["version"])
        need(key in allowed and package.get("source") == allowed[key]["source"] and
             package.get("checksum") == allowed[key]["checksum"],
             "offline lock pruning never substitutes versions or release checksums")
    need(dependency_source_state() == result["dependency_sources_before"],
         "offline metadata did not modify original crate sources or manifests")
    record = {"schema": "hepta.parameter-bounds.real-offline-dependencies.v1",
        "metadata": pin(out), "resolved_lock": pin(lock_raw), "local_crate_ids": local,
        "registry_releases": registry_receipts, "registry_release_count": len(registry_receipts),
        "archive_sha_matches_original_lock": True, "source_bytes_match_original_archives": True,
        "source_cache_extra_code_rejected": True, "dependency_install_or_fetch_requested": False,
        "scope": "Actual offline Cargo resolution plus whole release archive and expanded source checks; no test passed by this preflight."}
    result["dependency_receipt"] = write_new(ROOT / "DEPENDENCIES.RESULT.json", canonical(record))
    write_new(ROOT / "DEPENDENCIES.RESOLVED.lock", lock_raw)
    result["dependency_stage"] = "OFFLINE_LOCKED_REAL_LIBRARY_BUILD"
    argv = [cargo, "build", "--offline", "--locked", "--jobs", "1", "--lib",
            "-p", "codex-hepta-plasticity", "--target", "x86_64-unknown-linux-gnu",
            "--message-format=json", "--manifest-path", str(workspace / "Cargo.toml")]
    rc, out, err = capture("cargo_actual_library_build", argv, workspace, 30, environment)
    forwarding_raw = read_regular(ROOT / "CARGO_RUSTC_EXEC.jsonl", LOG_LIMIT)
    result["cargo_rustc_forward_trace"] = pin(forwarding_raw)
    forwards = [json.loads(line) for line in forwarding_raw.splitlines() if line]
    result["cargo_rustc_forwards"] = forwards
    need(rc == 0, "REAL_DEPENDENCY_LIBRARY_BUILD_FAILED; not a semantic test failure")
    need(1 <= len(forwards) <= 64, "bounded actual compiler forwarding records")
    for row in forwards:
        need(type(row) is dict and set(row) == {"schema", "compiler", "cwd", "arguments", "host", "rlimit_as_bytes"}
             and row["schema"] == "hepta.parameter-bounds.cargo-rustc-forward.v2"
             and row["compiler"] == str(RUST_BIN / "rustc") and type(row["host"]) is bool
             and type(row["cwd"]) is str and Path(row["cwd"]).is_absolute(),
             "actual fixed compiler forwarding record")
        actual_as = row["rlimit_as_bytes"]
        need(type(actual_as) is list and len(actual_as) == 2 and
             all(type(x) is int for x in actual_as) and
             0 < actual_as[0] <= actual_as[1] <= cfg["limits"]["child_address_space_bytes"],
             "actual pre-exec address-space limits, possibly stricter inherited caps")
        arguments = row["arguments"]
        need(type(arguments) is list and 1 <= len(arguments) <= 260 and
             all(type(x) is str for x in arguments) and
             sum(len(x.encode()) for x in arguments) <= 65664, "bounded full actual compiler argv")
        options = []
        for index, argument in enumerate(arguments):
            if argument == "-C":
                need(index + 1 < len(arguments), "whole actual codegen pair")
                options.append(arguments[index + 1])
            elif argument.startswith("-C") and len(argument) > 2:
                options.append(argument[2:])
        need("linker=/usr/bin/cc" in options and "link-arg=-Wl,--threads=1" in options
             and all(not x.startswith("linker=") or x == "linker=/usr/bin/cc" for x in options)
             and all("--threads=" not in x or x == "link-arg=-Wl,--threads=1" for x in options)
             and row["host"] == (not any(x == "--target" or x.startswith("--target=")
                                        for x in arguments)), "host and target fixed linker arguments")
    messages = [json.loads(line) for line in out.splitlines() if line.strip()]
    finished = [m for m in messages if m.get("reason") == "build-finished"]
    need(len(finished) == 1 and finished[0]["success"] is True, "actual complete Cargo build")
    host_script = next(p for p in metadata["packages"] if p["name"] == "generic-array")
    host_sources = {t["src_path"] for t in host_script["targets"] if t["kind"] == ["custom-build"]}
    def forwarded_source(row, source):
        return any(str((Path(row["cwd"]) / argument).resolve()) == source
                   for argument in row["arguments"] if argument.endswith(".rs"))
    need(host_sources and any(row["host"] and any(forwarded_source(row, source)
         for source in host_sources) for row in forwards),
         "actual generic-array host build script receives the fixed linker flags")
    libraries, artifacts = {}, {}
    for message in messages:
        if message.get("reason") != "compiler-artifact":
            continue
        need(message["package_id"] in packages, "built artifact belongs to admitted real dependency")
        need(any(forwarded_source(row, message["target"]["src_path"]) for row in forwards),
             "each qualified actual compiler artifact has its whole forwarding record")
        for filename in message["filenames"]:
            path = Path(filename)
            need(path.is_absolute() and path.resolve() == path and
                 path.is_relative_to(ROOT / "cargo-target"), "owned real compiler artifact")
            artifacts[str(path)] = {"path": str(path.relative_to(ROOT)), **file_pin(path, SPOOL_LIMIT)}
        if message["package_id"] in local.values() and message["target"]["kind"] == ["lib"]:
            name = message["target"]["name"]
            candidates = [Path(p) for p in message["filenames"] if p.endswith(".rlib")]
            need(name not in libraries and len(candidates) == 1 and message["profile"]["test"] is False,
                 "one actual production rlib per local crate")
            libraries[name] = candidates[0]
    need(set(libraries) == {"codex_hepta_types", "codex_hepta_plasticity"},
         "actual linked production libraries, no type or authorization stubs")
    need(len(artifacts) <= 64 and sum(x["bytes"] for x in artifacts.values()) <= 64 * 1024 * 1024,
         "bounded complete compiler artifacts")
    need(read_regular(workspace / "Cargo.lock") == lock_raw and
         dependency_source_state() == result["dependency_sources_before"],
         "locked build preserves whole actual source and resolved lock")
    for receipt in registry_receipts:
        need(file_pin(Path(receipt["archive_path"]), SPOOL_LIMIT) == receipt["archive"],
             "release archive unchanged by build")
        for file in receipt["source_files"]:
            need(file_pin(Path(receipt["source_root"]) / file["relative"], MAX_FILE) == expected(file),
                 "whole external dependency source unchanged by build")
    search_directories = sorted({str(Path(path).parent) for path in artifacts if path.endswith(".rlib")})
    need(1 <= len(search_directories) <= 64 and
         {str(path.parent) for path in libraries.values()} <= set(search_directories),
         "finite search directories derived only from admitted real rlibs")
    result["dependency_search_directories"] = search_directories
    result["dependency_artifacts"] = list(artifacts.values())
    result["real_libraries"] = {name: {"path": str(path.relative_to(ROOT)),
        **file_pin(path, SPOOL_LIMIT)} for name, path in libraries.items()}
    verify(wrapper, wrapper_row)
    result["cargo_rustc_wrapper_after_build"] = tool_state(str(wrapper))
    need(result["cargo_rustc_wrapper_after_build"] == result["cargo_rustc_wrapper_before"],
         "whole wrapper unchanged by actual Cargo build")
    result["dependency_stage"] = "REAL_LIBRARIES_QUALIFIED"
    return libraries
