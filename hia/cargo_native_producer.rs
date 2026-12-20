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
    for (key, value) in [
        (
            "schema",
            if native_launcher {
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
