// Distinct admission for the explicitly selected source-package CLI.
// Like the existing receipt, this binds captured artifacts and local source;
// it is not authentication against a malicious owner of the entire build.
const HIA_PRODUCER_MODE: &str = "native-selfhost-source-bundle-v1";

fn hia_admit_source_layout(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    producer: &str,
    compiler: &str,
) {
    let mode = "\"native-hia-source-package-layout-v1\"";
    hia_archive_expect(report, "source_package_framing", mode);
    hia_archive_expect(producer, "source_package_framing", mode);
    hia_archive_expect(producer, "legacy_package_called", "false");
    let directory = dir.join("native-source-layout");
    let backend = hia_archive_json(
        &directory.join("backend.json"),
        &hia_json_hash(report, "native_source_layout_receipt_sha256"),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-source-layout-backend.v1\""),
        ("status", "\"built\""),
        ("backend", mode),
        ("inputs_unchanged", "true"),
        ("runtime_python", "true"),
        ("legacy_package_called", "false"),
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
        ("budget_maximum_members", "128"),
        ("budget_maximum_member_bytes", "1048576"),
        ("budget_maximum_package_bytes", "67108864"),
    ] {
        hia_archive_expect(&backend, key, expected);
    }
    assert_eq!(hia_json_hash(&backend, "compiler_sha256"), compiler);
    for (key, path) in [
        ("layout_driver_sha256", "native_source_layout_backend.py"),
        ("layout_cargo_helper_sha256", "cargo_native_producer.rs"),
        (
            "layout_selection_sha256",
            "native_source_layout.selection.json",
        ),
        (
            "layout_source_sha256",
            "experimental/native_source_package_layout/layout.hepta",
        ),
        (
            "layout_contract_sha256",
            "experimental/native_source_package_layout/contract.json",
        ),
    ] {
        hia_checked(&root.join(path), &hia_json_hash(&backend, key));
    }
    let selection_digest = hia_json_hash(&backend, "layout_selection_sha256");
    let selection = hia_archive_json(&directory.join("selection.json"), &selection_digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-source-layout-selection.v1\""),
        ("backend", mode),
        ("image_format", "\"flat-x86-64\""),
    ] {
        hia_archive_expect(&selection, key, expected);
    }
    assert_eq!(hia_json_hash(&selection, "compiler_sha256"), compiler);
    let lock = hia_archive_json(
        &root.join("toolchain.json"),
        &hia_json_hash(report, "toolchain_lock_sha256"),
    );
    hia_archive_expect(&selection, "revision", &hia_json_field(&lock, "revision"));
    hia_archive_expect(&backend, "revision", &hia_json_field(&lock, "revision"));
    for (key, path) in [
        ("observer_sha256", "observer.py"),
        ("observer_driver_sha256", "observer-driver.py"),
    ] {
        assert_eq!(hia_json_hash(&backend, key), hia_json_hash(&selection, key));
        hia_checked(&directory.join(path), &hia_json_hash(&selection, key));
    }
    assert_eq!(
        hia_json_hash(&selection, "source_sha256"),
        hia_json_hash(&backend, "layout_source_sha256")
    );
    assert_eq!(
        hia_json_hash(&selection, "contract_sha256"),
        hia_json_hash(&backend, "layout_contract_sha256")
    );
    let kernel_digest = hia_json_hash(&backend, "kernel_receipt_sha256");
    assert_eq!(
        hia_json_hash(producer, "source_layout_kernel_receipt_sha256"),
        kernel_digest
    );
    let kernel = hia_archive_json(&directory.join("kernel.json"), &kernel_digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-source-layout-kernel.v1\""),
        ("status", "\"built\""),
        ("backend", mode),
        ("image_format", "\"flat-x86-64\""),
        ("auxiliary", "\"native_source_layout_kernel\""),
        ("source_unchanged", "true"),
        ("ld_invoked", "false"),
        ("whole_native_delivery_qualified", "false"),
        ("bootstrap", "\"this build's actual locked B1/B2/B3\""),
    ] {
        hia_archive_expect(&kernel, key, expected);
    }
    assert_eq!(hia_json_hash(&kernel, "compiler_sha256"), compiler);
    let object_digest = hia_json_hash(&selection, "kernel_object_sha256");
    let image_digest = hia_json_hash(&selection, "kernel_image_sha256");
    assert_eq!(hia_json_hash(&kernel, "object_sha256"), object_digest);
    assert_eq!(
        hia_json_hash(&backend, "kernel_object_sha256"),
        object_digest
    );
    assert_eq!(hia_json_hash(&kernel, "image_sha256"), image_digest);
    assert_eq!(hia_json_hash(&backend, "kernel_image_sha256"), image_digest);
    assert_eq!(
        hia_json_hash(producer, "source_layout_image_sha256"),
        image_digest
    );
    let object = hia_checked(&directory.join("bootstrap-kernel.o"), &object_digest);
    assert_eq!(
        hia_checked(&dir.join("native_source_layout_kernel.o"), &object_digest),
        object
    );
    let image = hia_checked(&directory.join("kernel.image.bin"), &image_digest);
    assert_eq!(hia_object_text(&object, "f0"), image);
    hia_archive_expect(&kernel, "image_bytes", &image.len().to_string());
    let source = hia_checked(
        &root.join("experimental/native_source_package_layout/layout.hepta"),
        &hia_json_hash(&selection, "source_sha256"),
    );
    let body = source
        .strip_prefix(b"hia-asm.v1 hepta.hia.program.v9 codex_native_source_package_layout\n")
        .unwrap_or_else(|| panic!("source layout HIA source header"));
    let mut prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n".to_vec();
    prepared.extend_from_slice(body);
    let prepared_digest = hia_sha256(&prepared);
    assert_eq!(
        hia_json_hash(&kernel, "source_sha256"),
        hia_json_hash(&selection, "source_sha256")
    );
    assert_eq!(
        hia_json_hash(&kernel, "prepared_source_sha256"),
        prepared_digest
    );
    for path in [
        directory.join("bootstrap-kernel.input.bin"),
        dir.join("native_source_layout_kernel.input.bin"),
    ] {
        assert_eq!(hia_checked(&path, &prepared_digest), prepared);
    }
    let bootstrap = hia_archive_json(
        &directory.join("bootstrap-compilation.json"),
        &hia_json_hash(&kernel, "compilation_sha256"),
    );
    for (key, expected) in [
        ("case", "\"bootstrap-kernel\""),
        ("status", "\"returned\""),
        ("abi_status", "0"),
        ("source_unchanged", "true"),
        ("forbidden_compiler_modules_loaded", "[]"),
        ("format", "\"flat-x86-64\""),
    ] {
        hia_archive_expect(&bootstrap, key, expected);
    }
    assert_eq!(hia_json_hash(&bootstrap, "artifact_sha256"), compiler);
    assert_eq!(hia_json_hash(&bootstrap, "input_sha256"), prepared_digest);
    assert_eq!(hia_json_hash(&bootstrap, "produced_sha256"), object_digest);
    assert_eq!(
        hia_json_hash(&bootstrap, "runner_sha256"),
        hia_json_hash(&selection, "observer_sha256")
    );
    hia_archive_expect(&bootstrap, "input_bytes", &prepared.len().to_string());
    hia_archive_expect(&bootstrap, "produced_bytes", &object.len().to_string());
    hia_archive_limits(&bootstrap, 1048576, 1048576);
    let batch = hia_archive_json(
        &directory.join("batch.json"),
        &hia_json_hash(&backend, "batch_receipt_sha256"),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-source-layout-batch.v1\""),
        ("status", "\"built\""),
        ("auxiliary", "\"native_source_layout_kernel\""),
        ("bootstrap_object_equal", "true"),
    ] {
        hia_archive_expect(&batch, key, expected);
    }
    let producer_digest = hia_json_hash(report, "native_producer_receipt_sha256");
    assert_eq!(
        hia_json_hash(&batch, "native_producer_receipt_sha256"),
        producer_digest
    );
    assert_eq!(hia_json_hash(&batch, "object_sha256"), object_digest);
    assert_eq!(
        hia_json_hash(&batch, "prepared_source_sha256"),
        prepared_digest
    );
    hia_archive_expect(&batch, "object_bytes", &object.len().to_string());
    let compilation = hia_archive_json(
        &directory.join("batch-compilation.json"),
        &hia_json_hash(&batch, "compilation_sha256"),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-source-compilation.v1\""),
        ("case", "\"native_source_layout_kernel\""),
        ("status", "\"produced\""),
        ("transport", "\"sealed-native-source-cli\""),
        ("source_unchanged", "true"),
    ] {
        hia_archive_expect(&compilation, key, expected);
    }
    assert_eq!(
        hia_json_hash(&compilation, "producer_receipt_sha256"),
        producer_digest
    );
    assert_eq!(hia_json_hash(&compilation, "compiler_sha256"), compiler);
    assert_eq!(hia_json_hash(&compilation, "input_sha256"), prepared_digest);
    assert_eq!(
        hia_json_hash(&compilation, "source_sha256"),
        prepared_digest
    );
    assert_eq!(
        hia_json_hash(&compilation, "produced_sha256"),
        object_digest
    );
    hia_archive_expect(&compilation, "input_bytes", &prepared.len().to_string());
    hia_archive_expect(&compilation, "produced_bytes", &object.len().to_string());
    let recipe_digest = hia_json_hash(&backend, "package_recipe_sha256");
    assert_eq!(
        hia_json_hash(report, "native_source_layout_recipe_sha256"),
        recipe_digest
    );
    assert_eq!(
        hia_json_hash(producer, "source_layout_recipe_sha256"),
        recipe_digest
    );
    let recipe = hia_archive_json(&directory.join("package.json"), &recipe_digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-source-layout-emission.v1\""),
        ("status", "\"built\""),
        ("backend", mode),
        ("source_unchanged", "true"),
        ("abi_status", "0"),
        ("workspace_bytes", "0"),
        ("legacy_package_called", "false"),
    ] {
        hia_archive_expect(&recipe, key, expected);
    }
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        kernel_digest
    );
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), image_digest);
    let package_digest = hia_json_hash(producer, "source_package_sha256");
    assert_eq!(
        hia_json_hash(&backend, "source_package_sha256"),
        package_digest
    );
    assert_eq!(
        hia_json_hash(&recipe, "source_package_sha256"),
        package_digest
    );
    let wire = hia_checked(
        &dir.join("native-producer/sources.hiapack"),
        &package_digest,
    );
    hia_archive_expect(&recipe, "source_package_bytes", &wire.len().to_string());
    hia_archive_expect(&backend, "source_package_bytes", &wire.len().to_string());
    let calls = directory.join("calls");
    let packet_digest = hia_json_hash(&recipe, "metadata_sha256");
    let packet = hia_checked(&calls.join("package.input.bin"), &packet_digest);
    let layout_digest = hia_json_hash(&recipe, "layout_sha256");
    let layout = hia_checked(&directory.join("layout.bin"), &layout_digest);
    assert_eq!(
        hia_checked(&calls.join("package.output.bin"), &layout_digest),
        layout
    );
    let count = hia_source_layout_wire(dir, &packet, &layout, &wire);
    for text in [&backend, &recipe] {
        hia_archive_expect(text, "member_count", &count.to_string());
    }
    hia_archive_expect(&recipe, "metadata_bytes", &packet.len().to_string());
    hia_archive_expect(&recipe, "layout_bytes", &layout.len().to_string());
    hia_archive_expect(&recipe, "output_capacity", &layout.len().to_string());
    let request = hia_checked(
        &calls.join("package.request.json"),
        &hia_json_hash(&recipe, "request_sha256"),
    );
    hia_observer_request(
        &request,
        "native-source-layout",
        "package",
        &image_digest,
        &packet_digest,
        layout.len(),
    );
    let invocation = hia_archive_json(
        &calls.join("package.receipt.json"),
        &hia_json_hash(&recipe, "invocation_sha256"),
    );
    for (key, expected) in [
        ("case", "\"package\""),
        ("status", "\"returned\""),
        ("abi_status", "0"),
        ("return_encoding", "\"zero-extended-u32\""),
        ("source_unchanged", "true"),
        ("forbidden_compiler_modules_loaded", "[]"),
        ("format", "\"flat-x86-64\""),
    ] {
        hia_archive_expect(&invocation, key, expected);
    }
    for key in ["result_u64", "core_u32"] {
        hia_archive_expect(&invocation, key, &layout.len().to_string());
    }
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
    assert_eq!(hia_json_hash(&invocation, "output_sha256"), layout_digest);
    hia_archive_limits(&invocation, layout.len(), 0);
}

fn hia_source_layout_wire(
    dir: &std::path::Path,
    metadata: &[u8],
    layout: &[u8],
    wire: &[u8],
) -> usize {
    fn word(raw: &[u8], at: usize) -> usize {
        let bytes: [u8; 8] = raw
            .get(at..at + 8)
            .unwrap_or_else(|| panic!("layout word extent"))
            .try_into()
            .unwrap();
        usize::try_from(u64::from_le_bytes(bytes)).unwrap_or_else(|_| panic!("layout host extent"))
    }
    assert!(metadata.len() >= 32 && layout.len() >= 32 && (24..=67108864).contains(&wire.len()));
    let count = word(metadata, 8);
    assert!(
        (1..=128).contains(&count),
        "original source package member bound"
    );
    assert_eq!(word(metadata, 0), 1);
    assert_eq!(word(metadata, 16), 0);
    assert_eq!(word(metadata, 24), 0);
    assert_eq!(metadata.len(), 32 + 160 * count);
    assert_eq!(layout.len(), 32 + 192 * count);
    assert_eq!(&layout[..24], &wire[..24]);
    assert_eq!(&wire[..8], b"HIAREL01");
    assert_eq!(word(wire, 8), count);
    assert_eq!(word(wire, 16), 0);
    assert_eq!(word(layout, 24), wire.len());
    let mut covered = 24;
    let mut names = std::collections::BTreeSet::new();
    for i in 0..count {
        let input = &metadata[32 + 160 * i..32 + 160 * (i + 1)];
        let output = &layout[32 + 192 * i..32 + 192 * (i + 1)];
        assert_eq!(word(input, 0), 1);
        assert_eq!(word(input, 8), 1);
        let name_bytes = word(input, 16);
        let source_bytes = word(input, 24);
        assert!((1..=117).contains(&name_bytes) && (1..=1048576).contains(&source_bytes));
        let name = &input[32..32 + name_bytes];
        assert!(
            name[0].is_ascii_lowercase()
                && name
                    .iter()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || *b == b'_')
        );
        assert!(input[32 + name_bytes..].iter().all(|b| *b == 0));
        assert_eq!(word(output, 0), covered);
        let start = word(output, 8);
        assert_eq!(word(output, 16), source_bytes);
        assert_eq!(word(output, 24), name_bytes + 6);
        assert_eq!(start, covered + 24 + name_bytes + 6);
        let end = start
            .checked_add(source_bytes)
            .unwrap_or_else(|| panic!("source extent overflow"));
        assert!(end <= wire.len());
        assert_eq!(word(output, 32), name_bytes + 6);
        assert_eq!(word(output, 40), 256);
        assert_eq!(word(output, 48), source_bytes);
        assert_eq!(&output[56..56 + name_bytes], name);
        assert_eq!(&output[56 + name_bytes..62 + name_bytes], b".hepta");
        assert!(output[62 + name_bytes..].iter().all(|b| *b == 0));
        assert_eq!(&wire[covered..start], &output[32..62 + name_bytes]);
        let name = std::str::from_utf8(name).unwrap();
        assert!(
            names.insert(name.to_owned()),
            "source layout duplicate module"
        );
        let source = &wire[start..end];
        assert_eq!(
            hia_checked(&dir.join(format!("{name}.input.bin")), &hia_sha256(source)),
            source
        );
        covered = end;
    }
    assert_eq!(
        covered,
        wire.len(),
        "source layout complete ordered coverage"
    );
    assert!(
        names.contains("native_source_layout_kernel"),
        "native layout self-inclusion"
    );
    count
}

fn hia_json_hash(text: &str, key: &str) -> String {
    let value = hia_json_field(text, key);
    let value = value
        .strip_prefix('"')
        .and_then(|s| s.strip_suffix('"'))
        .unwrap_or_else(|| panic!("quoted producer hash {key}"));
    assert!(
        value.len() == 64
            && value
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "invalid producer hash {key}"
    );
    value.to_owned()
}

fn hia_admit_producer(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    mode: &str,
    compiler: &str,
) {
    hia_checked(
        &root.join("cargo_native_producer.rs"),
        &hia_json_hash(report, "producer_cargo_helper_sha256"),
    );
    let schema = if hia_json_field(report, "schema") == "\"codex.hia.native-build.v6\"" {
        assert!(
            mode == "native-selfhost" || mode == HIA_PRODUCER_MODE,
            "unknown producer mode"
        );
        hia_archive_expect(
            report,
            "shared_linking",
            "\"native-hia-elf-shared-stream-v1\"",
        );
        assert!(
            matches!(
                hia_json_field(report, "object_naming").as_str(),
                "\"gnu-objcopy-f0\"" | "\"native-hia-elf-name-v2\""
            ),
            "v6 naming selection"
        );
        assert!(
            matches!(
                hia_json_field(report, "archive_backend").as_str(),
                "\"gnu-ar-crsD\"" | "\"native-hia-ar-v1\""
            ),
            "v6 archive selection"
        );
        "\"codex.hia.native-build.v6\""
    } else if hia_json_field(report, "schema") == "\"codex.hia.native-build.v5\"" {
        assert!(
            mode == "native-selfhost" || mode == HIA_PRODUCER_MODE,
            "unknown producer mode"
        );
        assert_eq!(
            hia_json_field(report, "object_naming"),
            "\"native-hia-elf-name-v2\""
        );
        assert!(
            matches!(
                hia_json_field(report, "archive_backend").as_str(),
                "\"gnu-ar-crsD\"" | "\"native-hia-ar-v1\""
            ),
            "unknown v5 archive backend"
        );
        "\"codex.hia.native-build.v5\""
    } else if hia_json_field(report, "schema") == "\"codex.hia.native-build.v3\"" {
        assert!(
            mode == "native-selfhost" || mode == HIA_PRODUCER_MODE,
            "unknown producer mode"
        );
        assert_eq!(
            hia_json_field(report, "archive_backend"),
            "\"native-hia-ar-v1\""
        );
        "\"codex.hia.native-build.v3\""
    } else if mode == "native-selfhost" {
        "\"codex.hia.native-build.v1\""
    } else {
        assert_eq!(mode, HIA_PRODUCER_MODE, "unknown producer mode");
        "\"codex.hia.native-build.v2\""
    };
    assert_eq!(
        hia_json_field(report, "schema"),
        schema,
        "build schema/mode disagreement"
    );
    let native_layout = report
        .lines()
        .any(|line| line.starts_with("  \"source_package_framing\":"));
    if mode == "native-selfhost" {
        assert!(
            !native_layout,
            "source layout requires a source producer batch"
        );
        return;
    }
    let native_launcher = hia_json_field(report, "object_naming") == "\"native-hia-elf-name-v2\"";
    let directory = dir.join("native-producer");
    let raw = hia_checked(
        &directory.join("producer-receipt.json"),
        &hia_json_hash(report, "native_producer_receipt_sha256"),
    );
    let receipt = std::str::from_utf8(&raw).unwrap_or_else(|_| panic!("producer receipt UTF8"));
    for (key, value) in [
        (
            "schema",
            if native_layout {
                "\"codex.hia.native-source-producer.v6\""
            } else if native_launcher {
                "\"codex.hia.native-source-producer.v5\""
            } else {
                "\"codex.hia.native-source-producer.v2\""
            },
        ),
        ("status", "\"built\""),
        ("build_mode", "\"native-selfhost-source-bundle-v1\""),
        ("budget_profile", "\"linux-x86_64-selfhost-disposable-v1\""),
        ("returncode", "0"),
        ("stderr_bytes", "0"),
        ("seals", "15"),
        ("inputs_unchanged", "true"),
        ("runtime_python", "false"),
        ("whole_native_delivery_qualified", "false"),
        ("budget_cpu_seconds", "10"),
        ("budget_address_bytes", "268435456"),
        ("budget_stack_bytes", "8388608"),
        ("budget_file_bytes", "16777216"),
        ("budget_descriptors", "32"),
        ("budget_core_bytes", "0"),
        ("budget_core_dumpable", "false"),
        ("budget_wall_seconds", "20"),
        ("budget_member_output_capacity", "1048576"),
        ("budget_compiler_workspace_bytes", "1048576"),
    ] {
        assert_eq!(
            hia_json_field(receipt, key),
            value,
            "producer admission {key}"
        );
    }
    if native_layout {
        assert!(
            native_launcher,
            "source layout requires native startup selection"
        );
        hia_admit_source_layout(root, dir, report, receipt, compiler);
    } else {
        assert!(
            !receipt.lines().any(|line| {
                line.starts_with("  \"source_package_framing\":")
                    || line.starts_with("  \"source_layout_")
                    || line.starts_with("  \"legacy_package_called\":")
            }),
            "legacy source producer claims native layout evidence"
        );
    }
    if native_launcher {
        hia_archive_expect(
            receipt,
            "startup_object_backend",
            "\"native-hia-elf-remainders-v1\"",
        );
        hia_archive_expect(receipt, "runtime_startup_assembler", "false");
        hia_archive_expect(receipt, "startup_commands", "[]");
        let budget_object = hia_checked(
            &directory.join("budget.o"),
            &hia_json_hash(receipt, "budget_object_sha256"),
        );
        assert_eq!(budget_object.len(), 960, "native startup object extent");
        let budget_recipe = hia_archive_json(
            &dir.join("native-elf-remainders/budget_object.json"),
            &hia_json_hash(receipt, "budget_object_recipe_sha256"),
        );
        for (key, expected) in [
            ("schema", "\"codex.hia.native-elf-remainder-emission.v5\""),
            ("operation", "\"budget_object\""),
            ("backend", "\"native-hia-elf-remainders-v1\""),
            ("relative_output", "\"native-producer/budget.o\""),
            ("assembler_invoked", "false"),
        ] {
            hia_archive_expect(&budget_recipe, key, expected);
        }
        assert_eq!(
            hia_json_hash(&budget_recipe, "product_sha256"),
            hia_sha256(&budget_object),
            "producer startup object differs from its native recipe"
        );
        hia_archive_expect(
            receipt,
            "startup_text_backend",
            "\"native-hia-elf-remainders-v1\"",
        );
        let _ = hia_json_hash(receipt, "launcher_text_recipe_sha256");
        hia_archive_expect(
            receipt,
            "entry_packing_backend",
            "\"native-hia-producer-entry-window-v1\"",
        );
        let _ = hia_json_hash(receipt, "entry_packing_recipe_sha256");
    } else {
        assert!(
            !receipt
                .lines()
                .any(|line| line.starts_with("  \"startup_text_backend\":")
                    || line.starts_with("  \"startup_object_backend\":")
                    || line.starts_with("  \"budget_object_recipe_sha256\":")
                    || line.starts_with("  \"budget_object_sha256\":")
                    || line.starts_with("  \"runtime_startup_assembler\":")
                    || line.starts_with("  \"launcher_text_recipe_sha256\":")
                    || line.starts_with("  \"entry_packing_")),
            "legacy producer claims native launcher evidence"
        );
    }
    assert_eq!(
        hia_json_hash(receipt, "compiler_sha256"),
        compiler,
        "producer compiler identity"
    );
    for (key, file) in [
        ("producer_driver_sha256", "native_source_producer.py"),
        ("producer_budget_driver_sha256", "native_producer_budget.py"),
        ("producer_budget_source_sha256", "native_producer_budget.S"),
        ("producer_cargo_helper_sha256", "cargo_native_producer.rs"),
    ] {
        hia_checked(&root.join(file), &hia_json_hash(receipt, key));
    }
    for (key, file) in [
        ("config_sha256", "selection.json"),
        ("producer_sha256", "producer.elf"),
        ("producer_manifest_sha256", "manifest.json"),
        ("cold_report_sha256", "cold.json"),
        ("execution_image_sha256", "execution.elf"),
        ("source_package_sha256", "sources.hiapack"),
        ("result_sha256", "result.hiapack"),
    ] {
        hia_checked(&directory.join(file), &hia_json_hash(receipt, key));
    }
    let raw = hia_checked(
        &directory.join("manifest.json"),
        &hia_json_hash(receipt, "producer_manifest_sha256"),
    );
    let manifest = std::str::from_utf8(&raw).unwrap_or_else(|_| panic!("producer manifest UTF8"));
    assert_eq!(
        hia_json_field(manifest, "status"),
        "\"NATIVE_SOURCE_BUILDER_BUILT\""
    );
    assert_eq!(hia_json_hash(manifest, "compiler_sha256"), compiler);
    assert_eq!(
        hia_json_hash(manifest, "executable_sha256"),
        hia_json_hash(receipt, "producer_sha256")
    );
    assert_eq!(
        hia_json_hash(manifest, "cold_report_sha256"),
        hia_json_hash(receipt, "cold_report_sha256")
    );
    let raw = hia_checked(
        &directory.join("cold.json"),
        &hia_json_hash(receipt, "cold_report_sha256"),
    );
    let cold = std::str::from_utf8(&raw).unwrap_or_else(|_| panic!("producer cold receipt UTF8"));
    assert_eq!(
        hia_json_field(cold, "status"),
        "\"COLD_SELFHOST_REPLAY_PASS\""
    );
}
