// Admission for the explicitly bootstrapped FD/launcher ELF auxiliaries.
// These records bind captured bytes and checked repository source. They do not
// authenticate receipts against an owner who can replace the entire build.
fn hia_remainder_producer_schema(report: &str) -> &'static str {
    if hia_producer_fields(report).contains("native_producer_batch_schema") {
        hia_archive_expect(
            report,
            "native_producer_batch_schema",
            "\"codex.hia.native-source-producer-batches.v2\"",
        );
        hia_archive_expect(report, "object_naming", "\"native-hia-elf-name-v2\"");
        return "\"codex.hia.native-source-producer-batches.v2\"";
    }
    if report
        .lines()
        .any(|line| line.starts_with("  \"source_package_framing\":"))
    {
        hia_archive_expect(
            report,
            "source_package_framing",
            "\"native-hia-source-package-layout-v1\"",
        );
        "\"codex.hia.native-source-producer.v6\""
    } else {
        "\"codex.hia.native-source-producer.v5\""
    }
}

fn hia_admit_elf_remainders(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    naming_backend: &str,
    naming_selection: &str,
) {
    let parent = dir.join("native-elf-remainders");
    let backend = hia_archive_json(
        &parent.join("backend.json"),
        &hia_json_hash(naming_backend, "remainder_backend_receipt_sha256"),
    );
    let cli = link.mode == HIA_PRODUCER_MODE;
    let lock = hia_archive_json(
        &root.join("toolchain.json"),
        link.value("toolchain_lock_sha256"),
    );
    let mut operations = if cli {
        vec![
            "budget_object",
            "launcher_text",
            "producer_entry_packing",
            "fd_object",
            "fd_adapter",
        ]
    } else {
        vec!["fd_object", "fd_adapter"]
    };
    if hia_naming_names(&lock, "platform_components")
        .iter()
        .any(|name| name == "fd_sync")
    {
        operations.push("fd_sync_object");
    }
    let operation_count = operations.len().to_string();
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-remainders-backend.v6\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-remainders-v1\""),
        ("phase", "\"ordinary-native-auxiliary-bootstrap\""),
        ("compile_mode", "\"native-selfhost\""),
        ("kernel_count", "6"),
        ("source_cli_selected", if cli { "true" } else { "false" }),
        ("operation_count", operation_count.as_str()),
        ("inputs_unchanged", "true"),
        ("runtime_python", "true"),
        ("runtime_objcopy", "false"),
        ("runtime_fd_assembler", "false"),
        ("runtime_budget_assembler", "false"),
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
    assert_eq!(
        hia_naming_names(&backend, "kernels"),
        [
            "fd_rename",
            "launcher_text",
            "producer_entry_packing",
            "fd_object",
            "budget_object",
            "fd_sync_object",
        ]
    );
    assert_eq!(hia_naming_names(&backend, "operations"), operations);
    assert_eq!(
        backend
            .lines()
            .filter(|line| line.starts_with("  \"recipe_"))
            .count(),
        operations.len()
    );
    assert_eq!(
        backend
            .lines()
            .filter(|line| line.starts_with("  \"kernel_") && line.contains("_sha256\""))
            .count(),
        6
    );
    for (key, path) in [
        (
            "remainder_driver_sha256",
            "native_elf_remainders_backend.py",
        ),
        (
            "remainder_cargo_helper_sha256",
            "cargo_native_elf_remainders.rs",
        ),
        (
            "remainder_selection_sha256",
            "native_elf_remainders.selection.json",
        ),
        (
            "fd_object_source_sha256",
            "experimental/native_fd_adapter/emit_adapter.hepta",
        ),
        (
            "fd_object_contract_sha256",
            "experimental/native_fd_adapter/adapter.contract.json",
        ),
        ("fd_adapter_assembly_sha256", "fd_transfer_syscalls.S"),
        (
            "fd_sync_object_source_sha256",
            "experimental/native_fd_adapter/emit_sync_adapter.hepta",
        ),
        (
            "fd_sync_object_contract_sha256",
            "experimental/native_fd_adapter/sync_adapter.contract.json",
        ),
        ("fd_sync_adapter_assembly_sha256", "fd_sync_syscalls.S"),
        (
            "budget_object_source_sha256",
            "experimental/native_budget_adapter/emit_adapter.hepta",
        ),
        (
            "budget_object_contract_sha256",
            "experimental/native_budget_adapter/adapter.contract.json",
        ),
        ("budget_adapter_assembly_sha256", "native_producer_budget.S"),
        (
            "fd_rename_source_sha256",
            "experimental/native_elf_remainders/fd_rename.hepta",
        ),
        (
            "fd_rename_contract_sha256",
            "experimental/native_elf_remainders/fd_rename.contract.json",
        ),
        (
            "launcher_text_source_sha256",
            "experimental/native_elf_remainders/launcher_text.hepta",
        ),
        (
            "launcher_text_contract_sha256",
            "experimental/native_elf_remainders/launcher_text.contract.json",
        ),
        (
            "producer_entry_packing_source_sha256",
            "experimental/native_producer_entry_packing/pack_entry_window.hepta",
        ),
        (
            "producer_entry_packing_contract_sha256",
            "experimental/native_producer_entry_packing/contract.json",
        ),
        (
            "packing_observer_sha256",
            "experimental/native_producer_entry_packing/child.py",
        ),
        (
            "packing_observer_driver_sha256",
            "experimental/native_producer_entry_packing/execute.py",
        ),
    ] {
        hia_checked(&root.join(path), &hia_json_hash(&backend, key));
    }
    let canonical = hia_checked(
        &root.join("native_elf_remainders.selection.json"),
        &hia_json_hash(naming_selection, "remainder_selection_sha256"),
    );
    assert_eq!(
        hia_checked(
            &parent.join("selection.json"),
            &hia_json_hash(&backend, "selection_sha256")
        ),
        canonical,
        "ELF remainder selection differs from canonical bytes"
    );
    let selection =
        std::str::from_utf8(&canonical).unwrap_or_else(|_| panic!("ELF remainder selection UTF8"));
    hia_archive_expect(
        selection,
        "schema",
        "\"codex.hia.native-elf-remainders-selection.v6\"",
    );
    assert_eq!(
        hia_shared_fields(selection),
        33,
        "ELF remainder selection fields"
    );
    hia_archive_expect(selection, "backend", "\"native-hia-elf-remainders-v1\"");
    for key in ["packing_observer_sha256", "packing_observer_driver_sha256"] {
        assert_eq!(hia_json_hash(selection, key), hia_json_hash(&backend, key));
    }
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
        hia_checked(&parent.join(file), &hia_json_hash(selection, key));
    }
    hia_checked(
        &dir.join("bootstrap/B3.image.bin"),
        link.value("compiler_sha256"),
    );
    let fd_contract = hia_archive_json(
        &root.join("experimental/native_fd_adapter/adapter.contract.json"),
        &hia_json_hash(selection, "fd_object_contract_sha256"),
    );
    hia_checked(
        &root.join("fd_transfer_syscalls.S"),
        &hia_json_hash(&fd_contract, "adapter_source_sha256"),
    );
    let fd_sync_contract = hia_archive_json(
        &root.join("experimental/native_fd_adapter/sync_adapter.contract.json"),
        &hia_json_hash(selection, "fd_sync_object_contract_sha256"),
    );
    hia_archive_expect(&fd_sync_contract, "input_bytes", "16");
    hia_archive_expect(&fd_sync_contract, "output_bytes", "944");
    hia_checked(
        &root.join("fd_sync_syscalls.S"),
        &hia_json_hash(&fd_sync_contract, "adapter_source_sha256"),
    );
    let budget_contract = hia_archive_json(
        &root.join("experimental/native_budget_adapter/adapter.contract.json"),
        &hia_json_hash(selection, "budget_object_contract_sha256"),
    );
    hia_archive_expect(&budget_contract, "input_bytes", "16");
    hia_archive_expect(&budget_contract, "output_bytes", "960");
    hia_checked(
        &root.join("native_producer_budget.S"),
        &hia_json_hash(&budget_contract, "adapter_source_sha256"),
    );
    for (name, module) in [
        ("fd_rename", "codex_native_fd_elf_naming"),
        ("fd_object", "codex_native_fd_adapter_object"),
        ("launcher_text", "codex_native_launcher_text"),
        (
            "producer_entry_packing",
            "codex_native_producer_entry_packing",
        ),
        ("budget_object", "codex_native_budget_adapter_object"),
        ("fd_sync_object", "codex_native_fd_sync_adapter_object"),
    ] {
        hia_remainder_kernel(root, dir, link, &backend, selection, name, module);
    }
    for operation in operations {
        if operation == "producer_entry_packing" {
            hia_remainder_entry_packing(root, dir, report, &backend, selection);
        } else {
            hia_remainder_operation(root, dir, report, link, &backend, selection, operation);
        }
    }
}

fn hia_remainder_kernel(
    root: &std::path::Path,
    dir: &std::path::Path,
    link: &HiaLink<'_>,
    backend: &str,
    selection: &str,
    name: &str,
    module: &str,
) {
    let directory = dir.join("native-elf-remainders").join(name);
    let label = format!("native_elf_{name}_kernel");
    let kernel = hia_archive_json(
        &directory.join("kernel.json"),
        &hia_json_hash(backend, &format!("kernel_{name}_sha256")),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-remainder-kernel.v6\""),
        ("image_format", "\"flat-x86-64\""),
        ("ld_invoked", "false"),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-remainders-v1\""),
        ("phase", "\"ordinary-native-auxiliary-bootstrap\""),
        ("compile_mode", "\"native-selfhost\""),
        ("entry_profile", "\"borrowed-buffers-u32-v1\""),
        ("source_unchanged", "true"),
        (
            "bootstrap",
            "\"this build's actual locked B1/B2/B3 before component source producer\"",
        ),
        ("whole_native_delivery_qualified", "false"),
    ] {
        hia_archive_expect(&kernel, key, expected);
    }
    hia_archive_expect(
        &kernel,
        "image_custody",
        "\"Python copies the admitted pinned object's .text unchanged\"",
    );
    hia_archive_expect(&kernel, "kernel", &format!("\"{name}\""));
    hia_archive_expect(&kernel, "auxiliary", &format!("\"{label}\""));
    assert_eq!(
        hia_json_hash(&kernel, "compiler_sha256"),
        link.value("compiler_sha256")
    );
    for kind in ["source", "contract"] {
        assert_eq!(
            hia_json_hash(selection, &format!("{name}_{kind}_sha256")),
            hia_json_hash(backend, &format!("{name}_{kind}_sha256"))
        );
    }
    let source_hash = hia_json_hash(selection, &format!("{name}_source_sha256"));
    assert_eq!(hia_json_hash(&kernel, "source_sha256"), source_hash);
    let source_path = if name == "producer_entry_packing" {
        root.join("experimental/native_producer_entry_packing/pack_entry_window.hepta")
    } else if name == "fd_object" {
        root.join("experimental/native_fd_adapter/emit_adapter.hepta")
    } else if name == "fd_sync_object" {
        root.join("experimental/native_fd_adapter/emit_sync_adapter.hepta")
    } else if name == "budget_object" {
        root.join("experimental/native_budget_adapter/emit_adapter.hepta")
    } else {
        root.join(format!("experimental/native_elf_remainders/{name}.hepta"))
    };
    let source = hia_checked(&source_path, &source_hash);
    let prefix = format!("hia-asm.v1 hepta.hia.program.v9 {module}\n");
    let body = source
        .strip_prefix(prefix.as_bytes())
        .unwrap_or_else(|| panic!("ELF remainder HIA header"));
    let mut prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n".to_vec();
    prepared.extend_from_slice(body);
    let prepared_hash = hia_sha256(&prepared);
    assert_eq!(
        hia_json_hash(&kernel, "prepared_source_sha256"),
        prepared_hash
    );
    assert_eq!(
        hia_checked(
            &directory.join(format!("{label}.input.bin")),
            &prepared_hash
        ),
        prepared
    );
    let object_hash = hia_json_hash(selection, &format!("{name}_object_sha256"));
    let image_hash = hia_json_hash(selection, &format!("{name}_image_sha256"));
    let object = hia_checked(&directory.join(format!("{label}.o")), &object_hash);
    let text = hia_object_text(&object, "f0");
    let image = hia_checked(&directory.join("kernel.image.bin"), &image_hash);
    assert_eq!(
        image.as_slice(),
        text,
        "ELF auxiliary image differs from pinned object text"
    );
    assert_eq!(hia_json_hash(&kernel, "object_sha256"), object_hash);
    assert_eq!(hia_json_hash(&kernel, "image_sha256"), image_hash);
    hia_archive_expect(&kernel, "object_bytes", &object.len().to_string());
    hia_archive_expect(&kernel, "image_bytes", &image.len().to_string());

    let compilation = hia_archive_json(
        &directory.join("kernel-compilation.json"),
        &hia_json_hash(&kernel, "compilation_sha256"),
    );
    for (key, expected) in [
        ("status", "\"returned\""),
        ("abi_status", "0"),
        ("format", "\"flat-x86-64\""),
        ("source_unchanged", "true"),
        ("forbidden_compiler_modules_loaded", "[]"),
    ] {
        hia_archive_expect(&compilation, key, expected);
    }
    hia_archive_expect(&compilation, "case", &format!("\"{label}\""));
    hia_archive_expect(&compilation, "input_bytes", &prepared.len().to_string());
    hia_archive_expect(&compilation, "core_u32", &object.len().to_string());
    hia_archive_expect(&compilation, "produced_bytes", &object.len().to_string());
    assert_eq!(hia_json_hash(&compilation, "produced_sha256"), object_hash);
    for key in ["input_sha256", "source_sha256"] {
        assert_eq!(hia_json_hash(&compilation, key), prepared_hash);
    }
    for key in ["artifact_sha256", "image_sha256"] {
        assert_eq!(
            hia_json_hash(&compilation, key),
            link.value("compiler_sha256")
        );
    }
    assert_eq!(
        hia_json_hash(&compilation, "runner_sha256"),
        hia_json_hash(selection, "observer_sha256")
    );
    hia_archive_limits(&compilation, 1 << 20, 1 << 20);
    let buffer = hia_checked(
        &directory.join(format!("{label}.output.bin")),
        &hia_json_hash(&kernel, "compiler_output_sha256"),
    );
    assert_eq!(buffer.len(), 1 << 20, "ELF auxiliary compiler capacity");
    assert_eq!(
        buffer.get(..object.len()),
        Some(object.as_slice()),
        "ELF auxiliary compiler output"
    );
    assert!(
        buffer[object.len()..].iter().all(|byte| *byte == 0xa5),
        "ELF auxiliary compiler tail"
    );
    assert_eq!(
        hia_json_hash(&compilation, "output_sha256"),
        hia_sha256(&buffer)
    );
    let request = hia_checked(
        &directory.join(format!("{label}.request.json")),
        &hia_json_hash(&kernel, "compiler_request_sha256"),
    );
    hia_remainder_compiler_request(
        &request,
        &format!("native-elf-remainders/{name}"),
        &label,
        link.value("compiler_sha256"),
        &prepared_hash,
        1 << 20,
    );
}

fn hia_remainder_operation(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    backend: &str,
    selection: &str,
    operation: &str,
) {
    let (name, input_file, output_file, input_bytes, output_bytes) = match operation {
        "budget_object" => (
            "budget_object",
            "native-producer/budget.request.bin",
            "native-producer/budget.o",
            16usize,
            960usize,
        ),
        "fd_object" => (
            "fd_object",
            "fd_transfer.adapter.request.bin",
            "fd_transfer.adapter.raw.o",
            16usize,
            1168usize,
        ),
        "fd_sync_object" => (
            "fd_sync_object",
            "fd_sync.adapter.request.bin",
            "fd_sync.adapter.raw.o",
            16usize,
            944usize,
        ),
        "fd_adapter" => (
            "fd_rename",
            "fd_transfer.adapter.raw.o",
            "fd_transfer.adapter.o",
            1168usize,
            1176usize,
        ),
        "launcher_text" => (
            "launcher_text",
            "native-producer/budget.o",
            "native-producer/budget.bin",
            960,
            244,
        ),
        _ => panic!("ELF remainder operation inventory"),
    };
    let parent = dir.join("native-elf-remainders");
    let digest = hia_json_hash(backend, &format!("recipe_{operation}_sha256"));
    let recipe = hia_archive_json(&parent.join(format!("{operation}.json")), &digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-remainder-emission.v6\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-remainders-v1\""),
        ("workspace_bytes", "0"),
        ("abi_status", "0"),
        ("source_unchanged", "true"),
        ("objcopy_invoked", "false"),
    ] {
        hia_archive_expect(&recipe, key, expected);
    }
    for (key, value) in [
        ("operation", operation),
        ("kernel", name),
        ("relative_input", input_file),
        ("relative_output", output_file),
    ] {
        hia_archive_expect(&recipe, key, &format!("\"{value}\""));
    }
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        hia_json_hash(backend, &format!("kernel_{name}_sha256"))
    );
    let image_hash = hia_json_hash(selection, &format!("{name}_image_sha256"));
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), image_hash);
    let original = hia_checked(
        &dir.join(input_file),
        &hia_json_hash(&recipe, "input_object_sha256"),
    );
    let product = hia_checked(
        &dir.join(output_file),
        &hia_json_hash(&recipe, "product_sha256"),
    );
    assert_eq!(original.len(), input_bytes, "ELF remainder input extent");
    assert_eq!(product.len(), output_bytes, "ELF remainder product extent");
    let capacity = output_bytes + 23;
    hia_archive_expect(&recipe, "input_object_bytes", &input_bytes.to_string());
    hia_archive_expect(&recipe, "output_bytes", &output_bytes.to_string());
    hia_archive_expect(&recipe, "output_capacity", &capacity.to_string());
    let calls = parent.join(name).join("calls");
    let input_hash = hia_sha256(&original);
    assert_eq!(
        hia_checked(&calls.join(format!("{operation}.input.bin")), &input_hash),
        original
    );
    let buffer = hia_checked(
        &calls.join(format!("{operation}.output.bin")),
        &hia_json_hash(&recipe, "output_buffer_sha256"),
    );
    assert_eq!(buffer.len(), capacity);
    assert_eq!(
        buffer.get(..product.len()),
        Some(product.as_slice()),
        "ELF remainder actual output"
    );
    assert!(
        buffer[product.len()..].iter().all(|byte| *byte == 0xa5),
        "ELF remainder output suffix"
    );
    let request = hia_checked(
        &calls.join(format!("{operation}.request.json")),
        &hia_json_hash(&recipe, "request_sha256"),
    );
    hia_observer_request(
        &request,
        &format!("native-elf-remainders/{name}"),
        operation,
        &image_hash,
        &input_hash,
        capacity,
    );
    let invocation = hia_archive_json(
        &calls.join(format!("{operation}.receipt.json")),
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
    hia_archive_expect(&invocation, "case", &format!("\"{operation}\""));
    hia_archive_expect(&invocation, "result_u64", &output_bytes.to_string());
    hia_archive_expect(&invocation, "core_u32", &output_bytes.to_string());
    hia_archive_expect(&invocation, "input_bytes", &input_bytes.to_string());
    for key in ["input_sha256", "source_sha256"] {
        assert_eq!(hia_json_hash(&invocation, key), input_hash);
    }
    for key in ["artifact_sha256", "image_sha256"] {
        assert_eq!(hia_json_hash(&invocation, key), image_hash);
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
    if operation == "budget_object" {
        let contract = hia_archive_json(
            &root.join("experimental/native_budget_adapter/adapter.contract.json"),
            &hia_json_hash(selection, "budget_object_contract_sha256"),
        );
        assert_eq!(original.as_slice(), b"\x01\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0");
        assert_eq!(
            hia_sha256(&product),
            hia_json_hash(&contract, "original_object_sha256")
        );
        hia_archive_expect(&recipe, "assembler_invoked", "false");
        let producer = hia_archive_json(
            &dir.join("native-producer/producer-receipt.json"),
            &hia_json_hash(report, "native_producer_receipt_sha256"),
        );
        for (key, expected) in [
            ("schema", hia_remainder_producer_schema(report)),
            ("startup_object_backend", "\"native-hia-elf-remainders-v1\""),
            ("runtime_startup_assembler", "false"),
            ("startup_commands", "[]"),
        ] {
            hia_archive_expect(&producer, key, expected);
        }
        assert_eq!(
            hia_json_hash(&producer, "budget_object_recipe_sha256"),
            digest
        );
        assert_eq!(
            hia_json_hash(&producer, "budget_object_sha256"),
            hia_sha256(&product)
        );
    } else if matches!(operation, "fd_object" | "fd_sync_object") {
        let (module, contract_file, contract_key) = if operation == "fd_object" {
            (
                "fd_transfer",
                "adapter.contract.json",
                "fd_object_contract_sha256",
            )
        } else {
            (
                "fd_sync",
                "sync_adapter.contract.json",
                "fd_sync_object_contract_sha256",
            )
        };
        let contract = hia_archive_json(
            &root
                .join("experimental/native_fd_adapter")
                .join(contract_file),
            &hia_json_hash(selection, contract_key),
        );
        assert_eq!(original.as_slice(), b"\x01\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0");
        assert_eq!(
            hia_sha256(&product),
            hia_json_hash(&contract, "original_object_sha256")
        );
        let platform = hia_shared_nested(report, "platform_components", "{", "}");
        let fd = hia_shared_nested(&platform, module, "{", "}");
        assert_eq!(hia_json_hash(&fd, "adapter_object_recipe_sha256"), digest);
        let abi = hia_shared_nested(&fd, "fd_link_abi", "{", "}");
        if operation == "fd_sync_object" {
            assert_eq!(
                hia_checked(
                    &dir.join("fd_sync.adapter.o"),
                    &hia_json_hash(&abi, "adapter_object_sha256")
                ),
                product,
                "FD sync adapter differs from the original native object"
            );
        }
        if link.schema == "codex.hia.native-build.v6" {
            hia_archive_expect(report, "shared_linking", &format!("\"{HIA_SHARED_MODE}\""));
            hia_archive_expect(&abi, "platform_commands", "[]");
        } else {
            hia_archive_expect(report, "shared_linking", "\"gnu-ld-shared\"");
            let commands = hia_shared_nested(&abi, "platform_commands", "[", "]");
            let lines: Vec<_> = commands.lines().collect();
            let starts: Vec<_> = lines.windows(2).filter(|pair| pair[0] == "  [").collect();
            assert_eq!(starts.len(), 2, "fixed FD link command inventory");
            assert!(
                starts.iter().all(|pair| pair[1] == "    \"ld\","),
                "FD object used an assembler"
            );
        }
        hia_archive_expect(&recipe, "assembler_invoked", "false");
    } else if operation == "fd_adapter" {
        assert_eq!(
            product.get(64..371),
            original.get(64..371),
            "FD rename changed text"
        );
        assert_eq!(
            product.get(504..528),
            original.get(496..520),
            "FD rename changed relocation"
        );
        assert_eq!(
            product.get(448..503),
            Some(b"\0codex_hia_fd_transfer\0codex_hia_fd_transfer_policy_v1\0".as_slice()),
            "FD renamed symbol strings"
        );
        assert_eq!(hia_word(&product, 424, 4), 23, "FD imported symbol name");
        assert_eq!(hia_word(&product, 40, 8), 600, "FD renamed section table");
        if link.value("module") == "fd_transfer" {
            assert_eq!(
                hia_sha256(&product),
                link.value("adapter_object_sha256"),
                "FD actual static-link adapter"
            );
        }
    } else {
        assert_eq!(
            product.as_slice(),
            &original[64..308],
            "launcher extraction changed text"
        );
        let producer = hia_archive_json(
            &dir.join("native-producer/producer-receipt.json"),
            &hia_json_hash(report, "native_producer_receipt_sha256"),
        );
        hia_archive_expect(&producer, "schema", hia_remainder_producer_schema(report));
        hia_archive_expect(
            &producer,
            "startup_text_backend",
            "\"native-hia-elf-remainders-v1\"",
        );
        assert_eq!(
            hia_json_hash(&producer, "launcher_text_recipe_sha256"),
            digest
        );
        let image = hia_checked(
            &dir.join("native-producer/producer.elf"),
            &hia_json_hash(&producer, "producer_sha256"),
        );
        let execution = hia_checked(
            &dir.join("native-producer/execution.elf"),
            &hia_json_hash(&producer, "execution_image_sha256"),
        );
        hia_remainder_wrapper(&image, &product, &execution);
    }
}

fn hia_remainder_wrapper(image: &[u8], stub: &[u8], execution: &[u8]) {
    assert!(image.len() >= 176, "native source CLI ELF header");
    assert_eq!(stub.len(), 244, "budget text extent");
    assert!(
        stub[236..].iter().all(|byte| *byte == 0),
        "budget entry placeholder"
    );
    assert_eq!(
        image.get(..16),
        Some(&[0x7f, b'E', b'L', b'F', 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0][..])
    );
    for (offset, width, expected) in [
        (16, 2, 2),
        (18, 2, 62),
        (20, 4, 1),
        (24, 8, 0x4000b0),
        (32, 8, 64),
        (40, 8, 0),
        (48, 4, 0),
        (52, 2, 64),
        (54, 2, 56),
        (56, 2, 2),
        (58, 2, 0),
        (60, 2, 0),
        (62, 2, 0),
        (64, 4, 1),
        (68, 4, 5),
        (72, 8, 0),
        (80, 8, 0x400000),
        (88, 8, 0x400000),
        (96, 8, image.len()),
        (104, 8, image.len()),
        (112, 8, 4096),
        (120, 4, 0x6474e551),
        (124, 4, 6),
        (128, 8, 0),
        (136, 8, 0),
        (144, 8, 0),
        (152, 8, 0),
        (160, 8, 0),
        (168, 8, 16),
    ] {
        assert_eq!(
            hia_word(image, offset, width),
            expected,
            "closed producer ELF field"
        );
    }
    let start = image
        .len()
        .checked_add(15)
        .unwrap_or_else(|| panic!("execution wrapper alignment overflow"))
        & !15;
    assert_eq!(
        execution.len(),
        start
            .checked_add(stub.len())
            .unwrap_or_else(|| panic!("execution wrapper extent overflow")),
        "wrapped execution extent"
    );
    assert_eq!(execution.get(..24), image.get(..24));
    assert_eq!(execution.get(32..96), image.get(32..96));
    assert_eq!(execution.get(112..image.len()), image.get(112..));
    assert!(
        execution[image.len()..start].iter().all(|byte| *byte == 0),
        "wrapped execution alignment"
    );
    assert_eq!(
        &execution[start..execution.len() - 8],
        &stub[..stub.len() - 8],
        "actual HIA-extracted launcher body"
    );
    assert_eq!(
        hia_word(execution, 24, 8),
        0x400000usize
            .checked_add(start)
            .unwrap_or_else(|| panic!("execution wrapper entry overflow"))
    );
    assert_eq!(hia_word(execution, 96, 8), execution.len());
    assert_eq!(hia_word(execution, 104, 8), execution.len());
    assert_eq!(
        hia_word(execution, execution.len() - 8, 8),
        0x4000b0,
        "original native CLI entry"
    );
}

fn hia_remainder_entry_packing(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    backend: &str,
    selection: &str,
) {
    let name = "producer_entry_packing";
    let parent = dir.join("native-elf-remainders");
    let calls = parent.join(name).join("calls").join(name);
    let digest = hia_json_hash(backend, "recipe_producer_entry_packing_sha256");
    let recipe = hia_archive_json(&parent.join("producer_entry_packing.json"), &digest);
    assert_eq!(
        hia_shared_fields(&recipe),
        36,
        "entry packing recipe inventory"
    );
    let image = hia_checked(
        &dir.join("native-producer/producer.elf"),
        &hia_json_hash(&recipe, "input_image_sha256"),
    );
    let stub = hia_checked(
        &dir.join("native-producer/budget.bin"),
        &hia_json_hash(&recipe, "stub_sha256"),
    );
    let product = hia_checked(
        &dir.join("native-producer/execution.elf"),
        &hia_json_hash(&recipe, "product_sha256"),
    );
    hia_remainder_wrapper(&image, &stub, &product);
    let total = product.len();
    let count = total.div_ceil(HIA_ENTRY_PACKING_WINDOW);
    let image_hash = hia_json_hash(selection, "producer_entry_packing_image_sha256");
    let source_hash = hia_sha256(&image);
    let stub_hash = hia_sha256(&stub);
    let output_hash = hia_sha256(&product);
    let observer_hash = hia_json_hash(selection, "packing_observer_sha256");
    for (key, value) in [
        ("schema", "\"codex.hia.native-elf-remainder-emission.v6\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-remainders-v1\""),
        ("operation", "\"producer_entry_packing\""),
        ("kernel", "\"producer_entry_packing\""),
        ("relative_input", "\"native-producer/producer.elf\""),
        ("relative_stub", "\"native-producer/budget.bin\""),
        ("relative_output", "\"native-producer/execution.elf\""),
        ("per_buffer_capacity", "1048576"),
        ("maximum_window_bytes", "1047312"),
        ("workspace_bytes", "0"),
        ("abi_status", "0"),
        ("source_unchanged", "true"),
        ("ordered_coverage", "true"),
        ("one_process_for_complete_operation", "true"),
        ("per_segment_limit_reset", "false"),
        ("budget_wall_seconds", "20"),
        ("budget_cpu_seconds", "10"),
    ] {
        hia_archive_expect(&recipe, key, value);
    }
    for (key, value) in [
        ("input_image_bytes", image.len()),
        ("stub_bytes", stub.len()),
        ("output_bytes", total),
        ("window_count", count),
        ("final_offset", total),
    ] {
        hia_archive_expect(&recipe, key, &value.to_string());
    }
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        hia_json_hash(backend, "kernel_producer_entry_packing_sha256")
    );
    for key in ["packing_observer_sha256", "packing_observer_driver_sha256"] {
        assert_eq!(hia_json_hash(&recipe, key), hia_json_hash(selection, key));
    }
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), image_hash);
    let _ = hia_shared_seconds(&recipe, "elapsed_seconds", 20.0);
    assert_eq!(hia_checked(&calls.join("source.elf"), &source_hash), image);
    assert_eq!(hia_checked(&calls.join("stub.bin"), &stub_hash), stub);
    assert_eq!(
        hia_checked(&calls.join("output.partial.bin"), &output_hash),
        product
    );
    assert_eq!(
        hia_checked(&calls.join("observer.py"), &observer_hash),
        hia_checked(
            &root.join("experimental/native_producer_entry_packing/child.py"),
            &observer_hash
        )
    );
    assert!(hia_checked(&calls.join("stderr"), &hia_sha256(b"")).is_empty());
    let request_hash = hia_json_hash(&recipe, "request_sha256");
    let request = hia_archive_json(&calls.join("request.json"), &request_hash);
    assert_eq!(
        hia_shared_fields(&request),
        11,
        "entry packing request inventory"
    );
    hia_archive_expect(
        &request,
        "schema",
        "\"codex.hia.producer-entry-packing-request.v1\"",
    );
    for (key, value) in [
        ("image_sha256", &image_hash),
        ("source_sha256", &source_hash),
        ("stub_sha256", &stub_hash),
    ] {
        assert_eq!(hia_json_hash(&request, key), *value);
    }
    hia_archive_expect(&request, "source_bytes", &image.len().to_string());
    assert!(
        hia_shared_uint(&request, "source_fd") >= 3,
        "entry packing inherited descriptor"
    );
    let suffix = "/native-elf-remainders/producer_entry_packing/calls/producer_entry_packing/";
    for (key, tail) in [
        (
            "image",
            "/native-elf-remainders/producer_entry_packing/kernel.image.bin".to_owned(),
        ),
        ("source_capture", format!("{suffix}source.elf")),
        ("stub", format!("{suffix}stub.bin")),
        ("invocation", format!("{suffix}invocation.json")),
    ] {
        hia_shared_path(&request, key, &tail);
    }
    let identity = hia_shared_nested(&request, "source_identity", "{", "}");
    assert_eq!(
        hia_shared_fields(&identity),
        5,
        "entry packing sealed source inventory"
    );
    hia_archive_expect(&identity, "bytes", &image.len().to_string());
    hia_archive_expect(&identity, "seals", "15");
    assert_eq!(hia_json_hash(&identity, "sha256"), source_hash);
    let _device = hia_shared_uint(&identity, "device");
    assert!(
        hia_shared_uint(&identity, "inode") > 0,
        "entry packing source inode"
    );
    let invocation_hash = hia_json_hash(&recipe, "invocation_sha256");
    let invocation = hia_archive_json(&calls.join("invocation.json"), &invocation_hash);
    assert_eq!(
        hia_shared_fields(&invocation),
        33,
        "entry packing invocation inventory"
    );
    for (key, value) in [
        (
            "schema",
            "\"codex.hia.producer-entry-packing-invocation.v1\"",
        ),
        ("status", "\"returned\""),
        ("input_unchanged", "true"),
        ("ordered_coverage", "true"),
        ("dumpable", "0"),
        ("per_buffer_capacity", "1048576"),
        ("maximum_window_bytes", "1047312"),
        ("workspace_bytes", "0"),
        ("one_process_for_complete_operation", "true"),
        ("per_segment_limit_reset", "false"),
        ("runtime_python", "true"),
        ("runtime_linker", "false"),
        ("producer_executed", "false"),
        ("forbidden_compiler_modules_loaded", "[]"),
    ] {
        hia_archive_expect(&invocation, key, value);
    }
    for (key, value) in [
        ("request_sha256", &request_hash),
        ("image_sha256", &image_hash),
        ("source_sha256", &source_hash),
        ("stub_sha256", &stub_hash),
        ("output_sha256", &output_hash),
    ] {
        assert_eq!(hia_json_hash(&invocation, key), *value);
    }
    for (key, value) in [
        ("source_bytes", image.len()),
        ("stub_bytes", stub.len()),
        ("output_bytes", total),
        ("final_offset", total),
    ] {
        hia_archive_expect(&invocation, key, &value.to_string());
    }
    assert_eq!(
        hia_json_field(&invocation, "source_capture"),
        hia_json_field(&request, "source_capture")
    );
    assert_eq!(
        hia_shared_compact(&hia_shared_nested(&invocation, "source_identity", "{", "}")),
        hia_shared_compact(&identity)
    );
    assert_eq!(
        hia_shared_compact(&hia_shared_nested(&invocation, "limits", "{", "}")),
        "{\"0\":[10,10],\"1\":[16777216,16777216],\"3\":[8388608,8388608],\"4\":[0,0],\"7\":[32,32],\"9\":[268435456,268435456]}",
        "entry packing original process limits"
    );
    assert!(
        hia_json_field(&invocation, "proc_limits").contains("Max cpu time"),
        "entry packing process limits capture"
    );
    let pid = hia_shared_uint(&invocation, "pid");
    let ticks = hia_shared_uint(&invocation, "process_start_ticks");
    assert!(pid > 0 && ticks > 0, "entry packing process identity");
    hia_archive_expect(&recipe, "pid", &pid.to_string());
    hia_archive_expect(&recipe, "process_start_ticks", &ticks.to_string());
    let elapsed = hia_shared_uint(&invocation, "elapsed_ns");
    assert!(
        elapsed <= 20_000_000_000usize,
        "entry packing child cumulative deadline"
    );
    let user = hia_shared_seconds(&invocation, "cpu_user_seconds", 10.0);
    let system = hia_shared_seconds(&invocation, "cpu_system_seconds", 10.0);
    assert!(user + system <= 10.0, "entry packing complete CPU budget");
    let windows = hia_entry_packing_windows(&invocation, count, 17);
    let (mut offset, mut native_elapsed) = (0usize, 0usize);
    for window in windows {
        let written = HIA_ENTRY_PACKING_WINDOW.min(total - offset);
        let frame = hia_entry_packing_frame(&image, &stub, offset, written);
        for (key, value) in [
            ("offset", offset),
            ("written", written),
            ("total", total),
            ("pid", pid),
            ("process_start_ticks", ticks),
            ("input_bytes", frame.len()),
            ("output_capacity", 1 << 20),
            ("abi_status", 0),
            ("workspace_bytes", 0),
        ] {
            hia_archive_expect(&window, key, &value.to_string());
        }
        for key in [
            "input_unchanged",
            "request_tail_guards_unchanged",
            "output_guards_unchanged",
            "workspace_guards_unchanged",
        ] {
            hia_archive_expect(&window, key, "true");
        }
        assert_eq!(hia_json_hash(&window, "input_sha256"), hia_sha256(&frame));
        let actual = &product[offset..offset + written];
        assert_eq!(hia_json_hash(&window, "sha256"), hia_sha256(actual));
        let mut buffer = vec![0xa5; 1 << 20];
        buffer[..written].copy_from_slice(actual);
        assert_eq!(
            hia_json_hash(&window, "output_buffer_sha256"),
            hia_sha256(&buffer)
        );
        native_elapsed = native_elapsed
            .checked_add(hia_shared_uint(&window, "native_elapsed_ns"))
            .unwrap_or_else(|| panic!("entry packing duration overflow"));
        offset = offset
            .checked_add(written)
            .unwrap_or_else(|| panic!("entry packing offset overflow"));
    }
    assert_eq!(offset, total, "entry packing complete coverage");
    assert!(
        native_elapsed <= elapsed,
        "entry packing cumulative window duration"
    );
    let driver = hia_archive_json(
        &calls.join("driver.json"),
        &hia_json_hash(&recipe, "driver_sha256"),
    );
    assert_eq!(
        hia_shared_fields(&driver),
        39,
        "entry packing driver inventory"
    );
    for (key, value) in [
        ("schema", "\"codex.hia.producer-entry-packing-driver.v1\""),
        ("status", "\"returned\""),
        ("returncode", "0"),
        ("budget_wall_seconds", "20"),
        ("budget_cpu_seconds", "10"),
        ("segments_share_one_process", "true"),
        ("per_segment_limit_reset", "false"),
        ("runtime_python", "true"),
        ("runtime_linker", "false"),
        ("producer_executed", "false"),
        (
            "budget_scope",
            "\"one child CPU limit; one cumulative packing deadline including host custody\"",
        ),
        ("stdout_file", "\"output.partial.bin\""),
        ("source_file", "\"source.elf\""),
        ("stub_file", "\"stub.bin\""),
        ("ordered_coverage", "true"),
        ("input_unchanged", "true"),
        ("stderr_bytes", "0"),
    ] {
        hia_archive_expect(&driver, key, value);
    }
    for (key, value) in [
        ("source_bytes", image.len()),
        ("stub_bytes", stub.len()),
        ("output_bytes", total),
        ("stdout_bytes", total),
        ("chunks", count),
        ("pid", pid),
        ("process_start_ticks", ticks),
        ("final_offset", total),
    ] {
        hia_archive_expect(&driver, key, &value.to_string());
    }
    for (key, value) in [
        ("observer_sha256", &observer_hash),
        ("image_sha256", &image_hash),
        ("source_sha256", &source_hash),
        ("stub_sha256", &stub_hash),
        ("request_sha256", &request_hash),
        ("invocation_sha256", &invocation_hash),
        ("output_sha256", &output_hash),
        ("stdout_sha256", &output_hash),
    ] {
        assert_eq!(hia_json_hash(&driver, key), *value);
    }
    assert_eq!(hia_json_hash(&driver, "stderr_sha256"), hia_sha256(b""));
    assert_eq!(
        hia_shared_compact(&hia_shared_nested(&driver, "source_identity", "{", "}")),
        hia_shared_compact(&identity)
    );
    let _ = hia_shared_seconds(&driver, "elapsed_seconds", 20.0);
    let command = hia_shared_nested(&driver, "command", "[", "]");
    let arguments: Vec<_> = command.lines().collect();
    assert_eq!(arguments.len(), 8, "entry packing launch argument count");
    assert_eq!(arguments[0], "[");
    assert!(
        arguments[1].starts_with("  \"/") && arguments[1].ends_with("\","),
        "entry packing absolute interpreter"
    );
    let interpreter = arguments[1]
        .rsplit('/')
        .next()
        .unwrap_or_else(|| panic!("entry packing interpreter basename"))
        .strip_suffix("\",")
        .unwrap_or_else(|| panic!("entry packing interpreter argument suffix"));
    assert!(
        interpreter.starts_with("python3")
            && interpreter[7..]
                .bytes()
                .all(|b| b.is_ascii_digit() || b == b'.'),
        "entry packing Python launcher"
    );
    for (index, flag) in [(2, "-I"), (3, "-S"), (4, "-B")] {
        assert_eq!(
            arguments[index],
            format!("  \"{flag}\","),
            "entry packing isolated observer argument"
        );
    }
    assert!(
        arguments[5].starts_with("  \"/")
            && arguments[5].ends_with(&format!("{suffix}observer.py\",")),
        "entry packing observer path"
    );
    assert!(
        arguments[6].starts_with("  \"/")
            && arguments[6].ends_with(&format!("{suffix}request.json\"")),
        "entry packing request path"
    );
    assert_eq!(arguments[7], "]");
    let removed = hia_json_field(&driver, "removed_selector_keys");
    if removed != "[]" {
        let names = hia_shared_nested(&driver, "removed_selector_keys", "[", "]");
        let mut last = "";
        for line in names.lines().skip(1).take_while(|line| *line != "]") {
            let name = line
                .strip_prefix("  \"")
                .and_then(|v| v.strip_suffix("\",").or_else(|| v.strip_suffix('"')))
                .unwrap_or_else(|| panic!("entry packing removed selector format"));
            assert!(
                name.starts_with("HEPTA_") && name != "HEPTA_RUNTIME_JOB_ID" && name > last,
                "entry packing removed selector inventory"
            );
            last = name;
        }
    }
    let job = hia_json_field(&driver, "runtime_job_id");
    assert!(
        job == "null" || (job.starts_with('"') && job.ends_with('"')),
        "entry packing runtime job identity"
    );
    let producer = hia_archive_json(
        &dir.join("native-producer/producer-receipt.json"),
        &hia_json_hash(report, "native_producer_receipt_sha256"),
    );
    hia_archive_expect(&producer, "schema", hia_remainder_producer_schema(report));
    hia_archive_expect(
        &producer,
        "entry_packing_backend",
        "\"native-hia-producer-entry-window-v1\"",
    );
    assert_eq!(
        hia_json_hash(&producer, "entry_packing_recipe_sha256"),
        digest
    );
    assert_eq!(hia_json_hash(&producer, "producer_sha256"), source_hash);
    assert_eq!(
        hia_json_hash(&producer, "execution_image_sha256"),
        output_hash
    );
}

const HIA_ENTRY_PACKING_WINDOW: usize = (1 << 20) - 64 - 176 - 1024;

fn hia_entry_packing_frame(image: &[u8], stub: &[u8], offset: usize, count: usize) -> Vec<u8> {
    assert!(image.len() >= 176, "entry packing source header");
    assert!(
        (8..=1024).contains(&stub.len()),
        "entry packing stub extent"
    );
    assert!(
        stub[stub.len() - 8..].iter().all(|byte| *byte == 0),
        "entry packing placeholder"
    );
    let aligned = image
        .len()
        .checked_add(15)
        .unwrap_or_else(|| panic!("entry packing alignment overflow"))
        & !15;
    let total = aligned
        .checked_add(stub.len())
        .unwrap_or_else(|| panic!("entry packing total extent overflow"));
    let _entry = aligned
        .checked_add(0x400000)
        .unwrap_or_else(|| panic!("entry packing entry address overflow"));
    assert!(
        offset < total && (1..=HIA_ENTRY_PACKING_WINDOW).contains(&count),
        "entry packing window"
    );
    assert!(count <= total - offset, "entry packing window extent");
    let payload_start = image.len().min(offset.max(176));
    let payload_end = payload_start.max(
        image.len().min(
            offset
                .checked_add(count)
                .unwrap_or_else(|| panic!("entry packing payload extent overflow")),
        ),
    );
    let mut frame = Vec::with_capacity(240 + stub.len() + payload_end - payload_start);
    for word in [1usize, image.len(), stub.len(), offset, count, 0, 0, 0] {
        frame.extend_from_slice(
            &u64::try_from(word)
                .unwrap_or_else(|_| panic!("entry packing frame word range"))
                .to_le_bytes(),
        );
    }
    frame.extend_from_slice(&image[..176]);
    frame.extend_from_slice(stub);
    frame.extend_from_slice(&image[payload_start..payload_end]);
    assert!(
        frame.len() <= 1 << 20,
        "entry packing per-buffer input limit"
    );
    frame
}

fn hia_entry_packing_windows(text: &str, count: usize, fields: usize) -> Vec<String> {
    let nested = hia_shared_nested(text, "chunks", "[", "]");
    let lines: Vec<_> = nested.lines().collect();
    let mut cursor = 1;
    let mut windows = Vec::new();
    while cursor + 1 < lines.len() {
        assert_eq!(lines[cursor], "  {", "entry packing window object");
        cursor += 1;
        let start = cursor;
        while cursor < lines.len() && !matches!(lines[cursor], "  }" | "  },") {
            cursor += 1;
        }
        assert!(cursor < lines.len(), "entry packing window close");
        let body = lines[start..cursor]
            .iter()
            .map(|line| {
                line.strip_prefix("  ")
                    .unwrap_or_else(|| panic!("entry packing window indentation"))
            })
            .collect::<Vec<_>>()
            .join("\n");
        windows.push(format!("{{\n{body}\n}}\n"));
        assert_eq!(
            hia_shared_fields(
                windows
                    .last()
                    .unwrap_or_else(|| panic!("entry packing window present"))
            ),
            fields,
            "entry packing window fields"
        );
        let last = lines[cursor] == "  }";
        cursor += 1;
        assert_eq!(
            last,
            cursor + 1 == lines.len(),
            "entry packing window delimiter"
        );
    }
    assert_eq!(
        cursor + 1,
        lines.len(),
        "entry packing window trailing content"
    );
    assert!(count > 0, "entry packing nonempty coverage");
    assert_eq!(windows.len(), count, "entry packing complete window count");
    windows
}

fn hia_remainder_compiler_request(
    raw: &[u8],
    namespace: &str,
    module: &str,
    image: &str,
    source: &str,
    capacity: usize,
) {
    assert!(
        raw.is_ascii() && !raw.contains(&b'\r'),
        "archive request ASCII/LF"
    );
    let text = std::str::from_utf8(raw).unwrap_or_else(|_| panic!("archive request UTF8"));
    let body = text
        .strip_prefix('{')
        .and_then(|s| s.strip_suffix("}\n"))
        .unwrap_or_else(|| panic!("archive request canonical object"));
    let bytes = body.as_bytes();
    let (mut quoted, mut start, mut index) = (false, 0, 0);
    let mut parts = Vec::new();
    while index < bytes.len() {
        match bytes[index] {
            b'\\' if quoted => {
                index += 1;
                let escaped = *bytes.get(index).unwrap_or_else(|| panic!("request escape"));
                if escaped == b'u' {
                    let digits = bytes
                        .get(index + 1..index + 5)
                        .unwrap_or_else(|| panic!("request unicode escape"));
                    assert!(
                        digits.iter().all(u8::is_ascii_hexdigit),
                        "request unicode digits"
                    );
                    index += 4;
                } else {
                    assert!(
                        matches!(
                            escaped,
                            b'"' | b'\\' | b'/' | b'b' | b'f' | b'n' | b'r' | b't'
                        ),
                        "request escape"
                    );
                }
            }
            b'"' => quoted = !quoted,
            b',' if !quoted => {
                parts.push(&body[start..index]);
                start = index + 1;
            }
            byte => assert!(byte >= b' ', "request control byte"),
        }
        index += 1;
    }
    assert!(!quoted, "request unterminated string");
    parts.push(&body[start..]);
    let keys = [
        "capacity",
        "format",
        "image",
        "image_sha256",
        "output",
        "source",
        "source_sha256",
        "workspace_fill",
        "workspace_size",
    ];
    assert_eq!(parts.len(), keys.len(), "archive request field inventory");
    let mut values = std::collections::BTreeMap::new();
    for (index, (key, part)) in keys.iter().zip(parts).enumerate() {
        let prefix = format!("{}\"{key}\": ", if index == 0 { "" } else { " " });
        let value = part
            .strip_prefix(&prefix)
            .unwrap_or_else(|| panic!("request field order"));
        values.insert(*key, value);
    }
    for (key, expected) in [
        ("capacity", capacity.to_string()),
        ("format", "\"flat-x86-64\"".to_owned()),
        ("image_sha256", format!("\"{image}\"")),
        ("source_sha256", format!("\"{source}\"")),
        ("workspace_fill", "0".to_owned()),
        ("workspace_size", "1048576".to_owned()),
    ] {
        assert_eq!(values[key], expected, "archive request {key}");
    }
    for (key, suffix) in [
        ("image", "/bootstrap/B3.image.bin".to_owned()),
        ("source", format!("/{namespace}/{module}.input.bin")),
        ("output", format!("/{namespace}/{module}.output.bin")),
    ] {
        let value = values[key];
        assert!(
            value.starts_with("\"/") && value.ends_with(&format!("{suffix}\"")),
            "archive request path"
        );
        let mut escaped = false;
        for byte in &value.as_bytes()[1..value.len() - 1] {
            if escaped {
                escaped = false;
            } else if *byte == b'\\' {
                escaped = true;
            } else {
                assert_ne!(*byte, b'"', "request path has unescaped quote");
            }
        }
        assert!(!escaped, "request path trailing escape");
    }
}
