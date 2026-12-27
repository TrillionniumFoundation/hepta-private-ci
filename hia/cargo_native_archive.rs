// Admission for the separately selected HIA archive backend.
// This preserves captured-byte identity; it is not authentication against an
// adversary who owns all source and build receipts.
#[derive(Clone, Copy, PartialEq, Eq)]
enum HiaArchiveBackend {
    Gnu,
    Native,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum HiaObjectNaming {
    Gnu,
    Native,
}

struct HiaLink<'a> {
    fields: std::collections::BTreeMap<&'static str, &'a str>,
    mode: &'static str,
    backend: HiaArchiveBackend,
    naming: HiaObjectNaming,
    schema: &'static str,
}

impl<'a> HiaLink<'a> {
    fn value(&self, key: &str) -> &'a str {
        self.fields
            .get(key)
            .copied()
            .unwrap_or_else(|| panic!("link field {key}"))
    }
}

fn hia_parse_link<'a>(raw: &'a [u8], prefix: &str, fixed: &[&'static str]) -> HiaLink<'a> {
    assert!(
        raw.is_ascii() && !raw.contains(&b'\r') && raw.ends_with(b"\n"),
        "canonical link receipt"
    );
    let text = std::str::from_utf8(raw).unwrap_or_else(|_| panic!("link receipt UTF8"));
    let lines: Vec<_> = text
        .strip_suffix('\n')
        .unwrap_or_else(|| panic!("canonical link receipt newline"))
        .split('\n')
        .collect();
    let legacy = format!("{prefix}.v1");
    let producer = format!("{prefix}.v2");
    let archive = format!("{prefix}.v3");
    let named = format!("{prefix}.v5");
    let shared = format!("{prefix}.v6");
    assert!(
        matches!(lines.first(), Some(&s) if s == legacy || s == producer || s == archive || s == named || s == shared),
        "link schema"
    );
    let selected_shared = lines[0] == shared;
    let backend = if lines[0] == archive {
        HiaArchiveBackend::Native
    } else if lines[0] == named || selected_shared {
        match lines.get(fixed.len() + 1).copied() {
            Some("archive_backend=native-hia-ar-v1") => HiaArchiveBackend::Native,
            Some("archive_backend=gnu-ar-crsD") => HiaArchiveBackend::Gnu,
            _ => panic!("archive backend selection"),
        }
    } else {
        HiaArchiveBackend::Gnu
    };
    let mut keys = fixed.to_vec();
    if backend == HiaArchiveBackend::Native {
        keys.extend([
            "archive_backend",
            "archive_backend_receipt_sha256",
            "archive_recipe_sha256",
        ]);
    } else if lines[0] == named || selected_shared {
        keys.push("archive_backend");
    }
    let naming = if lines[0] == named {
        HiaObjectNaming::Native
    } else if selected_shared {
        match lines.get(keys.len() + 1).copied() {
            Some("naming_backend=native-hia-elf-name-v2") => HiaObjectNaming::Native,
            Some("naming_backend=gnu-objcopy-f0") => HiaObjectNaming::Gnu,
            _ => panic!("shared build naming selection"),
        }
    } else {
        HiaObjectNaming::Gnu
    };
    if naming == HiaObjectNaming::Native {
        keys.extend([
            "naming_backend",
            "naming_backend_receipt_sha256",
            "naming_recipe_sha256",
        ]);
    } else if selected_shared {
        keys.push("naming_backend");
    }
    if selected_shared {
        let expected = match prefix {
            "codex.hia.static-link" => "shared_backend=native-hia-elf-shared-stream-v1",
            "codex.hia.fd-static-link" => "shared_backend=gnu-ld-fd-boundary",
            _ => panic!("shared link profile"),
        };
        assert_eq!(
            lines.get(keys.len() + 1).copied(),
            Some(expected),
            "shared backend/profile"
        );
        keys.extend(["shared_backend", "shared_backend_receipt_sha256"]);
        if prefix == "codex.hia.static-link" {
            keys.extend(["shared_raw_recipe_sha256", "shared_named_recipe_sha256"]);
        }
    }
    let schema = if selected_shared {
        "codex.hia.native-build.v6"
    } else if lines[0] == named {
        "codex.hia.native-build.v5"
    } else if lines[0] == archive {
        "codex.hia.native-build.v3"
    } else if lines[0] == producer {
        "codex.hia.native-build.v2"
    } else {
        "codex.hia.native-build.v1"
    };
    assert_eq!(lines.len(), keys.len() + 1, "link receipt field count");
    let mut fields = std::collections::BTreeMap::new();
    for (key, line) in keys.into_iter().zip(&lines[1..]) {
        let value = line
            .strip_prefix(&format!("{key}="))
            .unwrap_or_else(|| panic!("link field order"));
        assert!(!value.is_empty(), "empty link field");
        fields.insert(key, value);
    }
    let actual = *fields.get("mode").unwrap_or_else(|| panic!("link mode"));
    let mode = match actual {
        "native-selfhost" => {
            assert_ne!(
                lines[0], producer,
                "source producer receipt requires source producer mode"
            );
            "native-selfhost"
        }
        HIA_PRODUCER_MODE => {
            assert_ne!(
                lines[0], legacy,
                "legacy receipt cannot claim source producer"
            );
            HIA_PRODUCER_MODE
        }
        _ => panic!("unknown native compile mode"),
    };
    HiaLink {
        fields,
        mode,
        backend,
        naming,
        schema,
    }
}

fn hia_archive_json(path: &std::path::Path, digest: &str) -> String {
    String::from_utf8(hia_checked(path, digest)).unwrap_or_else(|_| panic!("archive JSON UTF8"))
}

fn hia_archive_expect(text: &str, key: &str, expected: &str) {
    assert_eq!(hia_json_field(text, key), expected, "archive field {key}");
}

fn hia_archive_limits(text: &str, capacity: usize, workspace: usize) {
    hia_archive_expect(text, "limits", "{");
    let lines: Vec<_> = text.lines().collect();
    let begin = lines
        .iter()
        .position(|line| *line == "  \"limits\": {")
        .unwrap_or_else(|| panic!("observer limits header"));
    let end = (begin + 1..lines.len())
        .find(|i| matches!(lines[*i], "  }" | "  },"))
        .unwrap_or_else(|| panic!("observer limits end"));
    assert_eq!(end - begin - 1, 6, "observer limit inventory");
    let nested = lines[begin + 1..end]
        .iter()
        .map(|line| {
            line.strip_prefix("  ")
                .unwrap_or_else(|| panic!("observer limits indentation"))
        })
        .collect::<Vec<_>>()
        .join("\n");
    for (key, expected) in [
        ("cpu_seconds", "10".to_owned()),
        ("address_bytes", "268435456".to_owned()),
        ("stack_bytes", "8388608".to_owned()),
        ("core_dumpable", "false".to_owned()),
        ("output_capacity", capacity.to_string()),
        ("workspace_bytes", workspace.to_string()),
    ] {
        hia_archive_expect(&nested, key, &expected);
    }
}

fn hia_admit_archive(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    members: &[(&str, &[u8])],
    archive: &[u8],
) {
    for (key, path) in [
        ("archive_driver_sha256", "native_archive_backend.py"),
        ("archive_cargo_helper_sha256", "cargo_native_archive.rs"),
    ] {
        hia_checked(&root.join(path), &hia_json_hash(report, key));
    }
    if link.backend == HiaArchiveBackend::Gnu {
        hia_archive_expect(report, "archive_backend", "\"gnu-ar-crsD\"");
        assert!(
            !report
                .lines()
                .any(|line| line.starts_with("  \"native_archive_receipt_sha256\":")),
            "legacy archive receipt contains native evidence"
        );
        return;
    }
    let mode = "native-hia-ar-v1";
    assert_eq!(link.value("archive_backend"), mode, "archive link backend");
    hia_archive_expect(report, "schema", &format!("\"{}\"", link.schema));
    hia_archive_expect(report, "archive_backend", &format!("\"{mode}\""));
    assert_eq!(
        hia_json_hash(report, "native_archive_receipt_sha256"),
        link.value("archive_backend_receipt_sha256")
    );
    let directory = dir.join("native-archive");
    let backend = hia_archive_json(
        &directory.join("backend.json"),
        link.value("archive_backend_receipt_sha256"),
    );
    for (key, expected) in [
        ("schema", "\"codex.hia.native-archive-backend.v2\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-ar-v1\""),
        ("inputs_unchanged", "true"),
        ("runtime_python", "true"),
        ("runtime_ar", "false"),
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
        ("archive_driver_sha256", "native_archive_backend.py"),
        ("archive_cargo_helper_sha256", "cargo_native_archive.rs"),
        ("archive_selection_sha256", "native_archive.selection.json"),
        (
            "archive_source_sha256",
            "experimental/native_archive/archive_emit.hepta",
        ),
        (
            "archive_contract_sha256",
            "experimental/native_archive/contract.json",
        ),
    ] {
        hia_checked(&root.join(file), &hia_json_hash(&backend, key));
    }
    let canonical = hia_checked(
        &root.join("native_archive.selection.json"),
        &hia_json_hash(&backend, "archive_selection_sha256"),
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
        "\"codex.hia.native-archive-selection.v2\"",
    );
    hia_archive_expect(selection, "backend", "\"native-hia-ar-v1\"");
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
        hia_json_hash(&backend, "archive_source_sha256")
    );
    assert_eq!(
        hia_json_hash(selection, "contract_sha256"),
        hia_json_hash(&backend, "archive_contract_sha256")
    );
    let kernel_digest = hia_json_hash(&backend, "kernel_receipt_sha256");
    let kernel = hia_archive_json(&directory.join("kernel.json"), &kernel_digest);
    for (key, expected) in [
        ("schema", "\"codex.hia.native-archive-kernel.v2\""),
        ("image_format", "\"flat-x86-64\""),
        ("ld_invoked", "false"),
        ("status", "\"built\""),
        ("backend", "\"native-hia-ar-v1\""),
        ("entry_profile", "\"borrowed-buffers-u32-v1\""),
        ("auxiliary", "\"native_archive_kernel\""),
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
    let object = hia_checked(&dir.join("native_archive_kernel.o"), &object_digest);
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
        &root.join("experimental/native_archive/archive_emit.hepta"),
        &hia_json_hash(selection, "source_sha256"),
    );
    let prefix = b"hia-asm.v1 hepta.hia.program.v9 codex_native_archive\n";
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
            &dir.join("native_archive_kernel.input.bin"),
            &prepared_digest
        ),
        prepared
    );
    let compilation = hia_archive_json(
        &directory.join("kernel-compilation.json"),
        &hia_json_hash(&kernel, "compilation_sha256"),
    );
    hia_archive_expect(&compilation, "case", "\"native_archive_kernel\"");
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
    hia_archive_expect(
        &backend,
        "module_count",
        &hia_json_field(report, "native_archive_module_count"),
    );
    let module = link.value("module");
    assert_eq!(
        hia_json_hash(&backend, &format!("recipe_{module}_sha256")),
        link.value("archive_recipe_sha256")
    );
    let recipe = hia_archive_json(
        &directory.join(format!("{module}.json")),
        link.value("archive_recipe_sha256"),
    );
    let profile = match members.len() {
        1 => "pure",
        2 => "fd",
        _ => panic!("archive member inventory"),
    };
    for (key, expected) in [
        ("schema", "\"codex.hia.native-archive-emission.v2\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-ar-v1\""),
        ("abi_status", "0"),
        ("workspace_bytes", "0"),
        ("ar_invoked", "false"),
        ("source_unchanged", "true"),
    ] {
        hia_archive_expect(&recipe, key, expected);
    }
    hia_archive_expect(&recipe, "module", &format!("\"{module}\""));
    hia_archive_expect(&recipe, "profile", &format!("\"{profile}\""));
    hia_archive_expect(&recipe, "member_count", &members.len().to_string());
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        kernel_digest
    );
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), image_digest);
    let object_bytes = members.iter().map(|(_, bytes)| bytes.len()).sum::<usize>();
    let capacity = object_bytes
        .checked_add(512)
        .unwrap_or_else(|| panic!("archive capacity overflow"));
    assert!(
        capacity <= 1 << 20,
        "archive exceeds original observer budget"
    );
    let second_bytes = members.get(1).map_or(0, |(_, bytes)| bytes.len());
    let mut packet = Vec::with_capacity(object_bytes + 32);
    for word in [
        1,
        members.len() as u64,
        members[0].1.len() as u64,
        second_bytes as u64,
    ] {
        packet.extend_from_slice(&word.to_le_bytes());
    }
    for (index, (name, bytes)) in members.iter().enumerate() {
        packet.extend_from_slice(bytes);
        hia_archive_expect(
            &recipe,
            &format!("member{index}_name"),
            &format!("\"{name}\""),
        );
        hia_archive_expect(
            &recipe,
            &format!("member{index}_bytes"),
            &bytes.len().to_string(),
        );
        assert_eq!(
            hia_json_hash(&recipe, &format!("member{index}_sha256")),
            hia_sha256(bytes)
        );
    }
    let packet_digest = hia_sha256(&packet);
    hia_archive_expect(&recipe, "packet_bytes", &packet.len().to_string());
    hia_archive_expect(&recipe, "output_capacity", &capacity.to_string());
    hia_archive_expect(&recipe, "output_bytes", &archive.len().to_string());
    assert_eq!(hia_json_hash(&recipe, "packet_sha256"), packet_digest);
    assert_eq!(
        hia_json_hash(&recipe, "archive_sha256"),
        hia_sha256(archive)
    );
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
        "native-archive",
        module,
        &image_digest,
        &packet_digest,
        capacity,
    );
    let buffer = hia_checked(
        &calls.join(format!("{module}.output.bin")),
        &hia_json_hash(&recipe, "output_buffer_sha256"),
    );
    assert_eq!(buffer.len(), capacity, "observer output capacity");
    assert_eq!(
        buffer.get(..archive.len()),
        Some(archive),
        "observer archive bytes"
    );
    assert!(
        buffer[archive.len()..].iter().all(|byte| *byte == 0xa5),
        "observer changed output suffix"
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
    hia_archive_expect(&invocation, "result_u64", &archive.len().to_string());
    hia_archive_expect(&invocation, "core_u32", &archive.len().to_string());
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
}

fn hia_observer_request(
    raw: &[u8],
    namespace: &str,
    module: &str,
    image: &str,
    source: &str,
    capacity: usize,
) {
    hia_observer_request_paths(
        raw,
        HiaObserverNamespaces {
            image: namespace,
            calls: namespace,
        },
        module,
        image,
        source,
        capacity,
    );
}

struct HiaObserverNamespaces<'a> {
    image: &'a str,
    calls: &'a str,
}

fn hia_observer_request_paths(
    raw: &[u8],
    namespaces: HiaObserverNamespaces<'_>,
    module: &str,
    image: &str,
    source: &str,
    capacity: usize,
) {
    let HiaObserverNamespaces {
        image: image_namespace,
        calls: namespace,
    } = namespaces;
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
        ("workspace_size", "0".to_owned()),
    ] {
        assert_eq!(values[key], expected, "archive request {key}");
    }
    for (key, suffix) in [
        ("image", format!("/{image_namespace}/kernel.image.bin")),
        ("source", format!("/{namespace}/calls/{module}.input.bin")),
        ("output", format!("/{namespace}/calls/{module}.output.bin")),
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
