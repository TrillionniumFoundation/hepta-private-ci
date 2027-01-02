// Admission of repository-owned HIA shared output and its whole-operation custody.
// This binds actual captured bytes, not authenticity against an owner of all inputs.
const HIA_SHARED_MODE: &str = "native-hia-elf-shared-stream-v1";
const HIA_SHARED_ORIGIN: &str = "0856c86d470a65c2d9fbff7b8f2900f0fd134978";

struct HiaSharedContext {
    directory: std::path::PathBuf,
    backend: String,
    selection: String,
    kernel_digest: String,
    image_digest: String,
}

struct HiaSharedArtifacts<'a> {
    named: &'a [u8],
    archive: &'a [u8],
    symbol: &'a str,
}

struct HiaSharedStreamArtifact<'a> {
    bytes: &'a [u8],
    digest: &'a str,
}

fn hia_shared_uint(text: &str, key: &str) -> usize {
    let raw = hia_json_field(text, key);
    assert!(
        !raw.is_empty() && raw.bytes().all(|b| b.is_ascii_digit()),
        "shared integer {key}"
    );
    assert!(
        raw == "0" || !raw.starts_with('0'),
        "shared canonical integer"
    );
    raw.parse()
        .unwrap_or_else(|_| panic!("shared integer overflow"))
}

fn hia_shared_seconds(text: &str, key: &str, maximum: f64) -> f64 {
    let value: f64 = hia_json_field(text, key)
        .parse()
        .unwrap_or_else(|_| panic!("shared duration"));
    assert!(
        value.is_finite() && value >= 0.0 && value <= maximum,
        "shared duration budget {key}"
    );
    value
}

fn hia_shared_fields(text: &str) -> usize {
    text.lines().filter(|line| line.starts_with("  \"")).count()
}

fn hia_shared_compact(text: &str) -> String {
    let mut result = String::new();
    let (mut quoted, mut escaped) = (false, false);
    for byte in text.bytes() {
        assert!(byte.is_ascii(), "shared JSON ASCII");
        if quoted {
            assert!(byte >= b' ', "shared JSON string control");
            result.push(char::from(byte));
            if escaped {
                escaped = false;
            } else if byte == b'\\' {
                escaped = true;
            } else if byte == b'"' {
                quoted = false;
            }
        } else if !byte.is_ascii_whitespace() {
            result.push(char::from(byte));
            if byte == b'"' {
                quoted = true;
            }
        }
    }
    assert!(!quoted && !escaped, "shared JSON unterminated string");
    result
}

fn hia_shared_nested(text: &str, key: &str, open: &str, close: &str) -> String {
    hia_archive_expect(text, key, open);
    let lines: Vec<_> = text.lines().collect();
    let prefix = format!("  \"{key}\": {open}");
    let start = lines
        .iter()
        .position(|line| *line == prefix)
        .unwrap_or_else(|| panic!("shared nested prefix"));
    let end = (start + 1..lines.len())
        .find(|i| lines[*i] == format!("  {close}") || lines[*i] == format!("  {close},"))
        .unwrap_or_else(|| panic!("shared nested extent"));
    let body = lines[start + 1..end]
        .iter()
        .map(|line| {
            line.strip_prefix("  ")
                .unwrap_or_else(|| panic!("shared nested indentation"))
        })
        .collect::<Vec<_>>()
        .join("\n");
    format!("{open}\n{body}\n{close}\n")
}

fn hia_shared_chunks(text: &str) -> Vec<String> {
    let nested = hia_shared_nested(text, "chunks", "[", "]");
    let lines: Vec<_> = nested.lines().collect();
    let mut cursor = 1;
    let mut chunks = Vec::new();
    while cursor + 1 < lines.len() {
        assert_eq!(lines[cursor], "  {", "shared chunk object");
        cursor += 1;
        let start = cursor;
        while cursor < lines.len() && !matches!(lines[cursor], "  }" | "  },") {
            cursor += 1;
        }
        assert!(cursor < lines.len(), "shared chunk close");
        let body = lines[start..cursor]
            .iter()
            .map(|line| {
                line.strip_prefix("  ")
                    .unwrap_or_else(|| panic!("shared chunk indentation"))
            })
            .collect::<Vec<_>>()
            .join("\n");
        chunks.push(format!("{{\n{body}\n}}\n"));
        assert_eq!(
            hia_shared_fields(
                chunks
                    .last()
                    .unwrap_or_else(|| panic!("shared chunk present"))
            ),
            9,
            "shared chunk fields"
        );
        let last = lines[cursor] == "  }";
        cursor += 1;
        assert_eq!(last, cursor + 1 == lines.len(), "shared chunk delimiter");
    }
    assert_eq!(cursor + 1, lines.len(), "shared chunk trailing content");
    assert!((1..=2).contains(&chunks.len()), "shared chunk count");
    chunks
}

fn hia_shared_path(text: &str, key: &str, suffix: &str) {
    let value = hia_json_field(text, key);
    assert!(
        value.starts_with("\"/") && value.ends_with(&format!("{suffix}\"")),
        "shared request path {key}"
    );
    let mut escaped = false;
    for byte in &value.as_bytes()[1..value.len() - 1] {
        if escaped {
            escaped = false;
        } else if *byte == b'\\' {
            escaped = true;
        } else {
            assert_ne!(*byte, b'"', "shared request path quote");
        }
    }
    assert!(!escaped, "shared request path trailing escape");
}

fn hia_shared_context(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
) -> Option<HiaSharedContext> {
    for (key, file) in [
        ("shared_driver_sha256", "native_elf_shared_backend.py"),
        ("shared_cargo_helper_sha256", "cargo_native_elf_shared.rs"),
        ("shared_fd_driver_sha256", "native_elf_shared_fd.py"),
        (
            "shared_fd_cargo_helper_sha256",
            "cargo_native_elf_shared_fd.rs",
        ),
    ] {
        hia_checked(&root.join(file), &hia_json_hash(report, key));
    }
    if link.schema != "codex.hia.native-build.v6" {
        hia_archive_expect(report, "shared_linking", "\"gnu-ld-shared\"");
        assert!(
            !report
                .lines()
                .any(|line| line.starts_with("  \"native_elf_shared_receipt_sha256\":")),
            "legacy shared linking claims native evidence"
        );
        return None;
    }
    hia_archive_expect(report, "schema", "\"codex.hia.native-build.v6\"");
    hia_archive_expect(report, "shared_linking", &format!("\"{HIA_SHARED_MODE}\""));
    let directory = dir.join("native-elf-shared");
    let digest = link.value("shared_backend_receipt_sha256");
    assert_eq!(
        hia_json_hash(report, "native_elf_shared_receipt_sha256"),
        digest
    );
    let backend = hia_archive_json(&directory.join("backend.json"), digest);
    for (key, value) in [
        ("schema", "\"codex.hia.native-elf-shared-backend.v1\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-shared-stream-v1\""),
        ("source_repository", "\"hepta-private-ci\""),
        ("inputs_unchanged", "true"),
        ("runtime_python", "true"),
        ("runtime_ld", "false"),
        ("whole_native_delivery_qualified", "false"),
        ("budget_cpu_seconds", "10"),
        ("budget_wall_seconds", "20"),
        ("budget_address_bytes", "268435456"),
        ("budget_stack_bytes", "8388608"),
        ("budget_file_bytes", "16777216"),
        ("budget_descriptors", "32"),
        ("budget_core_bytes", "0"),
        ("budget_core_dumpable", "false"),
        ("budget_input_buffer_bytes", "1048576"),
        ("budget_output_buffer_bytes", "1048576"),
        ("budget_workspace_buffer_bytes", "1048576"),
        ("budget_source_artifact_bytes", "1049600"),
        ("budget_source_tail_bytes", "1024"),
        ("budget_total_artifact_derived_upper_bound", "2097152"),
        ("budget_symbol_name_bytes", "255"),
        ("budget_per_segment_reset", "false"),
        (
            "operation_budget_scope",
            "\"one child CPU limit and one cumulative invocation wall deadline for all windows\"",
        ),
    ] {
        hia_archive_expect(&backend, key, value);
    }
    hia_archive_expect(
        &backend,
        "revision",
        &format!("\"{}\"", link.value("revision")),
    );
    hia_archive_expect(
        &backend,
        "source_origin_commit",
        &format!("\"{HIA_SHARED_ORIGIN}\""),
    );
    assert_eq!(
        hia_json_hash(&backend, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    for (key, file) in [
        ("shared_driver_sha256", "native_elf_shared_backend.py"),
        ("shared_cargo_helper_sha256", "cargo_native_elf_shared.rs"),
        ("shared_fd_driver_sha256", "native_elf_shared_fd.py"),
        (
            "shared_fd_cargo_helper_sha256",
            "cargo_native_elf_shared_fd.rs",
        ),
        (
            "shared_selection_sha256",
            "native_elf_shared.selection.json",
        ),
        (
            "shared_source_sha256",
            "experimental/native_elf_shared_stream/link_shared_stream.hepta",
        ),
        (
            "shared_contract_sha256",
            "experimental/native_elf_shared_stream/contract.json",
        ),
        (
            "shared_observer_sha256",
            "experimental/native_elf_shared_stream/child.py",
        ),
        (
            "shared_observer_driver_sha256",
            "experimental/native_elf_shared_stream/execute.py",
        ),
    ] {
        hia_checked(&root.join(file), &hia_json_hash(&backend, key));
    }
    let canonical = hia_checked(
        &root.join("native_elf_shared.selection.json"),
        &hia_json_hash(&backend, "shared_selection_sha256"),
    );
    let selected = hia_checked(
        &directory.join("selection.json"),
        &hia_json_hash(&backend, "selection_sha256"),
    );
    assert_eq!(
        selected, canonical,
        "shared selection differs from canonical source"
    );
    let selection = String::from_utf8(selected).unwrap_or_else(|_| panic!("shared selection UTF8"));
    assert_eq!(hia_shared_fields(&selection), 14, "shared selection fields");
    for (key, value) in [
        ("schema", "\"codex.hia.native-elf-shared-selection.v1\""),
        ("backend", "\"native-hia-elf-shared-stream-v1\""),
        ("source_repository", "\"hepta-private-ci\""),
    ] {
        hia_archive_expect(&selection, key, value);
    }
    hia_archive_expect(
        &selection,
        "revision",
        &format!("\"{}\"", link.value("revision")),
    );
    hia_archive_expect(
        &selection,
        "source_origin_commit",
        &format!("\"{HIA_SHARED_ORIGIN}\""),
    );
    assert_eq!(
        hia_json_hash(&selection, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    for (key, field) in [
        ("source_sha256", "shared_source_sha256"),
        ("contract_sha256", "shared_contract_sha256"),
        ("observer_sha256", "shared_observer_sha256"),
        ("observer_driver_sha256", "shared_observer_driver_sha256"),
    ] {
        assert_eq!(
            hia_json_hash(&selection, key),
            hia_json_hash(&backend, field)
        );
    }
    for (key, file) in [
        ("observer_sha256", "observer.py"),
        ("observer_driver_sha256", "observer-driver.py"),
        ("compiler_observer_sha256", "compiler-observer.py"),
        (
            "compiler_observer_driver_sha256",
            "compiler-observer-driver.py",
        ),
    ] {
        hia_checked(&directory.join(file), &hia_json_hash(&selection, key));
    }
    for key in [
        "compiler_observer_sha256",
        "compiler_observer_driver_sha256",
    ] {
        assert_eq!(hia_json_hash(&selection, key), hia_json_hash(&backend, key));
    }
    let kernel_digest = hia_json_hash(&backend, "kernel_receipt_sha256");
    let kernel = hia_archive_json(&directory.join("kernel.json"), &kernel_digest);
    for (key, value) in [
        ("schema", "\"codex.hia.native-elf-shared-kernel.v1\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-shared-stream-v1\""),
        ("source_repository", "\"hepta-private-ci\""),
        ("entry_profile", "\"borrowed-buffers-u32-v1\""),
        ("auxiliary", "\"native_elf_shared_kernel\""),
        ("source_unchanged", "true"),
        ("ld_invoked", "false"),
        ("whole_native_delivery_qualified", "false"),
        (
            "image_custody",
            "\"Python copies .text from the admitted selected native object without changing bytes\"",
        ),
    ] {
        hia_archive_expect(&kernel, key, value);
    }
    hia_archive_expect(
        &kernel,
        "source_origin_commit",
        &format!("\"{HIA_SHARED_ORIGIN}\""),
    );
    hia_archive_expect(&kernel, "compile_mode", &format!("\"{}\"", link.mode));
    assert_eq!(
        hia_json_hash(&kernel, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    assert_eq!(
        hia_json_hash(&kernel, "source_sha256"),
        hia_json_hash(&selection, "source_sha256")
    );
    let object_digest = hia_json_hash(&selection, "kernel_object_sha256");
    let image_digest = hia_json_hash(&selection, "kernel_image_sha256");
    assert_eq!(
        hia_json_hash(&backend, "kernel_object_sha256"),
        object_digest
    );
    assert_eq!(hia_json_hash(&backend, "kernel_image_sha256"), image_digest);
    assert_eq!(hia_json_hash(&kernel, "object_sha256"), object_digest);
    assert_eq!(hia_json_hash(&kernel, "image_sha256"), image_digest);
    let object = hia_checked(&dir.join("native_elf_shared_kernel.o"), &object_digest);
    let image = hia_checked(&directory.join("kernel.image.bin"), &image_digest);
    assert_eq!(
        hia_object_text(&object, "f0"),
        image,
        "shared image differs from admitted object text"
    );
    hia_archive_expect(&kernel, "object_bytes", &object.len().to_string());
    hia_archive_expect(&kernel, "image_bytes", &image.len().to_string());

    let source = hia_checked(
        &root.join("experimental/native_elf_shared_stream/link_shared_stream.hepta"),
        &hia_json_hash(&selection, "source_sha256"),
    );
    let prefix = b"hia-asm.v1 hepta.hia.program.v8 codex_native_elf_shared_stream\n";
    let body = source
        .strip_prefix(prefix)
        .unwrap_or_else(|| panic!("shared HIA source header"));
    let mut prepared = b"hia-asm.v1 hepta.hia.program.v8 selfhost_elf\n".to_vec();
    prepared.extend_from_slice(body);
    let prepared_digest = hia_sha256(&prepared);
    assert_eq!(
        hia_json_hash(&kernel, "prepared_source_sha256"),
        prepared_digest
    );
    assert_eq!(
        hia_checked(
            &dir.join("native_elf_shared_kernel.input.bin"),
            &prepared_digest
        ),
        prepared
    );
    let compilation = hia_archive_json(
        &directory.join("kernel-compilation.json"),
        &hia_json_hash(&kernel, "compilation_sha256"),
    );
    hia_archive_expect(&compilation, "case", "\"native_elf_shared_kernel\"");
    hia_archive_expect(&compilation, "source_unchanged", "true");
    hia_archive_expect(&compilation, "input_bytes", &prepared.len().to_string());
    assert_eq!(hia_json_hash(&compilation, "input_sha256"), prepared_digest);
    assert_eq!(
        hia_json_hash(&compilation, "produced_sha256"),
        object_digest
    );
    hia_archive_expect(&compilation, "produced_bytes", &object.len().to_string());
    if link.mode == HIA_PRODUCER_MODE {
        hia_archive_expect(
            &compilation,
            "schema",
            "\"codex.hia.native-source-compilation.v1\"",
        );
        hia_archive_expect(&compilation, "status", "\"produced\"");
        hia_archive_expect(&compilation, "transport", "\"sealed-native-source-cli\"");
        assert_eq!(
            hia_json_hash(&compilation, "compiler_sha256"),
            link.value("compiler_sha256")
        );
        assert_eq!(
            hia_json_hash(&compilation, "source_sha256"),
            prepared_digest
        );
        assert_eq!(
            hia_json_hash(&kernel, "native_producer_receipt_sha256"),
            hia_json_hash(report, "native_producer_receipt_sha256")
        );
        assert_eq!(
            hia_json_hash(&compilation, "producer_receipt_sha256"),
            hia_json_hash(report, "native_producer_receipt_sha256")
        );
    } else {
        hia_archive_expect(&compilation, "status", "\"returned\"");
        hia_archive_expect(&compilation, "abi_status", "0");
        hia_archive_expect(&compilation, "format", "\"flat-x86-64\"");
        hia_archive_expect(&compilation, "forbidden_compiler_modules_loaded", "[]");
        hia_archive_expect(&compilation, "core_u32", &object.len().to_string());
        assert_eq!(
            hia_json_hash(&compilation, "artifact_sha256"),
            link.value("compiler_sha256")
        );
        assert_eq!(
            hia_json_hash(&compilation, "runner_sha256"),
            hia_json_hash(&selection, "compiler_observer_sha256")
        );
        hia_archive_limits(&compilation, 1 << 20, 1 << 20);
    }

    let lock_bytes = hia_checked(
        &root.join("toolchain.json"),
        link.value("toolchain_lock_sha256"),
    );
    let lock = std::str::from_utf8(&lock_bytes).unwrap_or_else(|_| panic!("shared lock UTF8"));
    let mut modules = hia_naming_names(lock, "modules");
    assert!(
        !modules.is_empty()
            && !modules.iter().any(|name| matches!(
                name.as_str(),
                "native_elf_shared_kernel" | "fd_transfer" | "fd_sync"
            )),
        "shared locked inventory"
    );
    let platform_components = hia_naming_names(lock, "platform_components");
    assert_eq!(
        platform_components,
        vec!["fd_transfer".to_owned(), "fd_sync".to_owned()],
        "shared closed FD inventory"
    );
    let platforms = hia_shared_nested(report, "platform_components", "{", "}");
    for module in &platform_components {
        let row = hia_shared_nested(&platforms, module, "{", "}");
        let abi = hia_shared_nested(&row, "fd_link_abi", "{", "}");
        let adapter_name = format!("{module}.adapter.o");
        hia_archive_expect(&abi, "adapter_object", &format!("\"{adapter_name}\""));
        let adapter_digest = hia_json_hash(&abi, "adapter_object_sha256");
        let adapter = hia_checked(&dir.join(&adapter_name), &adapter_digest);
        let recipe_digest = hia_json_hash(&backend, &format!("recipe_{module}_namespaced_sha256"));
        assert_eq!(
            hia_json_hash(&row, "shared_named_recipe_sha256"),
            recipe_digest
        );
        assert_eq!(hia_json_hash(&abi, "shared_recipe_sha256"), recipe_digest);
        let recipe = hia_archive_json(
            &directory.join(format!("{module}-namespaced.json")),
            &recipe_digest,
        );
        hia_archive_expect(&recipe, "module", &format!("\"{module}\""));
        hia_archive_expect(&recipe, "kind", "\"namespaced\"");
        hia_archive_expect(&recipe, "adapter_object", &format!("\"{adapter_name}\""));
        assert_eq!(
            hia_json_hash(&recipe, "adapter_object_sha256"),
            adapter_digest
        );
        hia_archive_expect(&recipe, "adapter_object_bytes", &adapter.len().to_string());
    }
    modules.extend(platform_components);
    assert_eq!(
        hia_naming_names(&backend, "modules"),
        modules,
        "shared actual inventory"
    );
    hia_archive_expect(&backend, "module_count", &modules.len().to_string());
    hia_archive_expect(
        report,
        "native_elf_shared_module_count",
        &modules.len().to_string(),
    );
    hia_archive_expect(&backend, "recipe_count", &(2 * modules.len()).to_string());
    assert_eq!(
        backend
            .lines()
            .filter(|line| line.starts_with("  \"recipe_") && line.contains("_sha256\":"))
            .count(),
        2 * modules.len(),
        "shared recipe inventory"
    );
    for name in modules {
        for kind in ["raw", "namespaced"] {
            let _ = hia_json_hash(&backend, &format!("recipe_{name}_{kind}_sha256"));
        }
    }
    Some(HiaSharedContext {
        directory,
        backend,
        selection,
        kernel_digest,
        image_digest,
    })
}

fn hia_shared_call(
    root: &std::path::Path,
    dir: &std::path::Path,
    link: &HiaLink<'_>,
    context: &HiaSharedContext,
    kind: &str,
    artifacts: HiaSharedArtifacts<'_>,
) {
    let HiaSharedArtifacts {
        named,
        archive,
        symbol,
    } = artifacts;
    let module = link.value("module");
    let (input_name, library_name, export, link_key) = match kind {
        "raw" => (
            format!("{module}.o"),
            format!("{module}.so"),
            "f0",
            "shared_raw_recipe_sha256",
        ),
        "namespaced" => (
            format!("{module}.namespaced.o"),
            format!("lib{symbol}.so"),
            symbol,
            "shared_named_recipe_sha256",
        ),
        _ => panic!("shared kind"),
    };
    let call_name = format!("{module}-{kind}");
    let recipe_digest = link.value(link_key);
    assert_eq!(
        hia_json_hash(&context.backend, &format!("recipe_{module}_{kind}_sha256")),
        recipe_digest
    );
    let recipe = hia_archive_json(
        &context.directory.join(format!("{call_name}.json")),
        recipe_digest,
    );
    for (key, value) in [
        ("schema", "\"codex.hia.native-elf-shared-emission.v1\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-shared-stream-v1\""),
        ("source_unchanged", "true"),
        ("complete_output_only", "true"),
        ("ld_invoked", "false"),
        ("per_segment_limit_reset", "false"),
    ] {
        hia_archive_expect(&recipe, key, value);
    }
    for (key, value) in [
        ("module", module),
        ("kind", kind),
        ("symbol", export),
        ("source_object", input_name.as_str()),
        ("library", library_name.as_str()),
    ] {
        hia_archive_expect(&recipe, key, &format!("\"{value}\""));
    }
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        context.kernel_digest
    );
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), context.image_digest);
    let source_digest = hia_json_hash(&recipe, "source_object_sha256");
    let source = hia_checked(&dir.join(&input_name), &source_digest);
    assert!(
        (64..=1_049_600).contains(&source.len()),
        "shared source extent"
    );
    hia_archive_expect(&recipe, "source_object_bytes", &source.len().to_string());
    hia_archive_expect(
        &recipe,
        "source_prefix_bytes",
        &source.len().min(1 << 20).to_string(),
    );
    hia_archive_expect(
        &recipe,
        "source_tail_bytes",
        &source.len().saturating_sub(1 << 20).to_string(),
    );

    if kind == "namespaced" {
        assert_eq!(
            source, named,
            "shared named source differs from linked static object"
        );
        assert_eq!(
            hia_archive_member(archive),
            source,
            "shared archive member identity"
        );
        let mode = if link.backend == HiaArchiveBackend::Native {
            "native-hia-ar-v1"
        } else {
            "gnu-ar-crsD"
        };
        for (key, value) in [
            ("archive_backend", mode),
            ("archive", link.value("archive")),
            ("archive_member", "hia.o"),
        ] {
            hia_archive_expect(&recipe, key, &format!("\"{value}\""));
        }
        assert_eq!(
            hia_json_hash(&recipe, "archive_sha256"),
            hia_sha256(archive)
        );
        assert_eq!(
            hia_json_hash(&recipe, "archive_member_sha256"),
            source_digest
        );
        hia_archive_expect(&recipe, "archive_bytes", &archive.len().to_string());
        if link.backend == HiaArchiveBackend::Native {
            hia_archive_expect(&recipe, "input_kind", "\"native-archive-member\"");
            assert_eq!(
                hia_json_hash(&recipe, "archive_recipe_sha256"),
                link.value("archive_recipe_sha256")
            );
        } else {
            hia_archive_expect(&recipe, "input_kind", "\"object\"");
            assert!(
                !recipe
                    .lines()
                    .any(|line| line.starts_with("  \"archive_recipe_sha256\":")),
                "legacy shared archive claims native recipe"
            );
        }
    } else {
        assert!(
            source.len() <= 1 << 20,
            "shared raw compiler object exceeds limit"
        );
        hia_archive_expect(&recipe, "input_kind", "\"object\"");
        assert!(
            !recipe.lines().any(|line| line.starts_with("  \"archive")),
            "raw shared link claims archive"
        );
        hia_shared_raw_object(&source, named, symbol);
    }
    let library_digest = hia_json_hash(&recipe, "library_sha256");
    let library = hia_checked(&dir.join(&library_name), &library_digest);
    hia_shared_stream_custody(
        root,
        context,
        &call_name,
        &recipe,
        HiaSharedStreamArtifact {
            bytes: &source,
            digest: &source_digest,
        },
        HiaSharedStreamArtifact {
            bytes: &library,
            digest: &library_digest,
        },
    );
}

fn hia_shared_raw_object(source: &[u8], named: &[u8], symbol: &str) {
    assert!(source.starts_with(b"\x7fELF\x02\x01\x01"), "shared raw ELF");
    assert_eq!(hia_word(source, 16, 2), 1);
    assert_eq!(hia_word(source, 18, 2), 62);
    assert!(
        matches!(hia_word(source, 60, 2), 6 | 7),
        "shared raw sections"
    );
    let header = hia_word(source, 40, 8)
        .checked_add(64)
        .unwrap_or_else(|| panic!("shared raw section table overflow"));
    assert_eq!(hia_word(source, header + 24, 8), 64);
    let end = 64usize
        .checked_add(hia_word(source, header + 32, 8))
        .unwrap_or_else(|| panic!("shared raw text extent overflow"));
    assert_eq!(
        source
            .get(64..end)
            .unwrap_or_else(|| panic!("shared raw text range")),
        hia_object_text(named, symbol),
        "shared raw/named text"
    );
}

fn hia_shared_stream_custody(
    root: &std::path::Path,
    context: &HiaSharedContext,
    call_name: &str,
    recipe: &str,
    source: HiaSharedStreamArtifact<'_>,
    library: HiaSharedStreamArtifact<'_>,
) {
    let HiaSharedStreamArtifact {
        bytes: source,
        digest: source_digest,
    } = source;
    let HiaSharedStreamArtifact {
        bytes: library,
        digest: library_digest,
    } = library;
    assert!(
        !library.is_empty() && library.len() <= 2 << 20,
        "shared artifact bound"
    );
    assert!(
        library.starts_with(b"\x7fELF\x02\x01\x01"),
        "shared output ELF"
    );
    assert_eq!(hia_word(library, 16, 2), 3, "shared output ET_DYN");
    assert_eq!(hia_word(library, 18, 2), 62);
    hia_archive_expect(recipe, "library_bytes", &library.len().to_string());
    let calls = context.directory.join("calls").join(call_name);
    assert_eq!(hia_checked(&calls.join("input.o"), source_digest), source);
    assert_eq!(
        hia_checked(&calls.join("output.partial.bin"), library_digest),
        library,
        "shared output differs from the complete native stream"
    );
    let observer_digest = hia_json_hash(&context.selection, "observer_sha256");
    assert_eq!(
        hia_checked(&calls.join("observer.py"), &observer_digest),
        hia_checked(
            &root.join("experimental/native_elf_shared_stream/child.py"),
            &observer_digest
        )
    );
    let request_digest = hia_json_hash(recipe, "request_sha256");
    let request = hia_archive_json(&calls.join("request.json"), &request_digest);
    assert_eq!(hia_shared_fields(&request), 6, "shared request inventory");
    hia_archive_expect(&request, "schema", "\"codex.hia.shared-stream-request.v1\"");
    assert_eq!(
        hia_json_hash(&request, "image_sha256"),
        context.image_digest
    );
    assert_eq!(hia_json_hash(&request, "source_sha256"), source_digest);
    hia_shared_path(&request, "image", "/native-elf-shared/kernel.image.bin");
    hia_shared_path(
        &request,
        "source",
        &format!("/native-elf-shared/calls/{call_name}/input.o"),
    );
    hia_shared_path(
        &request,
        "output",
        &format!("/native-elf-shared/calls/{call_name}/output.partial.bin"),
    );
    let invocation_digest = hia_json_hash(recipe, "invocation_sha256");
    let invocation = hia_archive_json(&calls.join("invocation.json"), &invocation_digest);
    for (key, value) in [
        ("schema", "\"codex.hia.shared-stream-invocation.v1\""),
        ("status", "\"returned\""),
        ("input_unchanged", "true"),
        ("dumpable", "0"),
        ("per_buffer_capacity", "1048576"),
        ("one_process_for_complete_operation", "true"),
        ("per_segment_limit_reset", "false"),
        ("runtime_python", "true"),
        ("runtime_linker", "false"),
        ("forbidden_compiler_modules_loaded", "[]"),
    ] {
        hia_archive_expect(&invocation, key, value);
    }
    for (key, value) in [
        ("request_sha256", request_digest.as_str()),
        ("source_sha256", source_digest),
        ("image_sha256", context.image_digest.as_str()),
        ("output_sha256", library_digest),
    ] {
        assert_eq!(hia_json_hash(&invocation, key), value);
    }
    hia_archive_expect(&invocation, "source_bytes", &source.len().to_string());
    hia_archive_expect(&invocation, "output_bytes", &library.len().to_string());
    hia_archive_expect(
        &invocation,
        "maximum_workspace_bytes",
        &(256 + source.len().saturating_sub(1 << 20)).to_string(),
    );
    assert_eq!(
        hia_shared_compact(&hia_shared_nested(&invocation, "limits", "{", "}")),
        "{\"0\":[10,10],\"1\":[16777216,16777216],\"3\":[8388608,8388608],\"4\":[0,0],\"7\":[32,32],\"9\":[268435456,268435456]}",
        "shared actual original process limits"
    );
    let pid = hia_shared_uint(&invocation, "pid");
    let ticks = hia_shared_uint(&invocation, "process_start_ticks");
    assert!(pid > 0 && ticks > 0, "shared process identity");
    hia_archive_expect(recipe, "pid", &pid.to_string());
    hia_archive_expect(recipe, "process_start_ticks", &ticks.to_string());
    assert!(
        hia_shared_uint(&invocation, "elapsed_ns") <= 20_000_000_000usize,
        "shared child wall"
    );
    let user = hia_shared_seconds(&invocation, "cpu_user_seconds", 10.0);
    let system = hia_shared_seconds(&invocation, "cpu_system_seconds", 10.0);
    assert!(user + system <= 10.0, "shared complete CPU budget");

    let chunks = hia_shared_chunks(&invocation);
    let chunk_count = library.len().div_ceil(1 << 20);
    assert_eq!(
        recipe
            .lines()
            .filter(|line| line.starts_with("  \"chunk") && line.contains("_sha256\":"))
            .count(),
        chunk_count,
        "shared chunk receipt inventory"
    );
    assert_eq!(chunks.len(), chunk_count, "shared derived chunk count");
    hia_archive_expect(recipe, "chunk_count", &chunk_count.to_string());
    let mut offset = 0;
    for (index, chunk) in chunks.iter().enumerate() {
        let captured = hia_archive_json(
            &calls.join(format!("chunk{index}.json")),
            &hia_json_hash(recipe, &format!("chunk{index}_sha256")),
        );
        assert_eq!(
            hia_shared_compact(&captured),
            hia_shared_compact(chunk),
            "shared chunk custody"
        );
        let length = (library.len() - offset).min(1 << 20);
        for (key, value) in [
            ("offset", offset),
            ("written", length),
            ("total", library.len()),
            ("pid", pid),
            ("process_start_ticks", ticks),
        ] {
            hia_archive_expect(chunk, key, &value.to_string());
        }
        for key in ["input_unchanged", "request_tail_guards_unchanged"] {
            hia_archive_expect(chunk, key, "true");
        }
        assert_eq!(
            hia_json_hash(chunk, "sha256"),
            hia_sha256(&library[offset..offset + length])
        );
        assert!(
            hia_shared_uint(chunk, "native_elapsed_ns") <= 20_000_000_000usize,
            "shared window duration"
        );
        offset = offset
            .checked_add(length)
            .unwrap_or_else(|| panic!("shared window offset overflow"));
    }
    assert_eq!(offset, library.len(), "shared truncated windows");
    let driver = hia_archive_json(
        &calls.join("driver.json"),
        &hia_json_hash(recipe, "driver_receipt_sha256"),
    );
    for (key, value) in [
        ("schema", "\"codex.hia.shared-stream-driver.v1\""),
        ("status", "\"returned\""),
        ("returncode", "0"),
        ("budget_wall_seconds", "20"),
        ("budget_cpu_seconds", "10"),
        ("segments_share_one_process", "true"),
        ("runtime_python", "true"),
        ("runtime_linker", "false"),
        ("bounded_host_reads", "true"),
        (
            "budget_scope",
            "\"one child CPU limit for all windows; cumulative invoke wall deadline includes host custody\"",
        ),
    ] {
        hia_archive_expect(&driver, key, value);
    }
    for (key, value) in [
        ("request_sha256", request_digest.as_str()),
        ("observer_sha256", observer_digest.as_str()),
        ("image_sha256", context.image_digest.as_str()),
        ("source_sha256", source_digest),
        ("output_sha256", library_digest),
        ("invocation_sha256", invocation_digest.as_str()),
    ] {
        assert_eq!(hia_json_hash(&driver, key), value);
    }
    hia_archive_expect(&driver, "output_bytes", &library.len().to_string());
    hia_archive_expect(&driver, "chunks", &chunk_count.to_string());
    let _ = hia_shared_seconds(&driver, "elapsed_seconds", 20.0);
    let command = hia_shared_nested(&driver, "command", "[", "]");
    let arguments: Vec<_> = command.lines().collect();
    assert_eq!(arguments.len(), 6, "shared exact launcher argument count");
    assert_eq!(arguments[0], "[");
    assert!(
        arguments[1].starts_with("  \"/") && arguments[1].ends_with("\","),
        "shared absolute interpreter path"
    );
    let interpreter = arguments[1]
        .rsplit('/')
        .next()
        .unwrap_or_else(|| panic!("shared interpreter basename"))
        .strip_suffix("\",")
        .unwrap_or_else(|| panic!("shared interpreter argument suffix"));
    assert!(
        interpreter.starts_with("python3")
            && interpreter[7..]
                .bytes()
                .all(|b| b.is_ascii_digit() || b == b'.'),
        "shared explicit Python launcher"
    );
    assert_eq!(arguments[2], "  \"-B\",");
    assert!(
        arguments[3].starts_with("  \"/")
            && arguments[3].ends_with(&format!(
                "/native-elf-shared/calls/{call_name}/observer.py\","
            )),
        "shared executed observer path"
    );
    assert!(
        arguments[4].starts_with("  \"/")
            && arguments[4].ends_with(&format!(
                "/native-elf-shared/calls/{call_name}/request.json\""
            )),
        "shared executed request path"
    );
    assert_eq!(arguments[5], "]");
    let stdout = hia_archive_json(
        &calls.join("stdout"),
        &hia_json_hash(&driver, "stdout_sha256"),
    );
    let stderr = hia_checked(
        &calls.join("stderr"),
        &hia_json_hash(&driver, "stderr_sha256"),
    );
    assert!(stderr.is_empty(), "shared child stderr");
    assert_eq!(
        hia_shared_compact(&stdout),
        hia_shared_compact(&invocation),
        "shared invocation differs from actual child output"
    );
}

fn hia_admit_elf_shared(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    named: &[u8],
    archive: &[u8],
    symbol: &str,
) {
    let Some(context) = hia_shared_context(root, dir, report, link) else {
        return;
    };
    assert_eq!(
        link.value("shared_backend"),
        HIA_SHARED_MODE,
        "pure shared backend"
    );
    for kind in ["raw", "namespaced"] {
        hia_shared_call(
            root,
            dir,
            link,
            &context,
            kind,
            HiaSharedArtifacts {
                named,
                archive,
                symbol,
            },
        );
    }
}
