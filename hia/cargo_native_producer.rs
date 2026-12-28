// Distinct admission for the explicitly selected source-package CLI.
// Like the existing receipt, this binds captured artifacts and local source;
// it is not authentication against a malicious owner of the entire build.
const HIA_PRODUCER_MODE: &str = "native-selfhost-source-bundle-v1";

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
    if mode == "native-selfhost" {
        return;
    }
    let native_launcher = hia_json_field(report, "object_naming") == "\"native-hia-elf-name-v2\"";
    let directory = dir.join("native-producer");
    let raw = hia_checked(
        &directory.join("producer-receipt.json"),
        &hia_json_hash(report, "native_producer_receipt_sha256"),
    );
    let receipt = std::str::from_utf8(&raw).unwrap_or_else(|_| panic!("producer receipt UTF8"));
    let leaf_schema = if native_launcher {
        "\"codex.hia.native-source-producer.v4\""
    } else {
        "\"codex.hia.native-source-producer.v2\""
    };
    hia_producer_inventory(root, dir, report, receipt, compiler, leaf_schema);
}

fn hia_producer_leaf(
    root: &std::path::Path,
    directory: &std::path::Path,
    receipt: &str,
    compiler: &str,
    schema: &str,
) {
    let native_launcher = schema == "\"codex.hia.native-source-producer.v4\"";
    for (key, value) in [
        ("schema", schema),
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
    let limits = hia_producer_object(receipt, "limits");
    assert_eq!(
        hia_producer_field_count(&limits),
        10,
        "producer resource limit fields"
    );
    for key in [
        "cpu_seconds",
        "address_bytes",
        "stack_bytes",
        "file_bytes",
        "descriptors",
        "core_bytes",
        "core_dumpable",
        "wall_seconds",
        "member_output_capacity",
        "compiler_workspace_bytes",
    ] {
        assert_eq!(
            hia_json_field(&limits, key),
            hia_json_field(receipt, &format!("budget_{key}")),
            "producer nested resource limit {key}"
        );
    }
    let environment = hia_producer_object(receipt, "environment");
    assert_eq!(
        hia_producer_field_count(&environment),
        1,
        "producer environment inventory"
    );
    assert_eq!(
        hia_json_field(&environment, "PATH"),
        "\"\"",
        "producer empty executable search path"
    );
    if native_launcher {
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
        ("producer_batches_driver_sha256", "native_source_batches.py"),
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

fn hia_producer_object(text: &str, key: &str) -> String {
    assert_eq!(hia_json_field(text, key), "{", "producer object {key}");
    let prefix = format!("  \"{key}\": {{");
    let lines: Vec<_> = text.lines().collect();
    let start = lines
        .iter()
        .position(|line| *line == prefix)
        .unwrap_or_else(|| panic!("producer object start {key}"));
    let end = (start + 1..lines.len())
        .find(|index| matches!(lines[*index], "  }" | "  },"))
        .unwrap_or_else(|| panic!("producer object end {key}"));
    let mut result = String::from("{\n");
    for line in &lines[start + 1..end] {
        result.push_str(
            line.strip_prefix("  ")
                .unwrap_or_else(|| panic!("producer object indentation {key}")),
        );
        result.push('\n');
    }
    result.push_str("}\n");
    result
}

fn hia_producer_field_count(text: &str) -> usize {
    text.lines().filter(|line| line.starts_with("  \"")).count()
}

fn hia_producer_package(data: &[u8], maximum: usize) -> std::collections::BTreeMap<String, &[u8]> {
    assert!(
        (24..=64 * 1024 * 1024).contains(&data.len()) && &data[..8] == b"HIAREL01",
        "producer package header or size"
    );
    let word = |at: usize| {
        let bytes = data
            .get(at..at + 8)
            .unwrap_or_else(|| panic!("truncated producer package integer"));
        usize::try_from(u64::from_le_bytes(
            bytes
                .try_into()
                .unwrap_or_else(|_| panic!("producer package integer width")),
        ))
        .unwrap_or_else(|_| panic!("producer package integer overflow"))
    };
    let count = word(8);
    assert!(
        (1..=maximum).contains(&count) && word(16) == 0,
        "producer package member count"
    );
    let mut at = 24;
    let mut members = std::collections::BTreeMap::new();
    for _ in 0..count {
        assert!(data.len() - at >= 24, "truncated producer package member");
        let name_bytes = word(at);
        let mode = word(at + 8);
        let size = word(at + 16);
        at += 24;
        assert!(
            mode == 0o400
                && (1..=127).contains(&name_bytes)
                && (1..=1024 * 1024).contains(&size)
                && name_bytes + size <= data.len() - at,
            "producer package member outside original bounds"
        );
        let name = std::str::from_utf8(&data[at..at + name_bytes])
            .unwrap_or_else(|_| panic!("producer package name UTF8"));
        assert!(
            name.as_bytes()[0].is_ascii_alphanumeric()
                && name
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte)),
            "producer package name"
        );
        at += name_bytes;
        assert!(
            members
                .insert(name.to_owned(), &data[at..at + size])
                .is_none(),
            "duplicate producer package member"
        );
        at += size;
    }
    assert_eq!(at, data.len(), "trailing producer package bytes");
    members
}

fn hia_producer_sources(
    root: &std::path::Path,
    report: &str,
) -> std::collections::BTreeMap<String, Vec<u8>> {
    let lock = hia_archive_json(
        &root.join("toolchain.json"),
        &hia_json_hash(report, "toolchain_lock_sha256"),
    );
    let modules = hia_naming_names(&lock, "modules");
    let mut names = modules.clone();
    if lock
        .lines()
        .any(|line| line.starts_with("  \"platform_components\": "))
    {
        names.extend(hia_naming_names(&lock, "platform_components"));
    }
    let mut auxiliaries = std::collections::BTreeMap::new();
    if hia_json_field(report, "archive_backend") == "\"native-hia-ar-v1\"" {
        auxiliaries.insert(
            "native_archive_kernel",
            "experimental/native_archive/archive_emit.hepta",
        );
    }
    if hia_json_field(report, "object_naming") == "\"native-hia-elf-name-v2\"" {
        auxiliaries.insert(
            "native_elf_naming_kernel",
            "experimental/native_elf_naming/normalize.hepta",
        );
    }
    if hia_json_field(report, "schema") == "\"codex.hia.native-build.v6\"" {
        auxiliaries.insert(
            "native_elf_shared_kernel",
            "experimental/native_elf_shared_stream/link_shared_stream.hepta",
        );
    }
    names.extend(auxiliaries.keys().map(|name| (*name).to_owned()));
    assert!(!modules.is_empty(), "empty locked producer inventory");
    let mut sources = std::collections::BTreeMap::new();
    for name in names {
        assert!(
            (1..=117).contains(&name.len())
                && name.as_bytes()[0].is_ascii_lowercase()
                && name
                    .bytes()
                    .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_'),
            "producer module name"
        );
        let source = if let Some(path) = auxiliaries.get(name.as_str()) {
            hia_read(&root.join(path))
        } else {
            let section = if modules.contains(&name) {
                "modules"
            } else {
                "platform_components"
            };
            let rows = hia_producer_object(report, section);
            let row = hia_producer_object(&rows, &name);
            hia_checked(
                &root.join(format!("{name}.hepta")),
                &hia_json_hash(&row, "source_sha256"),
            )
        };
        let newline = source
            .iter()
            .position(|byte| *byte == b'\n')
            .unwrap_or_else(|| panic!("producer source header newline"));
        let header = std::str::from_utf8(&source[..newline])
            .unwrap_or_else(|_| panic!("producer source header UTF8"));
        let fields: Vec<_> = header.split(' ').collect();
        assert!(
            fields.len() == 3
                && fields[0] == "hia-asm.v1"
                && matches!(fields[1], "hepta.hia.program.v8" | "hepta.hia.program.v9")
                && !fields[2].is_empty(),
            "producer original source header"
        );
        let mut prepared = format!("hia-asm.v1 {} selfhost_elf\n", fields[1]).into_bytes();
        prepared.extend_from_slice(&source[newline + 1..]);
        assert!(
            sources.insert(name, prepared).is_none(),
            "duplicate locked producer module"
        );
    }
    sources
}

fn hia_producer_members(
    dir: &std::path::Path,
    leaf_dir: &std::path::Path,
    leaf: &str,
    top_sources: &str,
    top_objects: &str,
    expected: &std::collections::BTreeMap<String, Vec<u8>>,
    seen: &mut std::collections::BTreeSet<String>,
) {
    let request_bytes = hia_checked(
        &leaf_dir.join("sources.hiapack"),
        &hia_json_hash(leaf, "source_package_sha256"),
    );
    let result_bytes = hia_checked(
        &leaf_dir.join("result.hiapack"),
        &hia_json_hash(leaf, "result_sha256"),
    );
    let requests = hia_producer_package(&request_bytes, 128);
    let results = hia_producer_package(&result_bytes, 256);
    let sources = hia_producer_object(leaf, "sources");
    let objects = hia_producer_object(leaf, "objects");
    assert_eq!(
        hia_producer_field_count(&sources),
        requests.len(),
        "producer leaf source inventory"
    );
    assert_eq!(
        hia_producer_field_count(&objects),
        requests.len(),
        "producer leaf object inventory"
    );
    assert_eq!(
        results.len(),
        requests.len() * 2,
        "producer source/result inventory"
    );
    for (label, source) in requests {
        let name = label
            .strip_suffix(".hepta")
            .unwrap_or_else(|| panic!("producer request suffix"));
        let prepared = expected
            .get(name)
            .unwrap_or_else(|| panic!("unexpected producer module {name}"));
        assert!(
            seen.insert(name.to_owned()),
            "producer module appears in multiple batches"
        );
        assert_eq!(
            source,
            prepared.as_slice(),
            "producer prepared source {name}"
        );
        assert_eq!(
            results.get(&label).copied(),
            Some(source),
            "producer source echo {name}"
        );
        let input_hash = hia_json_hash(&sources, name);
        assert_eq!(
            input_hash,
            hia_json_hash(top_sources, name),
            "producer aggregate source {name}"
        );
        assert_eq!(
            hia_sha256(source),
            input_hash,
            "producer packaged source {name}"
        );
        assert_eq!(
            hia_checked(&dir.join(format!("{name}.input.bin")), &input_hash).as_slice(),
            source,
            "producer staged source {name}"
        );
        let object = results
            .get(&format!("{name}.hepta.bin"))
            .unwrap_or_else(|| panic!("missing producer object {name}"));
        assert!(
            object.len() >= 64
                && &object[..7] == b"\x7fELF\x02\x01\x01"
                && &object[16..20] == b"\x01\x00\x3e\x00",
            "producer ELF object {name}"
        );
        let leaf_row = hia_producer_object(&objects, name);
        let top_row = hia_producer_object(top_objects, name);
        for row in [&leaf_row, &top_row] {
            assert_eq!(
                hia_producer_field_count(row),
                2,
                "producer object fields {name}"
            );
            assert_eq!(
                hia_json_hash(row, "sha256"),
                hia_sha256(object),
                "producer object hash {name}"
            );
            assert_eq!(
                hia_json_field(row, "bytes"),
                object.len().to_string(),
                "producer object bytes {name}"
            );
        }
        assert_eq!(
            hia_checked(
                &dir.join(format!("{name}.o")),
                &hia_json_hash(&leaf_row, "sha256")
            )
            .as_slice(),
            *object,
            "producer staged object {name}"
        );
    }
}

fn hia_producer_inventory(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    receipt: &str,
    compiler: &str,
    leaf_schema: &str,
) {
    let expected = hia_producer_sources(root, report);
    let top_sources = hia_producer_object(receipt, "sources");
    let top_objects = hia_producer_object(receipt, "objects");
    assert_eq!(
        hia_producer_field_count(&top_sources),
        expected.len(),
        "producer global source inventory"
    );
    assert_eq!(
        hia_producer_field_count(&top_objects),
        expected.len(),
        "producer global object inventory"
    );
    let directory = dir.join("native-producer");
    let mut seen = std::collections::BTreeSet::new();
    if hia_json_field(receipt, "schema") == "\"codex.hia.native-source-producer.v5\"" {
        hia_archive_expect(receipt, "budget_scope", "\"per-batch\"");
        for key in [
            "returncode",
            "seals",
            "stderr_bytes",
            "source_package_sha256",
            "result_sha256",
        ] {
            let prefix = format!("  \"{key}\":");
            assert!(
                !receipt.lines().any(|line| line.starts_with(&prefix)),
                "producer aggregate claims leaf-only field {key}"
            );
        }
        let count: usize = hia_json_field(receipt, "batch_count")
            .parse()
            .unwrap_or_else(|_| panic!("producer batch count"));
        assert!(
            (2..=expected.len()).contains(&count),
            "producer batch count outside locked inventory"
        );
        assert_eq!(
            hia_json_field(receipt, "module_count"),
            expected.len().to_string(),
            "producer module count"
        );
        hia_checked(
            &root.join("native_source_batches.py"),
            &hia_json_hash(receipt, "producer_batches_driver_sha256"),
        );
        for (key, file) in [
            ("config_sha256", "selection.json"),
            ("producer_sha256", "producer.elf"),
            ("producer_manifest_sha256", "manifest.json"),
            ("cold_report_sha256", "cold.json"),
            ("execution_image_sha256", "execution.elf"),
        ] {
            hia_checked(&directory.join(file), &hia_json_hash(receipt, key));
        }
        let batches = hia_producer_object(receipt, "batches");
        assert_eq!(
            hia_producer_field_count(&batches),
            count,
            "producer batch inventory"
        );
        for index in 0..count {
            let name = format!("{index:04}");
            let row = hia_producer_object(&batches, &name);
            assert_eq!(
                hia_producer_field_count(&row),
                1,
                "producer batch reference fields"
            );
            let leaf_dir = directory.join("batches").join(name);
            let leaf = hia_archive_json(
                &leaf_dir.join("producer-receipt.json"),
                &hia_json_hash(&row, "receipt_sha256"),
            );
            hia_producer_leaf(root, &leaf_dir, &leaf, compiler, leaf_schema);
            for key in [
                "status",
                "build_mode",
                "compiler_sha256",
                "runtime_python",
                "whole_native_delivery_qualified",
                "inputs_unchanged",
                "budget_profile",
                "producer_driver_sha256",
                "producer_budget_driver_sha256",
                "producer_budget_source_sha256",
                "producer_cargo_helper_sha256",
                "producer_batches_driver_sha256",
                "config_sha256",
                "producer_sha256",
                "producer_manifest_sha256",
                "cold_report_sha256",
                "execution_image_sha256",
                "budget_cpu_seconds",
                "budget_address_bytes",
                "budget_stack_bytes",
                "budget_file_bytes",
                "budget_descriptors",
                "budget_core_bytes",
                "budget_core_dumpable",
                "budget_wall_seconds",
                "budget_member_output_capacity",
                "budget_compiler_workspace_bytes",
            ] {
                assert_eq!(
                    hia_json_field(receipt, key),
                    hia_json_field(&leaf, key),
                    "producer batch common field {key}"
                );
            }
            assert_eq!(
                hia_producer_object(receipt, "limits"),
                hia_producer_object(&leaf, "limits"),
                "producer per-batch limits"
            );
            assert_eq!(
                hia_producer_object(receipt, "environment"),
                hia_producer_object(&leaf, "environment"),
                "producer per-batch environment"
            );
            if leaf_schema == "\"codex.hia.native-source-producer.v4\"" {
                for key in [
                    "startup_text_backend",
                    "launcher_text_recipe_sha256",
                    "entry_packing_backend",
                    "entry_packing_recipe_sha256",
                ] {
                    assert_eq!(
                        hia_json_field(receipt, key),
                        hia_json_field(&leaf, key),
                        "producer batch launcher {key}"
                    );
                }
            } else {
                assert!(
                    !receipt
                        .lines()
                        .any(|line| line.starts_with("  \"startup_text_backend\":")
                            || line.starts_with("  \"launcher_text_recipe_sha256\":")
                            || line.starts_with("  \"entry_packing_")),
                    "legacy batch claims native launcher evidence"
                );
            }
            hia_producer_members(
                dir,
                &leaf_dir,
                &leaf,
                &top_sources,
                &top_objects,
                &expected,
                &mut seen,
            );
        }
    } else {
        hia_producer_leaf(root, &directory, receipt, compiler, leaf_schema);
        hia_producer_members(
            dir,
            &directory,
            receipt,
            &top_sources,
            &top_objects,
            &expected,
            &mut seen,
        );
    }
    assert!(
        seen.len() == expected.len() && expected.keys().all(|name| seen.contains(name)),
        "producer batches omit locked components"
    );
}

fn hia_producer_launcher_receipt(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
) -> String {
    let receipt = hia_archive_json(
        &dir.join("native-producer/producer-receipt.json"),
        &hia_json_hash(report, "native_producer_receipt_sha256"),
    );
    match hia_json_field(&receipt, "schema").as_str() {
        "\"codex.hia.native-source-producer.v4\"" => (),
        "\"codex.hia.native-source-producer.v5\"" => {
            hia_admit_producer(
                root,
                dir,
                report,
                HIA_PRODUCER_MODE,
                &hia_json_hash(report, "compiler_sha256"),
            );
        }
        _ => panic!("native launcher requires original v4 leaves"),
    }
    receipt
}
