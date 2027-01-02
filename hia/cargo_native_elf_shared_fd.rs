// Bind the closed FD packet to already-admitted policy, adapter and archive bytes.
struct HiaSharedFdArtifacts<'a> {
    named_policy: &'a [u8],
    adapter: &'a [u8],
    archive: &'a [u8],
}

fn hia_shared_fd_call(
    root: &std::path::Path,
    dir: &std::path::Path,
    link: &HiaLink<'_>,
    context: &HiaSharedContext,
    kind: &str,
    artifacts: HiaSharedFdArtifacts<'_>,
) {
    let HiaSharedFdArtifacts {
        named_policy,
        adapter,
        archive,
    } = artifacts;
    let module = link.value("module");
    let (profile, packet_profile) = match module {
        "fd_transfer" => ("inherited-fd-transfer-v1", 1_usize),
        "fd_sync" => ("inherited-fd-sync-v1", 2_usize),
        _ => panic!("shared closed FD profile"),
    };
    let (policy_name, library_name, export, policy_symbol, recipe_key) = match kind {
        "raw" => (
            format!("{module}.o"),
            format!("{module}.so"),
            "f0",
            "f0",
            "shared_raw_recipe_sha256",
        ),
        "namespaced" => (
            format!("{module}.namespaced.o"),
            format!("libcodex_hia_{module}.so"),
            link.value("symbol"),
            link.value("policy_symbol"),
            "shared_named_recipe_sha256",
        ),
        _ => panic!("shared FD kind"),
    };
    let call_name = format!("{module}-{kind}");
    let recipe_digest = link.value(recipe_key);
    assert_eq!(
        hia_json_hash(&context.backend, &format!("recipe_{module}_{kind}_sha256")),
        recipe_digest,
        "shared FD recipe identity"
    );
    let recipe = hia_archive_json(
        &context.directory.join(format!("{call_name}.json")),
        recipe_digest,
    );
    for (key, value) in [
        ("schema", "\"codex.hia.native-elf-shared-fd-emission.v1\""),
        ("status", "\"built\""),
        ("backend", "\"native-hia-elf-shared-stream-v1\""),
        ("source_unchanged", "true"),
        ("complete_output_only", "true"),
        ("ld_invoked", "false"),
        ("per_segment_limit_reset", "false"),
    ] {
        hia_archive_expect(&recipe, key, value);
    }
    for (key, value) in [
        ("module", module),
        ("kind", kind),
        ("profile", profile),
        ("symbol", export),
        ("policy_symbol", policy_symbol),
        ("policy_object", policy_name.as_str()),
        ("library", library_name.as_str()),
    ] {
        hia_archive_expect(&recipe, key, &format!("\"{value}\""));
    }
    assert_eq!(hia_shared_uint(&recipe, "packet_profile"), packet_profile);
    assert_eq!(
        hia_json_hash(&recipe, "kernel_receipt_sha256"),
        context.kernel_digest
    );
    assert_eq!(hia_json_hash(&recipe, "image_sha256"), context.image_digest);
    let policy_digest = hia_json_hash(&recipe, "policy_object_sha256");
    let policy = hia_checked(&dir.join(&policy_name), &policy_digest);
    let policy_limit = if kind == "raw" {
        1 << 20
    } else {
        (1 << 20) + 1024
    };
    assert!(
        (64..=policy_limit).contains(&policy.len()),
        "shared FD policy extent"
    );
    hia_archive_expect(&recipe, "policy_object_bytes", &policy.len().to_string());
    let captured_adapter = if kind == "raw" {
        hia_archive_expect(&recipe, "input_kind", "\"fd-policy-packet\"");
        assert!(
            !recipe.lines().any(|line| line.starts_with("  \"archive")
                || line.starts_with("  \"adapter")
                || line.starts_with("  \"policy_member\":")),
            "raw FD packet claims adapter or archive"
        );
        hia_shared_raw_object(&policy, named_policy, link.value("policy_symbol"));
        &[][..]
    } else {
        hia_archive_expect(&recipe, "input_kind", "\"fd-archive-members-packet\"");
        assert_eq!(
            policy, named_policy,
            "FD shared policy differs from linked bytes"
        );
        assert_eq!(policy_digest, link.value("policy_object_sha256"));
        assert!(adapter.len() <= 1176, "FD shared adapter extent");
        assert!(
            !archive.is_empty() && archive.len() <= 2 << 20,
            "FD shared archive extent"
        );
        let archive_backend = match link.backend {
            HiaArchiveBackend::Native => "native-hia-ar-v1",
            HiaArchiveBackend::Gnu => "gnu-ar-crsD",
        };
        for (key, value) in [
            ("adapter_object", link.value("adapter_object")),
            ("archive", link.value("archive")),
            ("archive_backend", archive_backend),
            ("adapter_member", "adapter.o"),
            ("policy_member", "policy.o"),
        ] {
            hia_archive_expect(&recipe, key, &format!("\"{value}\""));
        }
        for (key, bytes, size) in [
            ("adapter_object_sha256", adapter, "adapter_object_bytes"),
            ("archive_sha256", archive, "archive_bytes"),
        ] {
            assert_eq!(hia_json_hash(&recipe, key), hia_sha256(bytes));
            assert_eq!(hia_json_hash(&recipe, key), link.value(key));
            hia_archive_expect(&recipe, size, &bytes.len().to_string());
        }
        if link.backend == HiaArchiveBackend::Native {
            assert_eq!(
                hia_json_hash(&recipe, "archive_recipe_sha256"),
                link.value("archive_recipe_sha256")
            );
        } else {
            assert!(
                !recipe
                    .lines()
                    .any(|line| line.starts_with("  \"archive_recipe_sha256\":")),
                "legacy FD archive claims native recipe"
            );
        }
        adapter
    };
    let packet_bytes = 32_usize
        .checked_add(captured_adapter.len())
        .and_then(|size| size.checked_add(policy.len()))
        .unwrap_or_else(|| panic!("FD shared packet extent overflow"));
    assert!(
        packet_bytes <= (1 << 20) + 1024,
        "FD shared original stream extent"
    );
    let mut packet = Vec::with_capacity(packet_bytes);
    packet.extend_from_slice(b"HIAFDL01");
    packet.extend_from_slice(&(packet_profile as u64).to_le_bytes());
    packet.extend_from_slice(&(captured_adapter.len() as u64).to_le_bytes());
    packet.extend_from_slice(&(policy.len() as u64).to_le_bytes());
    packet.extend_from_slice(captured_adapter);
    packet.extend_from_slice(&policy);
    assert_eq!(packet.len(), packet_bytes, "FD shared complete packet");
    let packet_digest = hia_sha256(&packet);
    assert_eq!(
        hia_json_hash(&recipe, "source_packet_sha256"),
        packet_digest
    );
    for (key, value) in [
        ("source_packet_bytes", packet.len()),
        ("source_prefix_bytes", packet.len().min(1 << 20)),
        ("source_tail_bytes", packet.len().saturating_sub(1 << 20)),
    ] {
        hia_archive_expect(&recipe, key, &value.to_string());
    }
    let library_digest = hia_json_hash(&recipe, "library_sha256");
    let library = hia_checked(&dir.join(&library_name), &library_digest);
    hia_shared_stream_custody(
        root,
        context,
        &call_name,
        &recipe,
        HiaSharedStreamArtifact {
            bytes: &packet,
            digest: &packet_digest,
        },
        HiaSharedStreamArtifact {
            bytes: &library,
            digest: &library_digest,
        },
    );
}

fn hia_admit_elf_shared_fd(
    root: &std::path::Path,
    dir: &std::path::Path,
    report: &str,
    link: &HiaLink<'_>,
    policy: &[u8],
    adapter: &[u8],
    archive: &[u8],
) {
    let Some(context) = hia_shared_context(root, dir, report, link) else {
        return;
    };
    assert!(
        matches!(link.value("module"), "fd_transfer" | "fd_sync"),
        "shared closed FD module"
    );
    assert_eq!(
        link.value("shared_backend"),
        HIA_SHARED_MODE,
        "FD shared backend"
    );
    assert_eq!(hia_sha256(policy), link.value("policy_object_sha256"));
    assert_eq!(hia_sha256(adapter), link.value("adapter_object_sha256"));
    assert_eq!(hia_sha256(archive), link.value("archive_sha256"));
    for kind in ["raw", "namespaced"] {
        hia_shared_fd_call(
            root,
            dir,
            link,
            &context,
            kind,
            HiaSharedFdArtifacts {
                named_policy: policy,
                adapter,
                archive,
            },
        );
    }
}
