// Admission for the explicitly bootstrapped FD/launcher ELF auxiliaries.
// These records bind captured bytes and checked repository source. They do not
// authenticate receipts against an owner who can replace the entire build.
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
    for (key, expected) in [
        ("schema", "\"codex.hia.native-elf-remainders-backend.v2\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-remainders-v1\""),
        ("phase", "\"ordinary-native-auxiliary-bootstrap\""),
        ("compile_mode", "\"native-selfhost\""),
        ("kernel_count", "2"),
        ("source_cli_selected", if cli { "true" } else { "false" }),
        ("operation_count", if cli { "2" } else { "1" }),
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
    assert_eq!(
        hia_naming_names(&backend, "kernels"),
        ["fd_rename", "launcher_text"]
    );
    let operations = if cli {
        vec!["launcher_text", "fd_adapter"]
    } else {
        vec!["fd_adapter"]
    };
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
        2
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
        "\"codex.hia.native-elf-remainders-selection.v2\"",
    );
    hia_archive_expect(selection, "backend", "\"native-hia-elf-remainders-v1\"");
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
    for (name, module) in [
        ("fd_rename", "codex_native_fd_elf_naming"),
        ("launcher_text", "codex_native_launcher_text"),
    ] {
        hia_remainder_kernel(root, dir, link, &backend, selection, name, module);
    }
    for operation in operations {
        hia_remainder_operation(dir, report, link, &backend, selection, operation);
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
        ("schema", "\"codex.hia.native-elf-remainder-kernel.v2\""),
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
    let source = hia_checked(
        &root.join(format!("experimental/native_elf_remainders/{name}.hepta")),
        &source_hash,
    );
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
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    backend: &str,
    selection: &str,
    operation: &str,
) {
    let (name, input_file, output_file, input_bytes, output_bytes) = match operation {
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
        ("schema", "\"codex.hia.native-elf-remainder-emission.v2\""),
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
    if operation == "fd_adapter" {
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
        hia_archive_expect(
            &producer,
            "schema",
            "\"codex.hia.native-source-producer.v3\"",
        );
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
    let start = image.len().checked_add(15).unwrap() & !15;
    assert_eq!(
        execution.len(),
        start.checked_add(stub.len()).unwrap(),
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
        0x400000usize.checked_add(start).unwrap()
    );
    assert_eq!(hia_word(execution, 96, 8), execution.len());
    assert_eq!(hia_word(execution, 104, 8), execution.len());
    assert_eq!(
        hia_word(execution, execution.len() - 8, 8),
        0x4000b0,
        "original native CLI entry"
    );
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
