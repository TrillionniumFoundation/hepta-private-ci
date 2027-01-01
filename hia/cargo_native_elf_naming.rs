// Admission of the independent, explicitly selected HIA ELF naming backend.
// The shared JSON/request readers preserve the existing canonical controls.
fn hia_admit_elf_naming(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    named: &[u8],
    symbol: &str,
) {
    hia_archive_expect(report, "schema", &format!("\"{}\"", link.schema));
    for (key, path) in [
        ("naming_driver_sha256", "native_elf_naming_backend.py"),
        ("naming_cargo_helper_sha256", "cargo_native_elf_naming.rs"),
        (
            "remainder_cargo_helper_sha256",
            "cargo_native_elf_remainders.rs",
        ),
    ] {
        hia_checked(&root.join(path), &hia_json_hash(report, key));
    }
    if link.naming == HiaObjectNaming::Gnu {
        hia_archive_expect(report, "object_naming", "\"gnu-objcopy-f0\"");
        assert!(
            !report
                .lines()
                .any(|line| line.starts_with("  \"native_elf_naming_receipt_sha256\":")),
            "legacy naming contains native evidence"
        );
        return;
    }
    let mode = "native-hia-elf-name-v2";
    assert_eq!(link.value("naming_backend"), mode, "archive link backend");
    hia_archive_expect(report, "schema", &format!("\"{}\"", link.schema));
    hia_archive_expect(report, "object_naming", &format!("\"{mode}\""));
    assert_eq!(
        hia_json_hash(report, "native_elf_naming_receipt_sha256"),
        link.value("naming_backend_receipt_sha256")
    );
    let directory = dir.join("native-elf-naming");
    let backend = hia_archive_json(
        &directory.join("backend.json"),
        link.value("naming_backend_receipt_sha256"),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-naming-backend.v3\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-name-v2\""),
        ("inputs_unchanged", "true"),
        ("runtime_python", "true"),
        ("runtime_objcopy", "false"),
        ("whole_native_delivery_qualified", "false"),
        ("budget_cpu_seconds", "10"),
        ("budget_address_bytes", "268435456"),
        ("budget_stack_bytes", "8388608"),
        ("budget_file_bytes", "16777216"),
        ("budget_descriptors", "32"),
        ("budget_core_bytes", "0"),
        ("budget_core_dumpable", "false"),
        ("budget_wall_seconds", "20"),
        ("budget_maximum_input_bytes", "1048576"),
        ("budget_maximum_output_capacity", "1048576"),
        ("budget_workspace_bytes", "0"),
    ] {
        hia_archive_expect(&backend, key, expected);
    }
    hia_archive_expect(
        &backend,
        "revision",
        &format!("\"{}\"", link.value("revision")),
    );
    assert_eq!(
        hia_json_hash(&backend, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    for (key, file) in [
        ("naming_driver_sha256", "native_elf_naming_backend.py"),
        ("naming_cargo_helper_sha256", "cargo_native_elf_naming.rs"),
        (
            "naming_selection_sha256",
            "native_elf_naming.selection.json",
        ),
        (
            "naming_source_sha256",
            "experimental/native_elf_naming/normalize.hepta",
        ),
        (
            "naming_contract_sha256",
            "experimental/native_elf_naming/contract.json",
        ),
    ] {
        hia_checked(&root.join(file), &hia_json_hash(&backend, key));
    }
    let canonical = hia_checked(
        &root.join("native_elf_naming.selection.json"),
        &hia_json_hash(&backend, "naming_selection_sha256"),
    );
    let selected = hia_checked(
        &directory.join("selection.json"),
        &hia_json_hash(&backend, "selection_sha256"),
    );
    assert_eq!(
        selected, canonical,
        "archive selection is not the checked canonical bytes"
    );
    let selection =
        std::str::from_utf8(&selected).unwrap_or_else(|_| panic!("archive selection UTF8"));
    hia_archive_expect(
        selection,
        "schema",
        "\"codex.hia.native-elf-naming-selection.v3\"",
    );
    hia_archive_expect(selection, "backend", "\"native-hia-elf-name-v2\"");
    hia_archive_expect(selection, "image_format", "\"flat-x86-64\"");
    hia_archive_expect(
        selection,
        "revision",
        &format!("\"{}\"", link.value("revision")),
    );
    assert_eq!(
        hia_json_hash(selection, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    for (key, file) in [
        ("observer_sha256", "observer.py"),
        ("observer_driver_sha256", "observer-driver.py"),
    ] {
        assert_eq!(hia_json_hash(selection, key), hia_json_hash(&backend, key));
        hia_checked(&directory.join(file), &hia_json_hash(selection, key));
    }
    assert_eq!(
        hia_json_hash(selection, "source_sha256"),
        hia_json_hash(&backend, "naming_source_sha256")
    );
    assert_eq!(
        hia_json_hash(selection, "contract_sha256"),
        hia_json_hash(&backend, "naming_contract_sha256")
    );
    let kernel_digest = hia_json_hash(&backend, "kernel_receipt_sha256");
    let kernel = hia_archive_json(&directory.join("kernel.json"), &kernel_digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-naming-kernel.v2\""),
        ("image_format", "\"flat-x86-64\""),
        ("ld_invoked", "false"),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-name-v2\""),
        ("entry_profile", "\"borrowed-buffers-u32-v1\""),
        ("auxiliary", "\"native_elf_naming_kernel\""),
        ("source_unchanged", "true"),
        ("whole_native_delivery_qualified", "false"),
    ] {
        hia_archive_expect(&kernel, key, expected);
    }
    hia_archive_expect(
        &kernel,
        "image_custody",
        "\"Python copies the admitted pinned object's .text unchanged\"",
    );
    hia_archive_expect(&kernel, "compile_mode", &format!("\"{}\"", link.mode));
    assert_eq!(
        hia_json_hash(&kernel, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    assert_eq!(
        hia_json_hash(&kernel, "source_sha256"),
        hia_json_hash(selection, "source_sha256")
    );
    let object_digest = hia_json_hash(selection, "kernel_object_sha256");
    let image_digest = hia_json_hash(selection, "kernel_image_sha256");
    assert_eq!(
        hia_json_hash(&backend, "kernel_object_sha256"),
        object_digest
    );
    assert_eq!(hia_json_hash(&backend, "kernel_image_sha256"), image_digest);
    assert_eq!(hia_json_hash(&kernel, "object_sha256"), object_digest);
    assert_eq!(hia_json_hash(&kernel, "image_sha256"), image_digest);
    let object = hia_checked(&dir.join("native_elf_naming_kernel.o"), &object_digest);
    let text = hia_object_text(&object, "f0");
    let image = hia_checked(&directory.join("kernel.image.bin"), &image_digest);
    assert_eq!(
        image.as_slice(),
        text,
        "ELF auxiliary image differs from pinned object text"
    );
    hia_archive_expect(&kernel, "object_bytes", &object.len().to_string());
    hia_archive_expect(&kernel, "image_bytes", &image.len().to_string());
    let source = hia_checked(
        &root.join("experimental/native_elf_naming/normalize.hepta"),
        &hia_json_hash(selection, "source_sha256"),
    );
    let prefix = b"hia-asm.v1 hepta.hia.program.v9 codex_native_elf_naming\n";
    let body = source
        .strip_prefix(prefix)
        .unwrap_or_else(|| panic!("archive HIA source header"));
    let mut prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n".to_vec();
    prepared.extend_from_slice(body);
    let prepared_digest = hia_sha256(&prepared);
    assert_eq!(
        hia_json_hash(&kernel, "prepared_source_sha256"),
        prepared_digest
    );
    assert_eq!(
        hia_checked(
            &dir.join("native_elf_naming_kernel.input.bin"),
            &prepared_digest
        ),
        prepared
    );
    let compilation = hia_archive_json(
        &directory.join("kernel-compilation.json"),
        &hia_json_hash(&kernel, "compilation_sha256"),
    );
    hia_archive_expect(&compilation, "case", "\"native_elf_naming_kernel\"");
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
            hia_json_hash(selection, "observer_sha256")
        );
        hia_archive_limits(&compilation, 1 << 20, 1 << 20);
    }
    hia_naming_inventory(root, report, &backend, link);
    let module = link.value("module");
    assert_eq!(
        hia_json_hash(&backend, &format!("recipe_{module}_sha256")),
        link.value("naming_recipe_sha256")
    );
    let recipe = hia_archive_json(
        &directory.join(format!("{module}.json")),
        link.value("naming_recipe_sha256"),
    );
    let original = hia_checked(
        &dir.join(format!("{module}.o")),
        &hia_json_hash(&recipe, "input_object_sha256"),
    );
    assert!(
        original.len() >= 64 && original.len() <= 1 << 20,
        "naming original extent"
    );
    assert!(
        original.starts_with(b"\x7fELF\x02\x01\x01"),
        "naming original ELF"
    );
    assert_eq!(hia_word(&original, 16, 2), 1);
    assert_eq!(hia_word(&original, 18, 2), 62);
    let (profile, profile_number, removed) = match hia_word(&original, 60, 2) {
        6 => ("borrowed-buffers-u32-v1", 1u64, "false"),
        7 => ("u64-pair-to-u64-v1", 2u64, "true"),
        _ => panic!("naming original section profile"),
    };
    let text_header = hia_word(&original, 40, 8)
        .checked_add(64)
        .unwrap_or_else(|| panic!("naming table overflow"));
    assert_eq!(
        hia_word(
            &original,
            text_header
                .checked_add(24)
                .unwrap_or_else(|| panic!("naming text offset overflow")),
            8
        ),
        64
    );
    let text_bytes = hia_word(
        &original,
        text_header
            .checked_add(32)
            .unwrap_or_else(|| panic!("naming text size offset overflow")),
        8,
    );
    let text_end = 64usize
        .checked_add(text_bytes)
        .unwrap_or_else(|| panic!("naming text overflow"));
    assert_eq!(
        original.get(64..text_end),
        Some(hia_object_text(named, symbol)),
        "naming changed HIA text"
    );
    assert!(
        symbol.starts_with("codex_hia_")
            && (11..=127).contains(&symbol.len())
            && symbol[10..]
                .bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_'),
        "naming symbol profile"
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-naming-emission.v2\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-name-v2\""),
        ("abi_status", "0"),
        ("workspace_bytes", "0"),
        ("objcopy_invoked", "false"),
        ("source_unchanged", "true"),
        ("removed_empty_relocation", removed),
    ] {
        hia_archive_expect(&recipe, key, expected);
    }
    hia_archive_expect(&recipe, "module", &format!("\"{module}\""));
    hia_archive_expect(&recipe, "entry_profile", &format!("\"{profile}\""));
    hia_archive_expect(&recipe, "symbol", &format!("\"{symbol}\""));
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        kernel_digest
    );
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), image_digest);
    hia_archive_expect(&recipe, "input_object_bytes", &original.len().to_string());
    let mut packet = Vec::new();
    for word in [
        1,
        profile_number,
        original.len() as u64,
        symbol.len() as u64,
    ] {
        packet.extend_from_slice(&word.to_le_bytes());
    }
    packet.extend_from_slice(symbol.as_bytes());
    packet.extend_from_slice(&original);
    let capacity = packet.len();
    assert!(
        capacity <= 1 << 20 && named.len() <= capacity,
        "naming original observer budget"
    );
    let packet_digest = hia_sha256(&packet);
    hia_archive_expect(&recipe, "packet_bytes", &packet.len().to_string());
    hia_archive_expect(&recipe, "output_capacity", &capacity.to_string());
    hia_archive_expect(&recipe, "output_bytes", &named.len().to_string());
    assert_eq!(hia_json_hash(&recipe, "packet_sha256"), packet_digest);
    assert_eq!(hia_json_hash(&recipe, "object_sha256"), hia_sha256(named));
    let calls = directory.join("calls");
    assert_eq!(
        hia_checked(&calls.join(format!("{module}.input.bin")), &packet_digest),
        packet
    );
    let request = hia_checked(
        &calls.join(format!("{module}.request.json")),
        &hia_json_hash(&recipe, "request_sha256"),
    );
    hia_observer_request(
        &request,
        "native-elf-naming",
        module,
        &image_digest,
        &packet_digest,
        capacity,
    );
    let buffer = hia_checked(
        &calls.join(format!("{module}.output.bin")),
        &hia_json_hash(&recipe, "output_buffer_sha256"),
    );
    assert_eq!(buffer.len(), capacity, "naming output capacity");
    assert_eq!(
        buffer.get(..named.len()),
        Some(named),
        "naming captured object"
    );
    assert!(
        buffer[named.len()..].iter().all(|byte| *byte == 0xa5),
        "naming output suffix"
    );
    let invocation = hia_archive_json(
        &calls.join(format!("{module}.receipt.json")),
        &hia_json_hash(&recipe, "invocation_sha256"),
    );
    for (key, expected) in [
        ("status", "\"returned\""),
        ("abi_status", "0"),
        ("return_encoding", "\"zero-extended-u32\""),
        ("source_unchanged", "true"),
        ("forbidden_compiler_modules_loaded", "[]"),
        ("format", "\"flat-x86-64\""),
    ] {
        hia_archive_expect(&invocation, key, expected);
    }
    hia_archive_expect(&invocation, "case", &format!("\"{module}\""));
    hia_archive_expect(&invocation, "result_u64", &named.len().to_string());
    hia_archive_expect(&invocation, "core_u32", &named.len().to_string());
    hia_archive_expect(&invocation, "input_bytes", &packet.len().to_string());
    for key in ["input_sha256", "source_sha256"] {
        assert_eq!(hia_json_hash(&invocation, key), packet_digest);
    }
    for key in ["artifact_sha256", "image_sha256"] {
        assert_eq!(hia_json_hash(&invocation, key), image_digest);
    }
    assert_eq!(
        hia_json_hash(&invocation, "runner_sha256"),
        hia_json_hash(selection, "observer_sha256")
    );
    assert_eq!(
        hia_json_hash(&invocation, "output_sha256"),
        hia_sha256(&buffer)
    );
    hia_archive_limits(&invocation, capacity, 0);
    hia_admit_elf_remainders(root, dir, report, link, &backend, selection);
}

fn hia_naming_names(text: &str, key: &str) -> Vec<String> {
    let first = hia_json_field(text, key);
    if first == "[]" {
        return Vec::new();
    }
    assert_eq!(first, "[", "naming manifest array");
    let prefix = format!("  \"{key}\": [");
    let lines: Vec<_> = text.lines().collect();
    let start = lines
        .iter()
        .position(|line| *line == prefix)
        .unwrap_or_else(|| panic!("naming inventory start"));
    let end = (start + 1..lines.len())
        .find(|i| matches!(lines[*i], "  ]" | "  ],"))
        .unwrap_or_else(|| panic!("naming inventory end"));
    let mut names = Vec::new();
    for (index, line) in lines[start + 1..end].iter().enumerate() {
        let suffix = if start + index + 2 == end {
            "\""
        } else {
            "\","
        };
        let name = line
            .strip_prefix("    \"")
            .and_then(|s| s.strip_suffix(suffix))
            .unwrap_or_else(|| panic!("naming canonical inventory member"));
        assert!(
            !name.is_empty()
                && name
                    .bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_'),
            "naming inventory member"
        );
        assert!(
            !names.iter().any(|s| s == name),
            "duplicate naming inventory"
        );
        names.push(name.to_owned());
    }
    names
}

fn hia_naming_inventory(root: &std::path::Path, report: &str, backend: &str, link: &HiaLink<'_>) {
    let lock_bytes = hia_checked(
        &root.join("toolchain.json"),
        link.value("toolchain_lock_sha256"),
    );
    let lock = std::str::from_utf8(&lock_bytes).unwrap_or_else(|_| panic!("naming lock UTF8"));
    let mut expected = hia_naming_names(lock, "modules");
    assert!(!expected.is_empty(), "empty naming inventory");
    if lock
        .lines()
        .any(|line| line.starts_with("  \"platform_components\": "))
    {
        expected.extend(hia_naming_names(lock, "platform_components"));
    }
    let unique: std::collections::BTreeSet<_> = expected.iter().collect();
    assert_eq!(expected.len(), unique.len(), "duplicate product inventory");
    assert!(
        !expected.iter().any(|n| n == "native_elf_naming_kernel"),
        "naming auxiliary in product inventory"
    );
    assert_eq!(
        hia_naming_names(backend, "modules"),
        expected,
        "naming actual locked inventory"
    );
    hia_archive_expect(backend, "module_count", &expected.len().to_string());
    hia_archive_expect(
        report,
        "native_elf_naming_module_count",
        &expected.len().to_string(),
    );
    assert_eq!(
        backend
            .lines()
            .filter(|line| line.starts_with("  \"recipe_"))
            .count(),
        expected.len(),
        "naming recipe inventory"
    );
    for name in expected {
        let _ = hia_json_hash(backend, &format!("recipe_{name}_sha256"));
    }
}
