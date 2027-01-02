// Admission for the explicitly selected canonical link-receipt emitter.
// The existing link grammar and all archive/source checks remain authoritative.
const HIA_LINK_RECEIPT_MODE: &str = "native-hia-static-link-receipt-v1";
const HIA_LINK_RECEIPT_CAPACITY: usize = 65536;
const HIA_FD_LINK_RECEIPT_MODE: &str = "native-hia-fd-static-link-receipt-v1";

fn hia_link_receipt_selected(report: &str) -> bool {
    let fields = hia_producer_fields(report);
    if !fields.contains("link_receipt_backend") {
        assert!(
            !fields.iter().any(|key| key.starts_with("link_receipt_")),
            "unselected build claims native receipt evidence"
        );
        return false;
    }
    hia_archive_expect(
        report,
        "link_receipt_backend",
        &format!("\"{HIA_LINK_RECEIPT_MODE}\""),
    );
    true
}

// Producer selection is shared by pure and FD builds. FD admission itself
// is included only by cargo_fd_build.rs.
fn hia_fd_link_receipt_selected(report: &str) -> bool {
    let fields = hia_producer_fields(report);
    if !fields.contains("fd_link_receipt_backend") {
        assert!(
            !fields.iter().any(|key| key.starts_with("fd_link_receipt_")),
            "unselected build claims native receipt evidence"
        );
        return false;
    }
    hia_archive_expect(
        report,
        "fd_link_receipt_backend",
        &format!("\"{HIA_FD_LINK_RECEIPT_MODE}\""),
    );
    true
}

fn hia_admit_link_receipt(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    receipt: &[u8],
) {
    if !hia_link_receipt_selected(report) {
        return;
    }
    let module = link.value("module");
    let directory = dir.join("native-link-receipt");
    let binding = hia_read(&directory.join(format!("{module}.binding")));
    let binding = std::str::from_utf8(&binding).unwrap_or_else(|_| panic!("receipt binding UTF8"));
    let prefix = format!(
        "codex.hia.native-link-receipt-binding.v1\nbuild_report_sha256={}\nbackend_sha256=",
        link.value("build_report_sha256")
    );
    let suffix = format!("\nreceipt_sha256={}\n", hia_sha256(receipt));
    let backend_digest = binding
        .strip_prefix(&prefix)
        .and_then(|s| s.strip_suffix(&suffix))
        .unwrap_or_else(|| panic!("canonical receipt backend binding"));
    let backend = hia_archive_json(&directory.join("backend.json"), backend_digest);
    for key in hia_producer_fields(report)
        .iter()
        .filter(|key| key.starts_with("link_receipt_"))
    {
        hia_archive_expect(&backend, key, &hia_json_field(report, key));
    }
    let mode = format!("\"{HIA_LINK_RECEIPT_MODE}\"");
    for (key, expected) in [
        ("schema", "\"codex.hia.native-link-receipt-backend.v1\""),
        ("status", "\"built\""),
        ("backend", &mode),
        ("inputs_unchanged", "true"),
        ("runtime_python", "true"),
        ("whole_native_delivery_qualified", "false"),
        ("budget_cpu_seconds", "10"),
        ("budget_wall_seconds", "20"),
        ("budget_address_bytes", "268435456"),
        ("budget_stack_bytes", "8388608"),
        ("budget_file_bytes", "16777216"),
        ("budget_descriptors", "32"),
        ("budget_core_bytes", "0"),
        ("budget_core_dumpable", "false"),
        ("budget_maximum_input_bytes", "65536"),
        ("budget_maximum_output_capacity", "65536"),
        ("budget_workspace_bytes", "0"),
    ] {
        hia_archive_expect(&backend, key, expected);
    }
    assert_eq!(
        hia_json_hash(&backend, "build_report_sha256"),
        link.value("build_report_sha256")
    );
    assert_eq!(
        hia_json_hash(&backend, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    hia_archive_expect(
        &backend,
        "revision",
        &format!("\"{}\"", link.value("revision")),
    );
    for (key, file) in [
        (
            "link_receipt_driver_sha256",
            "native_link_receipt_backend.py",
        ),
        (
            "link_receipt_cargo_helper_sha256",
            "cargo_native_link_receipt.rs",
        ),
        (
            "link_receipt_selection_sha256",
            "native_link_receipt.selection.json",
        ),
        (
            "link_receipt_source_sha256",
            "experimental/native_link_receipt/emit.hepta",
        ),
        (
            "link_receipt_contract_sha256",
            "experimental/native_link_receipt/contract.json",
        ),
    ] {
        let digest = hia_json_hash(report, key);
        assert_eq!(hia_json_hash(&backend, key), digest);
        hia_checked(&root.join(file), &digest);
    }
    let lock = hia_archive_json(
        &root.join("toolchain.json"),
        link.value("toolchain_lock_sha256"),
    );
    let names = hia_producer_strings(&lock, "modules");
    assert_eq!(hia_producer_strings(&backend, "modules"), names);
    assert!(!names
        .iter()
        .any(|name| name == "native_link_receipt_kernel"));
    for key in ["module_count", "link_receipt_module_count"] {
        hia_archive_expect(&backend, key, &names.len().to_string());
    }
    hia_archive_expect(
        report,
        "link_receipt_module_count",
        &names.len().to_string(),
    );
    let recipes = hia_producer_fields(&backend)
        .into_iter()
        .filter(|key| key.starts_with("recipe_"))
        .collect::<std::collections::BTreeSet<_>>();
    assert_eq!(
        recipes,
        names
            .iter()
            .map(|name| format!("recipe_{name}_sha256"))
            .collect()
    );
    let selection = hia_archive_json(
        &directory.join("selection.json"),
        &hia_json_hash(report, "link_receipt_selection_sha256"),
    );
    assert_eq!(
        hia_producer_fields(&selection).len(),
        11,
        "receipt selection field inventory"
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-link-receipt-selection.v1\""),
        ("backend", &mode),
        ("image_format", "\"flat-x86-64\""),
    ] {
        hia_archive_expect(&selection, key, expected);
    }
    hia_archive_expect(
        &selection,
        "revision",
        &format!("\"{}\"", link.value("revision")),
    );
    assert_eq!(
        hia_json_hash(&selection, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    for key in [
        "source_sha256",
        "contract_sha256",
        "kernel_object_sha256",
        "kernel_image_sha256",
        "observer_sha256",
        "observer_driver_sha256",
    ] {
        assert_eq!(
            hia_json_hash(&selection, key),
            hia_json_hash(report, &format!("link_receipt_{key}"))
        );
    }
    for (key, file) in [
        ("observer_sha256", "observer.py"),
        ("observer_driver_sha256", "observer-driver.py"),
    ] {
        hia_checked(&directory.join(file), &hia_json_hash(&selection, key));
    }
    let kernel_digest = hia_json_hash(report, "link_receipt_kernel_receipt_sha256");
    assert_eq!(
        hia_json_hash(&backend, "kernel_receipt_sha256"),
        kernel_digest
    );
    assert_eq!(
        hia_json_hash(&backend, "link_receipt_kernel_receipt_sha256"),
        kernel_digest
    );
    let kernel = hia_archive_json(&directory.join("kernel.json"), &kernel_digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-link-receipt-kernel.v1\""),
        ("status", "\"built\""),
        ("backend", &mode),
        ("auxiliary", "\"native_link_receipt_kernel\""),
        ("entry_profile", "\"borrowed-buffers-u32-v1\""),
        ("image_format", "\"flat-x86-64\""),
        ("ld_invoked", "false"),
        ("source_unchanged", "true"),
        ("whole_native_delivery_qualified", "false"),
        (
            "image_custody",
            "\"Python copies the admitted pinned object's .text unchanged\"",
        ),
    ] {
        hia_archive_expect(&kernel, key, expected);
    }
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
    assert_eq!(hia_json_hash(&kernel, "object_sha256"), object_digest);
    assert_eq!(hia_json_hash(&kernel, "image_sha256"), image_digest);
    let object = hia_checked(&dir.join("native_link_receipt_kernel.o"), &object_digest);
    let image = hia_checked(&directory.join("kernel.image.bin"), &image_digest);
    assert_eq!(image.as_slice(), hia_object_text(&object, "f0"));
    hia_archive_expect(&kernel, "object_bytes", &object.len().to_string());
    hia_archive_expect(&kernel, "image_bytes", &image.len().to_string());
    let source = hia_checked(
        &root.join("experimental/native_link_receipt/emit.hepta"),
        &hia_json_hash(&selection, "source_sha256"),
    );
    let body = source
        .strip_prefix(b"hia-asm.v1 hepta.hia.program.v9 codex_native_link_receipt\n")
        .unwrap_or_else(|| panic!("receipt kernel source header"));
    let mut prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n".to_vec();
    prepared.extend_from_slice(body);
    let prepared_digest = hia_sha256(&prepared);
    assert_eq!(
        hia_json_hash(&kernel, "prepared_source_sha256"),
        prepared_digest
    );
    assert_eq!(
        hia_checked(
            &dir.join("native_link_receipt_kernel.input.bin"),
            &prepared_digest
        ),
        prepared
    );
    let compilation = hia_archive_json(
        &directory.join("compilation.json"),
        &hia_json_hash(&kernel, "compilation_sha256"),
    );
    hia_archive_expect(&compilation, "case", "\"native_link_receipt_kernel\"");
    hia_archive_expect(&compilation, "source_unchanged", "true");
    hia_archive_expect(&compilation, "input_bytes", &prepared.len().to_string());
    hia_archive_expect(&compilation, "produced_bytes", &object.len().to_string());
    assert_eq!(hia_json_hash(&compilation, "input_sha256"), prepared_digest);
    assert_eq!(
        hia_json_hash(&compilation, "produced_sha256"),
        object_digest
    );
    if link.mode == HIA_PRODUCER_MODE {
        for (key, expected) in [
            ("schema", "\"codex.hia.native-source-compilation.v1\""),
            ("status", "\"produced\""),
            ("transport", "\"sealed-native-source-cli\""),
        ] {
            hia_archive_expect(&compilation, key, expected);
        }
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
        for (key, expected) in [
            ("status", "\"returned\""),
            ("abi_status", "0"),
            ("format", "\"flat-x86-64\""),
            ("forbidden_compiler_modules_loaded", "[]"),
        ] {
            hia_archive_expect(&compilation, key, expected);
        }
        hia_archive_expect(&compilation, "core_u32", &object.len().to_string());
        assert_eq!(
            hia_json_hash(&compilation, "artifact_sha256"),
            link.value("compiler_sha256")
        );
        assert_eq!(
            hia_json_hash(&compilation, "runner_sha256"),
            hia_json_hash(&selection, "observer_sha256")
        );
        hia_archive_limits(&compilation, 1 << 20, 1 << 20);
    }
    let text = std::str::from_utf8(receipt).unwrap_or_else(|_| panic!("native receipt UTF8"));
    let lines = text
        .strip_suffix('\n')
        .unwrap_or_else(|| panic!("native receipt newline"))
        .split('\n')
        .collect::<Vec<_>>();
    let version = lines[0]
        .strip_prefix("codex.hia.static-link.v")
        .unwrap_or_else(|| panic!("native receipt header"));
    assert!(matches!(version, "1" | "2" | "3" | "5" | "6"));
    let count = lines.len() - 1;
    assert!((17..=64).contains(&count));
    let mut packet = Vec::new();
    for word in [
        1u64,
        version
            .parse()
            .unwrap_or_else(|_| panic!("receipt version")),
        count as u64,
        0,
    ] {
        packet.extend_from_slice(&word.to_le_bytes());
    }
    for line in &lines[1..] {
        let (key, value) = line
            .split_once('=')
            .unwrap_or_else(|| panic!("receipt field capture"));
        assert!((1..=64).contains(&key.len()) && (1..=1024).contains(&value.len()));
        assert!(
            key.as_bytes()[0].is_ascii_lowercase()
                && key
                    .bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
        );
        assert!(value.bytes().all(|b| (0x20..=0x7e).contains(&b)));
        for size in [key.len(), value.len()] {
            packet.extend_from_slice(&(size as u64).to_le_bytes());
        }
        packet.extend_from_slice(key.as_bytes());
        packet.extend_from_slice(value.as_bytes());
    }
    assert!(
        packet.len() <= HIA_LINK_RECEIPT_CAPACITY && receipt.len() <= HIA_LINK_RECEIPT_CAPACITY
    );
    let packet_digest = hia_sha256(&packet);
    let recipe = hia_archive_json(
        &directory.join(format!("{module}.json")),
        &hia_json_hash(&backend, &format!("recipe_{module}_sha256")),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-link-receipt-emission.v1\""),
        ("status", "\"built\""),
        ("backend", &mode),
        ("output_capacity", "65536"),
        ("source_unchanged", "true"),
        ("workspace_bytes", "0"),
    ] {
        hia_archive_expect(&recipe, key, expected);
    }
    hia_archive_expect(&recipe, "module", &format!("\"{module}\""));
    hia_archive_expect(&recipe, "version", &format!("\"v{version}\""));
    hia_archive_expect(&recipe, "field_count", &count.to_string());
    hia_archive_expect(&recipe, "packet_bytes", &packet.len().to_string());
    hia_archive_expect(&recipe, "output_bytes", &receipt.len().to_string());
    for (key, expected) in [
        ("build_report_sha256", link.value("build_report_sha256")),
        ("kernel_receipt_sha256", &kernel_digest),
        ("image_sha256", &image_digest),
        ("packet_sha256", &packet_digest),
        ("receipt_sha256", &hia_sha256(receipt)),
    ] {
        assert_eq!(hia_json_hash(&recipe, key), expected);
    }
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
        "native-link-receipt",
        module,
        &image_digest,
        &packet_digest,
        HIA_LINK_RECEIPT_CAPACITY,
    );
    let buffer = hia_checked(
        &calls.join(format!("{module}.output.bin")),
        &hia_json_hash(&recipe, "output_buffer_sha256"),
    );
    assert_eq!(buffer.len(), HIA_LINK_RECEIPT_CAPACITY);
    assert_eq!(buffer.get(..receipt.len()), Some(receipt));
    assert!(buffer[receipt.len()..].iter().all(|byte| *byte == 0xa5));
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
    hia_archive_expect(&invocation, "result_u64", &receipt.len().to_string());
    hia_archive_expect(&invocation, "core_u32", &receipt.len().to_string());
    hia_archive_expect(&invocation, "input_bytes", &packet.len().to_string());
    for key in ["input_sha256", "source_sha256"] {
        assert_eq!(hia_json_hash(&invocation, key), packet_digest);
    }
    for key in ["artifact_sha256", "image_sha256"] {
        assert_eq!(hia_json_hash(&invocation, key), image_digest);
    }
    assert_eq!(
        hia_json_hash(&invocation, "runner_sha256"),
        hia_json_hash(&selection, "observer_sha256")
    );
    assert_eq!(
        hia_json_hash(&invocation, "output_sha256"),
        hia_sha256(&buffer)
    );
    hia_archive_limits(&invocation, HIA_LINK_RECEIPT_CAPACITY, /*workspace*/ 0);
}
