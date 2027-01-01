// Native aggregate admission supplements each unchanged bounded producer leaf.
// Every child binds the one actual HIA startup image and its own HIA layout call.
const HIA_SHARED_STARTUP_FIELDS: &[&str] = &[
    "startup_reuse_policy",
    "startup_text_backend",
    "startup_object_backend",
    "entry_packing_backend",
    "runtime_startup_assembler",
    "startup_commands",
    "execution_image_sha256",
    "budget_object_sha256",
    "budget_binary_sha256",
    "budget_request_sha256",
    "budget_object_recipe_sha256",
    "launcher_text_recipe_sha256",
    "entry_packing_recipe_sha256",
    "shared_startup_receipt_sha256",
];

fn hia_admit_shared_source_startup(
    root: &std::path::Path,
    directory: &std::path::Path,
    receipt: &str,
    compiler: &str,
) {
    let startup = hia_archive_json(
        &directory.join("shared-startup.json"),
        &hia_json_hash(receipt, "shared_startup_receipt_sha256"),
    );
    for (key, value) in [
        ("schema", "\"codex.hia.native-source-shared-startup.v1\""),
        ("status", "\"built\""),
        ("budget_profile", "\"linux-x86_64-selfhost-disposable-v1\""),
        ("runtime_python", "true"),
        ("whole_native_delivery_qualified", "false"),
    ] {
        hia_archive_expect(&startup, key, value);
    }
    for (key, value) in [
        (
            "startup_reuse_policy",
            "\"one-native-startup-image-for-complete-source-batches-v1\"",
        ),
        ("startup_text_backend", "\"native-hia-elf-remainders-v1\""),
        ("startup_object_backend", "\"native-hia-elf-remainders-v1\""),
        (
            "entry_packing_backend",
            "\"native-hia-producer-entry-window-v1\"",
        ),
        ("runtime_startup_assembler", "false"),
        ("startup_commands", "[]"),
    ] {
        hia_archive_expect(&startup, key, value);
        hia_archive_expect(receipt, key, value);
    }
    assert_eq!(hia_json_hash(&startup, "compiler_sha256"), compiler);
    assert_eq!(
        hia_producer_container(&startup, "limits", '{', '}'),
        hia_producer_container(receipt, "limits", '{', '}')
    );
    let budgets = [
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
    ];
    for key in budgets {
        let field = format!("budget_{key}");
        assert_eq!(
            hia_json_field(&startup, &field),
            hia_json_field(receipt, &field)
        );
    }
    let sources = [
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
    for (key, file) in sources {
        let digest = hia_json_hash(&startup, key);
        assert_eq!(digest, hia_json_hash(receipt, key));
        hia_checked(&root.join(file), &digest);
    }
    let files = [
        ("config_sha256", "selection.json"),
        ("producer_sha256", "producer.elf"),
        ("producer_manifest_sha256", "manifest.json"),
        ("cold_report_sha256", "cold.json"),
        ("execution_image_sha256", "execution.elf"),
        ("budget_object_sha256", "budget.o"),
        ("budget_binary_sha256", "budget.bin"),
        ("budget_request_sha256", "budget.request.bin"),
    ];
    let mut bytes = std::collections::BTreeMap::new();
    for (key, file) in files {
        let digest = hia_json_hash(&startup, key);
        assert_eq!(digest, hia_json_hash(receipt, key));
        bytes.insert(file, hia_checked(&directory.join(file), &digest));
    }
    for key in [
        "budget_object_recipe_sha256",
        "launcher_text_recipe_sha256",
        "entry_packing_recipe_sha256",
    ] {
        assert_eq!(hia_json_hash(&startup, key), hia_json_hash(receipt, key));
    }
    let mut request = vec![0; 16];
    request[0] = 1;
    assert_eq!(bytes["budget.request.bin"], request);
    assert_eq!(bytes["budget.o"].len(), 960);
    hia_remainder_wrapper(
        &bytes["producer.elf"],
        &bytes["budget.bin"],
        &bytes["execution.elf"],
    );
    let mut expected: std::collections::BTreeSet<_> = [
        "schema",
        "status",
        "compiler_sha256",
        "budget_profile",
        "limits",
        "runtime_python",
        "whole_native_delivery_qualified",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    expected.extend(
        HIA_SHARED_STARTUP_FIELDS
            .iter()
            .filter(|key| **key != "shared_startup_receipt_sha256")
            .map(|key| (*key).to_owned()),
    );
    expected.extend(sources.into_iter().map(|(key, _)| key.to_owned()));
    expected.extend(files.into_iter().map(|(key, _)| key.to_owned()));
    expected.extend(budgets.into_iter().map(|key| format!("budget_{key}")));
    assert_eq!(
        hia_producer_fields(&startup),
        expected,
        "shared native startup fields"
    );
}

fn hia_admit_source_layout_batches(
    root: &std::path::Path,
    dir: &std::path::Path,
    producer: &str,
    backend: &str,
    selection: &str,
    aggregate: &str,
) {
    let mode = "\"native-hia-source-package-layout-v1\"";
    let count = usize::try_from(hia_producer_number(producer, "batch_count"))
        .unwrap_or_else(|error| panic!("layout batch count: {error:?}"));
    let total = usize::try_from(hia_producer_number(producer, "module_count"))
        .unwrap_or_else(|error| panic!("layout module count: {error:?}"));
    assert!((2..=total).contains(&count));
    for (key, value) in [
        (
            "schema",
            "\"codex.hia.native-source-layout-emission-batches.v1\"",
        ),
        ("status", "\"built\""),
        ("backend", mode),
        ("source_unchanged", "true"),
        ("legacy_package_called", "false"),
    ] {
        hia_archive_expect(aggregate, key, value);
    }
    for text in [aggregate, backend] {
        hia_archive_expect(text, "package_count", &count.to_string());
        hia_archive_expect(text, "member_count", &total.to_string());
        let fields = hia_producer_fields(text);
        assert!(
            !fields.contains("source_package_sha256") && !fields.contains("source_package_bytes")
        );
    }
    let expected = hia_producer_strings(producer, "module_order");
    assert_eq!(hia_producer_strings(aggregate, "members"), expected);
    assert_eq!(
        hia_producer_container(aggregate, "sources", '{', '}'),
        hia_producer_container(producer, "sources", '{', '}')
    );
    let keys: std::collections::BTreeSet<_> = (0..count)
        .map(|index| format!("package_{index:06}_recipe_sha256"))
        .collect();
    let mut fields = keys;
    fields.extend(
        [
            "schema",
            "status",
            "backend",
            "kernel_receipt_sha256",
            "image_sha256",
            "members",
            "member_count",
            "package_count",
            "sources",
            "source_unchanged",
            "legacy_package_called",
        ]
        .into_iter()
        .map(str::to_owned),
    );
    assert_eq!(
        hia_producer_fields(aggregate),
        fields,
        "layout aggregate recipe inventory"
    );
    let kernel_digest = hia_json_hash(producer, "source_layout_kernel_receipt_sha256");
    let image_digest = hia_json_hash(selection, "kernel_image_sha256");
    assert_eq!(
        hia_json_hash(aggregate, "kernel_receipt_sha256"),
        kernel_digest
    );
    assert_eq!(hia_json_hash(aggregate, "image_sha256"), image_digest);
    let mut observed = Vec::new();
    for index in 0..count {
        let relative = format!("native-source-layout/packages/{index:06}");
        let directory = dir.join(&relative);
        let producer_directory = dir.join(format!(
            "native-producer/batches/{index:06}/native-producer"
        ));
        let leaf = hia_archive_json(
            &producer_directory.join("producer-receipt.json"),
            &hia_json_hash(producer, &format!("batch_{index:06}_receipt_sha256")),
        );
        let digest = hia_json_hash(aggregate, &format!("package_{index:06}_recipe_sha256"));
        assert_eq!(digest, hia_json_hash(&leaf, "source_layout_recipe_sha256"));
        let recipe = hia_archive_json(&directory.join("package.json"), &digest);
        for (key, value) in [
            ("schema", "\"codex.hia.native-source-layout-emission.v1\""),
            ("status", "\"built\""),
            ("backend", mode),
            ("source_unchanged", "true"),
            ("legacy_package_called", "false"),
            ("abi_status", "0"),
            ("workspace_bytes", "0"),
        ] {
            hia_archive_expect(&recipe, key, value);
        }
        assert_eq!(
            hia_json_hash(&recipe, "kernel_receipt_sha256"),
            kernel_digest
        );
        assert_eq!(hia_json_hash(&recipe, "image_sha256"), image_digest);
        let package_digest = hia_json_hash(&leaf, "source_package_sha256");
        assert_eq!(
            hia_json_hash(&recipe, "source_package_sha256"),
            package_digest
        );
        let wire =
            hia_producer_pack_checked(&producer_directory.join("sources.hiapack"), &package_digest);
        let packet_digest = hia_json_hash(&recipe, "metadata_sha256");
        let layout_digest = hia_json_hash(&recipe, "layout_sha256");
        let calls = directory.join("calls");
        let packet = hia_checked(&calls.join("package.input.bin"), &packet_digest);
        let layout = hia_checked(&directory.join("layout.bin"), &layout_digest);
        assert_eq!(
            hia_checked(&calls.join("package.output.bin"), &layout_digest),
            layout
        );
        let members = hia_source_layout_wire(
            dir, &packet, &layout, &wire, /*require_auxiliary*/ false,
        );
        for (key, value) in [
            ("member_count", members),
            ("metadata_bytes", packet.len()),
            ("layout_bytes", layout.len()),
            ("output_capacity", layout.len()),
            ("source_package_bytes", wire.len()),
        ] {
            hia_archive_expect(&recipe, key, &value.to_string());
        }
        let names: Vec<_> = hia_producer_unpack(&wire)
            .into_iter()
            .map(|(name, _)| {
                name.strip_suffix(".hepta")
                    .unwrap_or_else(|| panic!("layout HIA source suffix"))
                    .to_owned()
            })
            .collect();
        assert_eq!(hia_producer_strings(&recipe, "members"), names);
        assert_eq!(
            hia_producer_container(&recipe, "sources", '{', '}'),
            hia_producer_container(&leaf, "sources", '{', '}')
        );
        observed.extend(names);
        let request = hia_checked(
            &calls.join("package.request.json"),
            &hia_json_hash(&recipe, "request_sha256"),
        );
        hia_observer_request_paths(
            &request,
            HiaObserverNamespaces {
                image: "native-source-layout",
                calls: &relative,
            },
            "package",
            &image_digest,
            &packet_digest,
            layout.len(),
        );
        let invocation = hia_archive_json(
            &calls.join("package.receipt.json"),
            &hia_json_hash(&recipe, "invocation_sha256"),
        );
        for (key, value) in [
            ("case", "\"package\""),
            ("status", "\"returned\""),
            ("abi_status", "0"),
            ("return_encoding", "\"zero-extended-u32\""),
            ("source_unchanged", "true"),
            ("forbidden_compiler_modules_loaded", "[]"),
            ("format", "\"flat-x86-64\""),
        ] {
            hia_archive_expect(&invocation, key, value);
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
        assert_eq!(hia_json_hash(&invocation, "output_sha256"), layout_digest);
        assert_eq!(
            hia_json_hash(&invocation, "runner_sha256"),
            hia_json_hash(selection, "observer_sha256")
        );
        hia_archive_limits(&invocation, layout.len(), 0);
        hia_admit_source_transport(root, dir, &relative, selection, &recipe, &layout, &wire);
    }
    assert_eq!(observed, expected, "complete native layout source order");
}
