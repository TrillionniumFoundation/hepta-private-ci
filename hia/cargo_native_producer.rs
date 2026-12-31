// Distinct admission for the explicitly selected source-package CLI.
// Like the existing receipt, this binds captured artifacts and local source;
// it is not authentication against a malicious owner of the entire build.
const HIA_PRODUCER_MODE: &str = "native-selfhost-source-bundle-v1";
include!("cargo_native_source_batches.rs");
include!("cargo_native_source_transport.rs");

fn hia_admit_source_layout(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    producer: &str,
    compiler: &str,
) {
    let mode = "\"native-hia-source-package-layout-v1\"";
    let complete =
        hia_json_field(producer, "schema") == "\"codex.hia.native-source-producer-batches.v2\"";
    hia_archive_expect(report, "source_package_framing", mode);
    hia_archive_expect(producer, "source_package_framing", mode);
    hia_archive_expect(producer, "legacy_package_called", "false");
    let directory = dir.join("native-source-layout");
    let backend = hia_archive_json(
        &directory.join("backend.json"),
        &hia_json_hash(report, "native_source_layout_receipt_sha256"),
    );
    for (key, expected) in [
        (
            "schema",
            if complete {
                "\"codex.hia.native-source-layout-backend-batches.v1\""
            } else {
                "\"codex.hia.native-source-layout-backend.v1\""
            },
        ),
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
            "layout_transport_driver_sha256",
            "experimental/native_source_package_layout/transport_execute.py",
        ),
        (
            "layout_transport_observer_sha256",
            "experimental/native_source_package_layout/transport_child.py",
        ),
        (
            "layout_transport_admission_sha256",
            "native_source_transport_admission.py",
        ),
        (
            "layout_transport_cargo_helper_sha256",
            "cargo_native_source_transport.rs",
        ),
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
    if complete {
        hia_admit_source_layout_batches(root, dir, producer, &backend, &selection, &recipe);
        return;
    }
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
    let wire = hia_producer_pack_checked(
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
    let count = hia_source_layout_wire(
        dir, &packet, &layout, &wire, /*require_auxiliary*/ true,
    );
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
    hia_admit_source_transport(
        root,
        dir,
        "native-source-layout",
        &selection,
        &recipe,
        &layout,
        &wire,
    );
}

fn hia_source_layout_wire(
    dir: &std::path::Path,
    metadata: &[u8],
    layout: &[u8],
    wire: &[u8],
    require_auxiliary: bool,
) -> usize {
    fn word(raw: &[u8], at: usize) -> usize {
        let bytes: [u8; 8] = raw
            .get(at..at + 8)
            .unwrap_or_else(|| panic!("layout word extent"))
            .try_into()
            .unwrap_or_else(|error| {
                panic!("called `Result::unwrap()` on an `Err` value: {error:?}")
            });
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
        let name = std::str::from_utf8(name).unwrap_or_else(|error| {
            panic!("called `Result::unwrap()` on an `Err` value: {error:?}")
        });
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
        !require_auxiliary || names.contains("native_source_layout_kernel"),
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
        &root.join("cargo_native_link_receipt.rs"),
        &hia_json_hash(report, "receipt_cargo_helper_sha256"),
    );
    hia_checked(
        &root.join("cargo_native_fd_link_receipt.rs"),
        &hia_json_hash(report, "fd_receipt_cargo_helper_sha256"),
    );
    hia_checked(
        &root.join("cargo_native_producer.rs"),
        &hia_json_hash(report, "producer_cargo_helper_sha256"),
    );
    hia_checked(
        &root.join("cargo_native_source_batches.rs"),
        &hia_json_hash(report, "producer_native_batches_cargo_helper_sha256"),
    );
    hia_checked(
        &root.join("cargo_native_source_transport.rs"),
        &hia_json_hash(report, "producer_source_transport_cargo_helper_sha256"),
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
    if matches!(
        hia_json_field(receipt, "schema").as_str(),
        "\"codex.hia.native-source-producer-batches.v1\""
            | "\"codex.hia.native-source-producer-batches.v2\""
    ) {
        let native =
            hia_json_field(receipt, "schema") == "\"codex.hia.native-source-producer-batches.v2\"";
        assert_eq!(
            native, native_launcher,
            "source batch native startup selection differs"
        );
        assert!(
            !native_layout || native,
            "source batch native layout selection differs"
        );
        hia_admit_producer_batches(root, dir, report, receipt, compiler);
    } else {
        hia_admit_producer_leaf(
            root, dir, report, receipt, compiler, /*native_context*/ None,
        );
    }
}

fn hia_admit_producer_leaf(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    receipt: &str,
    compiler: &str,
    native_context: Option<&std::path::Path>,
) {
    let native_layout = report
        .lines()
        .any(|line| line.starts_with("  \"source_package_framing\":"));
    let native_launcher = hia_json_field(report, "object_naming") == "\"native-hia-elf-name-v2\"";
    let directory = dir.join("native-producer");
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
        if native_context.is_none() {
            hia_admit_source_layout(root, dir, report, receipt, compiler);
        }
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
            &native_context
                .unwrap_or(dir)
                .join("native-elf-remainders/budget_object.json"),
            &hia_json_hash(receipt, "budget_object_recipe_sha256"),
        );
        for (key, expected) in [
            ("schema", "\"codex.hia.native-elf-remainder-emission.v6\""),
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
        ("producer_batches_driver_sha256", "native_source_batches.py"),
        ("producer_startup_driver_sha256", "native_source_startup.py"),
        (
            "producer_layout_batches_driver_sha256",
            "native_source_layout_batches.py",
        ),
        (
            "producer_native_batches_cargo_helper_sha256",
            "cargo_native_source_batches.rs",
        ),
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
        let expected = hia_json_hash(receipt, key);
        if matches!(file, "sources.hiapack" | "result.hiapack") {
            hia_producer_pack_checked(&directory.join(file), &expected);
        } else {
            hia_checked(&directory.join(file), &expected);
        }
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

// These receipts use the same canonical indent=2 representation as the existing
// Cargo gate. Containers keep that representation and reject duplicate root keys.
fn hia_producer_fields(text: &str) -> std::collections::BTreeSet<String> {
    let mut fields = std::collections::BTreeSet::new();
    for line in text.lines() {
        if let Some(field) = line.strip_prefix("  \"") {
            let (key, _) = field
                .split_once("\": ")
                .unwrap_or_else(|| panic!("producer JSON field syntax"));
            assert!(!key.is_empty() && key.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_'));
            assert!(
                fields.insert(key.to_owned()),
                "duplicate producer root field"
            );
        }
    }
    fields
}

fn hia_producer_container(text: &str, key: &str, open: char, close: char) -> String {
    let marker = hia_json_field(text, key);
    if marker == format!("{open}{close}") {
        return marker;
    }
    assert_eq!(marker, open.to_string(), "producer container {key}");
    let lines: Vec<_> = text.lines().collect();
    let prefix = format!("  \"{key}\": {open}");
    let begin = lines
        .iter()
        .position(|line| *line == prefix)
        .unwrap_or_else(|| panic!("producer container start"));
    let end_marker = format!("  {close}");
    let end_comma = format!("  {close},");
    let end = (begin + 1..lines.len())
        .find(|index| lines[*index] == end_marker || lines[*index] == end_comma)
        .unwrap_or_else(|| panic!("producer container end"));
    let body: Vec<_> = lines[begin + 1..end]
        .iter()
        .map(|line| {
            line.strip_prefix("  ")
                .unwrap_or_else(|| panic!("producer container indentation"))
        })
        .collect();
    format!("{open}\n{}\n{close}", body.join("\n"))
}

fn hia_producer_strings(text: &str, key: &str) -> Vec<String> {
    let block = hia_producer_container(text, key, '[', ']');
    if block == "[]" {
        return Vec::new();
    }
    let lines: Vec<_> = block.lines().collect();
    lines[1..lines.len() - 1]
        .iter()
        .enumerate()
        .map(|(index, line)| {
            let value = line
                .strip_prefix("  ")
                .unwrap_or_else(|| panic!("producer array indentation"));
            let value = if index + 1 < lines.len() - 2 {
                value
                    .strip_suffix(',')
                    .unwrap_or_else(|| panic!("producer array comma"))
            } else {
                value
            };
            let value = value
                .strip_prefix('"')
                .and_then(|value| value.strip_suffix('"'))
                .unwrap_or_else(|| panic!("producer array string"));
            assert!(
                value
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'_'),
                "producer array token"
            );
            value.to_owned()
        })
        .collect()
}

fn hia_producer_number(text: &str, key: &str) -> u64 {
    let value = hia_json_field(text, key);
    assert!(
        !value.is_empty()
            && value.bytes().all(|b| b.is_ascii_digit())
            && (value == "0" || !value.starts_with('0')),
        "producer integer {key}"
    );
    value
        .parse()
        .unwrap_or_else(|_| panic!("producer integer overflow {key}"))
}

fn hia_producer_object(rows: &std::collections::BTreeMap<String, String>) -> String {
    if rows.is_empty() {
        return "{}".to_owned();
    }
    let fields: Vec<_> = rows
        .iter()
        .map(|(key, value)| {
            assert!(!key.is_empty() && key.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_'));
            format!("  \"{key}\": {}", value.replace('\n', "\n  "))
        })
        .collect();
    format!("{{\n{}\n}}", fields.join(",\n"))
}

// Official preparation writes compact JSON. Normalize only this closed
// string/object selection grammar for the existing receipt readers; callers
// still hash the original bytes and check every root/role field and value.
fn hia_producer_selection_json(text: &str) -> String {
    struct Selection<'a> {
        bytes: &'a [u8],
        at: usize,
    }

    impl Selection<'_> {
        fn whitespace(&mut self) {
            while matches!(self.bytes.get(self.at), Some(b' ' | b'\t' | b'\r' | b'\n')) {
                self.at += 1;
            }
        }

        fn take(&mut self, expected: u8) {
            self.whitespace();
            assert_eq!(
                self.bytes.get(self.at),
                Some(&expected),
                "producer selection syntax"
            );
            self.at += 1;
        }

        fn string(&mut self) -> String {
            self.whitespace();
            let start = self.at;
            self.take(b'"');
            loop {
                match *self
                    .bytes
                    .get(self.at)
                    .unwrap_or_else(|| panic!("unterminated producer selection string"))
                {
                    b'"' => {
                        self.at += 1;
                        return std::str::from_utf8(&self.bytes[start..self.at])
                            .unwrap_or_else(|error| {
                                panic!("producer selection string UTF8: {error:?}")
                            })
                            .to_owned();
                    }
                    b'\\' => {
                        self.at += 1;
                        match *self
                            .bytes
                            .get(self.at)
                            .unwrap_or_else(|| panic!("producer selection escape"))
                        {
                            b'"' | b'\\' | b'/' | b'b' | b'f' | b'n' | b'r' | b't' => self.at += 1,
                            b'u' => {
                                self.at += 1;
                                for _ in 0..4 {
                                    assert!(
                                        self.bytes.get(self.at).is_some_and(u8::is_ascii_hexdigit),
                                        "producer selection Unicode escape"
                                    );
                                    self.at += 1;
                                }
                            }
                            _ => panic!("invalid producer selection escape"),
                        }
                    }
                    0..=31 => panic!("producer selection string control byte"),
                    _ => self.at += 1,
                }
            }
        }

        fn object(&mut self, depth: usize) -> String {
            assert!(depth <= 1, "producer selection nesting");
            self.take(b'{');
            self.whitespace();
            let mut rows = std::collections::BTreeMap::new();
            if self.bytes.get(self.at) == Some(&b'}') {
                self.at += 1;
                return hia_producer_object(&rows);
            }
            loop {
                let quoted = self.string();
                let key = &quoted[1..quoted.len() - 1];
                assert!(
                    !key.is_empty() && key.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_'),
                    "producer selection key"
                );
                self.take(b':');
                self.whitespace();
                let value = match self.bytes.get(self.at) {
                    Some(b'"') => self.string(),
                    Some(b'{') => self.object(depth + 1),
                    _ => panic!("producer selection value type"),
                };
                assert!(
                    rows.insert(key.to_owned(), value).is_none(),
                    "duplicate producer selection field"
                );
                assert!(
                    rows.len() <= if depth == 0 { 4 } else { 2 },
                    "producer selection field count"
                );
                self.whitespace();
                match self.bytes.get(self.at) {
                    Some(b'}') => {
                        self.at += 1;
                        return hia_producer_object(&rows);
                    }
                    Some(b',') => self.at += 1,
                    _ => panic!("producer selection member separator"),
                }
            }
        }
    }

    let mut parser = Selection {
        bytes: text.as_bytes(),
        at: 0,
    };
    let normalized = parser.object(0);
    parser.whitespace();
    assert_eq!(
        parser.at,
        parser.bytes.len(),
        "trailing producer selection data"
    );
    normalized
}

fn hia_admit_producer_selection(text: &str, receipt: &str) {
    let config = hia_producer_selection_json(text);
    assert_eq!(
        hia_producer_fields(&config),
        ["schema", "producer", "manifest", "cold_report"]
            .into_iter()
            .map(str::to_owned)
            .collect()
    );
    hia_archive_expect(
        &config,
        "schema",
        "\"codex.hia.native-source-selection.v1\"",
    );
    for (role, key) in [
        ("producer", "producer_sha256"),
        ("manifest", "producer_manifest_sha256"),
        ("cold_report", "cold_report_sha256"),
    ] {
        let row = hia_producer_container(&config, role, '{', '}');
        assert_eq!(
            hia_producer_fields(&row),
            ["path", "sha256"].into_iter().map(str::to_owned).collect()
        );
        let path = hia_json_field(&row, "path");
        assert!(
            path.starts_with("\"/") && path.ends_with('"'),
            "absolute producer selection role"
        );
        assert_eq!(hia_json_hash(&row, "sha256"), hia_json_hash(receipt, key));
    }
}

fn hia_producer_pack_checked(path: &std::path::Path, expected: &str) -> Vec<u8> {
    use std::io::Read;
    const LIMIT: u64 = 64 * 1024 * 1024;
    println!("cargo:rerun-if-changed={}", path.display());
    let metadata = std::fs::symlink_metadata(path)
        .unwrap_or_else(|error| panic!("producer pack metadata: {error:?}"));
    assert!(
        metadata.is_file() && (24..=LIMIT).contains(&metadata.len()),
        "producer pack bound"
    );
    let mut raw = Vec::new();
    std::fs::File::open(path)
        .unwrap_or_else(|error| panic!("producer pack open: {error:?}"))
        .take(LIMIT + 1)
        .read_to_end(&mut raw)
        .unwrap_or_else(|error| panic!("producer pack read: {error:?}"));
    assert_eq!(
        raw.len() as u64,
        metadata.len(),
        "producer pack extent changed"
    );
    assert_eq!(hia_sha256(&raw), expected, "producer pack bytes changed");
    raw
}

fn hia_producer_unpack(raw: &[u8]) -> Vec<(String, Vec<u8>)> {
    fn word(raw: &[u8], at: usize) -> usize {
        let bytes: [u8; 8] = raw
            .get(
                at..at
                    .checked_add(8)
                    .unwrap_or_else(|| panic!("producer word extent")),
            )
            .unwrap_or_else(|| panic!("producer word bytes"))
            .try_into()
            .unwrap_or_else(|error| {
                panic!("called `Result::unwrap()` on an `Err` value: {error:?}")
            });
        usize::try_from(u64::from_le_bytes(bytes))
            .unwrap_or_else(|error| panic!("producer host extent: {error:?}"))
    }
    assert!(
        (24..=67108864).contains(&raw.len()) && &raw[..8] == b"HIAREL01",
        "producer package header"
    );
    let count = word(raw, 8);
    assert!(
        (1..=256).contains(&count) && word(raw, 16) == 0,
        "producer member count or reserved word"
    );
    let mut at = 24;
    let mut names = std::collections::BTreeSet::new();
    let mut rows = Vec::new();
    for _ in 0..count {
        let name_bytes = word(raw, at);
        let mode = word(raw, at + 8);
        let bytes = word(raw, at + 16);
        at += 24;
        assert!(
            (1..=127).contains(&name_bytes) && (1..=1048576).contains(&bytes) && mode == 256,
            "producer original member bounds"
        );
        let end_name = at
            .checked_add(name_bytes)
            .unwrap_or_else(|| panic!("producer name overflow"));
        let end = end_name
            .checked_add(bytes)
            .unwrap_or_else(|| panic!("producer data overflow"));
        let name = std::str::from_utf8(
            raw.get(at..end_name)
                .unwrap_or_else(|| panic!("producer name extent")),
        )
        .unwrap_or_else(|error| panic!("producer ASCII name: {error:?}"));
        assert!(
            name.as_bytes()[0].is_ascii_alphanumeric()
                && name
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b'-')),
            "producer member name"
        );
        assert!(names.insert(name.to_owned()), "duplicate producer member");
        rows.push((
            name.to_owned(),
            raw.get(end_name..end)
                .unwrap_or_else(|| panic!("producer member extent"))
                .to_vec(),
        ));
        at = end;
    }
    assert_eq!(at, raw.len(), "producer package trailing bytes");
    rows
}

fn hia_admit_producer_batches(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    receipt: &str,
    compiler: &str,
) {
    use std::collections::BTreeMap;
    use std::collections::BTreeSet;
    let directory = dir.join("native-producer");
    let fields = hia_producer_fields(receipt);
    let native =
        hia_json_field(receipt, "schema") == "\"codex.hia.native-source-producer-batches.v2\"";
    let native_layout = fields.contains("source_package_framing");
    for (key, value) in [
        (
            "schema",
            if native {
                "\"codex.hia.native-source-producer-batches.v2\""
            } else {
                "\"codex.hia.native-source-producer-batches.v1\""
            },
        ),
        ("status", "\"built\""),
        ("build_mode", "\"native-selfhost-source-bundle-v1\""),
        ("budget_profile", "\"linux-x86_64-selfhost-disposable-v1\""),
        (
            "batching_policy",
            "\"ordered-contiguous-original-package-bounds-v1\"",
        ),
        (
            "budget_scope",
            "\"one cumulative CPU and wall admission; original per-child and per-member bounds unchanged\"",
        ),
        ("returncode", "0"),
        ("stderr_bytes", "0"),
        ("seals", "15"),
        ("inputs_unchanged", "true"),
        ("runtime_python", "false"),
        ("whole_native_delivery_qualified", "false"),
    ] {
        hia_archive_expect(receipt, key, value);
    }
    assert_eq!(hia_json_hash(receipt, "compiler_sha256"), compiler);
    assert!(hia_producer_number(receipt, "cumulative_cpu_nanoseconds") <= 10_000_000_000);
    assert!(hia_producer_number(receipt, "cumulative_wall_nanoseconds") <= 20_000_000_000);
    assert!(
        native
            || !fields.iter().any(|key| key.starts_with("startup_")
                || key.starts_with("entry_packing_")
                || key.starts_with("source_layout_")
                || matches!(
                    key.as_str(),
                    "source_package_framing"
                        | "source_package_sha256"
                        | "result_sha256"
                        | "execution_image_sha256"
                        | "command"
                        | "legacy_package_called"
                )),
        "aggregate claims a single execution or unsupported native backend"
    );
    assert!(
        !["source_package_sha256", "result_sha256", "command"]
            .iter()
            .any(|key| fields.contains(*key)),
        "aggregate claims a single package or execution"
    );
    assert_eq!(
        native_layout,
        hia_producer_fields(report).contains("source_package_framing")
    );
    if native {
        hia_archive_expect(report, "object_naming", "\"native-hia-elf-name-v2\"");
        hia_archive_expect(
            report,
            "native_producer_batch_schema",
            "\"codex.hia.native-source-producer-batches.v2\"",
        );
        hia_admit_shared_source_startup(root, &directory, receipt, compiler);
        if !native_layout {
            assert!(
                !fields
                    .iter()
                    .any(|key| key.starts_with("source_layout_") || key == "legacy_package_called"),
                "unselected batch claims native layout"
            );
        }
    } else {
        hia_archive_expect(report, "object_naming", "\"gnu-objcopy-f0\"");
        assert!(!fields.contains("shared_startup_receipt_sha256"));
    }
    let lock = hia_archive_json(
        &root.join("toolchain.json"),
        &hia_json_hash(report, "toolchain_lock_sha256"),
    );
    let mut expected = hia_producer_strings(&lock, "modules");
    if hia_producer_fields(&lock).contains("platform_components") {
        expected.extend(hia_producer_strings(&lock, "platform_components"));
    }
    if hia_json_field(report, "archive_backend") == "\"native-hia-ar-v1\"" {
        expected.push("native_archive_kernel".to_owned());
    }
    if native {
        expected.push("native_elf_naming_kernel".to_owned());
    }
    if hia_json_field(report, "schema") == "\"codex.hia.native-build.v6\"" {
        expected.push("native_elf_shared_kernel".to_owned());
    }
    if native_layout {
        expected.push("native_source_layout_kernel".to_owned());
    }
    if hia_link_receipt_selected(report) {
        expected.push("native_link_receipt_kernel".to_owned());
    }
    if hia_fd_link_receipt_selected(report) {
        expected.push("native_fd_link_receipt_kernel".to_owned());
    }
    assert_eq!(
        expected.iter().collect::<BTreeSet<_>>().len(),
        expected.len(),
        "duplicate locked producer module"
    );
    let total = usize::try_from(hia_producer_number(receipt, "module_count"))
        .unwrap_or_else(|error| panic!("producer module count: {error:?}"));
    let count = usize::try_from(hia_producer_number(receipt, "batch_count"))
        .unwrap_or_else(|error| panic!("producer batch count: {error:?}"));
    assert_eq!(total, expected.len(), "producer locked module count");
    assert!((2..=total).contains(&count), "producer batch count bounds");
    assert_eq!(
        hia_producer_strings(receipt, "module_order"),
        expected,
        "producer locked module order"
    );
    let keys: BTreeSet<_> = (0..count)
        .map(|index| format!("batch_{index:06}_receipt_sha256"))
        .collect();
    assert_eq!(
        fields
            .iter()
            .filter(|key| key.starts_with("batch_") && key.ends_with("_receipt_sha256"))
            .cloned()
            .collect::<BTreeSet<_>>(),
        keys,
        "producer batch receipt inventory"
    );
    let budgets: BTreeMap<String, String> = [
        ("address_bytes", "268435456"),
        ("compiler_workspace_bytes", "1048576"),
        ("core_bytes", "0"),
        ("core_dumpable", "false"),
        ("cpu_seconds", "10"),
        ("descriptors", "32"),
        ("file_bytes", "16777216"),
        ("member_output_capacity", "1048576"),
        ("stack_bytes", "8388608"),
        ("wall_seconds", "20"),
    ]
    .into_iter()
    .map(|(key, value)| (key.to_owned(), value.to_owned()))
    .collect();
    let limits = hia_producer_object(&budgets);
    let environment = "{\n  \"PATH\": \"\"\n}";
    assert_eq!(hia_producer_container(receipt, "limits", '{', '}'), limits);
    assert_eq!(
        hia_producer_container(receipt, "environment", '{', '}'),
        environment
    );
    for (key, value) in &budgets {
        hia_archive_expect(receipt, &format!("budget_{key}"), value);
    }
    let source_fields = [
        ("producer_driver_sha256", "native_source_producer.py"),
        ("producer_batches_driver_sha256", "native_source_batches.py"),
        ("producer_startup_driver_sha256", "native_source_startup.py"),
        (
            "producer_layout_batches_driver_sha256",
            "native_source_layout_batches.py",
        ),
        (
            "producer_native_batches_cargo_helper_sha256",
            "cargo_native_source_batches.rs",
        ),
        ("producer_budget_driver_sha256", "native_producer_budget.py"),
        ("producer_budget_source_sha256", "native_producer_budget.S"),
        ("producer_cargo_helper_sha256", "cargo_native_producer.rs"),
    ];
    for (key, name) in source_fields {
        hia_checked(&root.join(name), &hia_json_hash(receipt, key));
    }
    assert_eq!(
        hia_json_hash(receipt, "batch_driver_sha256"),
        hia_json_hash(receipt, "producer_batches_driver_sha256")
    );
    let common = [
        ("config_sha256", "selection.json"),
        ("producer_sha256", "producer.elf"),
        ("producer_manifest_sha256", "manifest.json"),
        ("cold_report_sha256", "cold.json"),
    ];
    let common_bytes: BTreeMap<_, _> = common
        .into_iter()
        .map(|(key, name)| {
            (
                name,
                hia_checked(&directory.join(name), &hia_json_hash(receipt, key)),
            )
        })
        .collect();
    hia_admit_producer_selection(
        std::str::from_utf8(&common_bytes["selection.json"])
            .unwrap_or_else(|error| panic!("producer selection UTF8: {error:?}")),
        receipt,
    );
    let cold = std::str::from_utf8(&common_bytes["cold.json"])
        .unwrap_or_else(|error| panic!("producer cold UTF8: {error:?}"));
    hia_archive_expect(cold, "schema", "\"hepta.hia.selfhost-cold-replay.v1\"");
    hia_archive_expect(cold, "status", "\"COLD_SELFHOST_REPLAY_PASS\"");
    hia_archive_expect(cold, "returncode", "0");
    assert_eq!(
        hia_producer_strings(cold, "generation_sha256"),
        vec![compiler.to_owned(); 3]
    );
    let checks: BTreeMap<_, _> = [
        "export_manifest_matches_qualification",
        "isolated_python_without_site",
        "nested_full_qualification_pass",
        "nested_process_exit_zero",
        "no_ancestor_git_identity",
        "no_bytecode_cache_created",
        "no_inherited_home_or_python_cache",
        "no_inherited_seed_or_successor_images",
        "origin_hashes_preserved",
        "owned_process_tree_cleanup_confirmed",
        "source_export_hashes_preserved",
    ]
    .into_iter()
    .map(|key| (key.to_owned(), "true".to_owned()))
    .collect();
    assert_eq!(
        hia_producer_container(cold, "checks", '{', '}'),
        hia_producer_object(&checks)
    );
    let manifest = std::str::from_utf8(&common_bytes["manifest.json"])
        .unwrap_or_else(|error| panic!("producer manifest UTF8: {error:?}"));
    for (key, value) in [
        ("schema", "\"hepta.hia.source-build-bootstrap.v1\""),
        ("status", "\"NATIVE_SOURCE_BUILDER_BUILT\""),
        ("native_self_repack_equal", "true"),
    ] {
        hia_archive_expect(manifest, key, value);
    }
    assert_eq!(hia_json_hash(manifest, "compiler_sha256"), compiler);
    assert_eq!(
        hia_json_hash(manifest, "executable_sha256"),
        hia_json_hash(receipt, "producer_sha256")
    );
    assert_eq!(
        hia_json_hash(manifest, "cold_report_sha256"),
        hia_json_hash(receipt, "cold_report_sha256")
    );
    let source_manifest = hia_producer_container(cold, "source_manifest", '{', '}');
    assert_ne!(source_manifest, "{}", "empty cold source inventory");
    assert_eq!(
        hia_producer_container(manifest, "source_manifest", '{', '}'),
        source_manifest
    );
    let mut order = Vec::new();
    let mut groups = Vec::new();
    let mut sources = BTreeMap::new();
    let mut objects = BTreeMap::new();
    for index in 0..count {
        let batch = directory.join("batches").join(format!("{index:06}"));
        let base = batch.join("native-producer");
        let leaf = hia_archive_json(
            &base.join("producer-receipt.json"),
            &hia_json_hash(receipt, &format!("batch_{index:06}_receipt_sha256")),
        );
        hia_admit_producer_leaf(
            root,
            &batch,
            report,
            &leaf,
            compiler,
            if native { Some(dir) } else { None },
        );
        let leaf_fields = hia_producer_fields(&leaf);
        assert!(
            native_layout || !leaf_fields.contains("legacy_package_called"),
            "producer child claims another backend"
        );
        if native {
            hia_admit_shared_source_startup(root, &base, &leaf, compiler);
            for key in HIA_SHARED_STARTUP_FIELDS {
                assert_eq!(
                    hia_json_field(&leaf, key),
                    hia_json_field(receipt, key),
                    "native source child changed shared startup {key}"
                );
            }
            if native_layout {
                for key in [
                    "source_package_framing",
                    "source_layout_kernel_receipt_sha256",
                    "source_layout_image_sha256",
                    "legacy_package_called",
                ] {
                    assert_eq!(hia_json_field(&leaf, key), hia_json_field(receipt, key));
                }
            }
        }
        assert_eq!(hia_producer_container(&leaf, "limits", '{', '}'), limits);
        assert_eq!(
            hia_producer_container(&leaf, "environment", '{', '}'),
            environment
        );
        for (key, _) in source_fields.into_iter().chain(common) {
            assert_eq!(
                hia_json_hash(&leaf, key),
                hia_json_hash(receipt, key),
                "producer child input differs"
            );
        }
        for (_, name) in common {
            assert_eq!(
                hia_checked(&base.join(name), &hia_sha256(&common_bytes[name])),
                common_bytes[name]
            );
        }
        assert!(hia_checked(&base.join("stderr.log"), &hia_sha256(&[])).is_empty());
        let requests = hia_producer_unpack(&hia_producer_pack_checked(
            &base.join("sources.hiapack"),
            &hia_json_hash(&leaf, "source_package_sha256"),
        ));
        let results: BTreeMap<_, _> = hia_producer_unpack(&hia_producer_pack_checked(
            &base.join("result.hiapack"),
            &hia_json_hash(&leaf, "result_sha256"),
        ))
        .into_iter()
        .collect();
        assert!(
            (1..=128).contains(&requests.len()),
            "producer original request count"
        );
        let mut group = Vec::new();
        let mut source_hashes = BTreeMap::new();
        let mut object_hashes = BTreeMap::new();
        for (label, source) in requests {
            let name = label
                .strip_suffix(".hepta")
                .unwrap_or_else(|| panic!("producer source label"));
            assert!(
                (1..=117).contains(&name.len())
                    && name.as_bytes()[0].is_ascii_lowercase()
                    && name
                        .bytes()
                        .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_'),
                "producer module name"
            );
            assert_eq!(
                results.get(&label),
                Some(&source),
                "producer returned source bytes"
            );
            let object = results
                .get(&format!("{name}.hepta.bin"))
                .unwrap_or_else(|| panic!("producer returned object"));
            assert!(
                object.len() >= 64
                    && object[..7] == *b"\x7fELF\x02\x01\x01"
                    && object[16..20] == [1, 0, 62, 0],
                "producer object ELF profile"
            );
            let source_digest = hia_sha256(&source);
            let object_digest = hia_sha256(object);
            source_hashes.insert(name.to_owned(), format!("\"{source_digest}\""));
            object_hashes.insert(
                name.to_owned(),
                hia_producer_object(&BTreeMap::from([
                    ("bytes".to_owned(), object.len().to_string()),
                    ("sha256".to_owned(), format!("\"{object_digest}\"")),
                ])),
            );
            assert!(
                sources.insert(name.to_owned(), source.clone()).is_none(),
                "duplicate source across producer batches"
            );
            assert!(objects
                .insert(name.to_owned(), object_hashes[name].clone())
                .is_none());
            let path = match name {
                "native_link_receipt_kernel" => {
                    root.join("experimental/native_link_receipt/emit.hepta")
                }
                "native_fd_link_receipt_kernel" => {
                    root.join("experimental/native_fd_link_receipt/emit.hepta")
                }
                "native_archive_kernel" => {
                    root.join("experimental/native_archive/archive_emit.hepta")
                }
                "native_elf_shared_kernel" => {
                    root.join("experimental/native_elf_shared_stream/link_shared_stream.hepta")
                }
                "native_elf_naming_kernel" => {
                    root.join("experimental/native_elf_naming/normalize.hepta")
                }
                "native_source_layout_kernel" => {
                    root.join("experimental/native_source_package_layout/layout.hepta")
                }
                _ => root.join(format!("{name}.hepta")),
            };
            let current = hia_read(&path);
            let newline = current
                .iter()
                .position(|byte| *byte == b'\n')
                .unwrap_or_else(|| panic!("producer current HIA header"));
            let namespace = current[..newline]
                .iter()
                .rposition(|byte| *byte == b' ')
                .unwrap_or_else(|| panic!("producer current HIA namespace"));
            let mut prepared = current[..namespace].to_vec();
            prepared.extend_from_slice(b" selfhost_elf\n");
            prepared.extend_from_slice(&current[newline + 1..]);
            assert_eq!(
                source, prepared,
                "producer source differs from the current module"
            );
            assert_eq!(
                hia_checked(&dir.join(format!("{name}.input.bin")), &source_digest),
                source
            );
            assert_eq!(
                hia_checked(&dir.join(format!("{name}.o")), &object_digest),
                *object
            );
            order.push(name.to_owned());
            group.push(name.to_owned());
        }
        assert_eq!(
            results.len(),
            group.len() * 2,
            "producer returned extra or missing files"
        );
        assert_eq!(
            hia_producer_container(&leaf, "sources", '{', '}'),
            hia_producer_object(&source_hashes)
        );
        assert_eq!(
            hia_producer_container(&leaf, "objects", '{', '}'),
            hia_producer_object(&object_hashes)
        );
        groups.push(group);
    }
    assert_eq!(order, expected, "producer complete source order");
    assert_eq!(sources.len(), total, "producer complete source count");
    let mut expected_groups = Vec::new();
    let mut current = Vec::new();
    let mut extent = 24usize;
    for name in &order {
        let member = 24 + name.len() + 6 + sources[name].len();
        if current.len() == 128 || extent + member > 67108864 {
            expected_groups.push(current);
            current = Vec::new();
            extent = 24;
        }
        current.push(name.clone());
        extent += member;
    }
    if !current.is_empty() {
        expected_groups.push(current);
    }
    assert_eq!(
        groups, expected_groups,
        "producer deterministic original-bound partition"
    );
    let source_hashes = sources
        .iter()
        .map(|(name, raw)| (name.clone(), format!("\"{}\"", hia_sha256(raw))))
        .collect();
    assert_eq!(
        hia_producer_container(receipt, "sources", '{', '}'),
        hia_producer_object(&source_hashes)
    );
    assert_eq!(
        hia_producer_container(receipt, "objects", '{', '}'),
        hia_producer_object(&objects)
    );
    if native_layout {
        hia_admit_source_layout(root, dir, report, receipt, compiler);
    }
}
