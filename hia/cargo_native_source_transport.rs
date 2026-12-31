// Recheck the complete native source transport, including every original window.
// The ordinary source-layout metadata and wire checks remain independent callers.
const HIA_SOURCE_TRANSPORT_WINDOW: usize = (1 << 20) - 64 - (32 + 192 * 128);

fn hia_admit_source_transport(
    root: &std::path::Path,
    dir: &std::path::Path,
    relative: &str,
    selection: &str,
    recipe: &str,
    layout: &[u8],
    product: &[u8],
) {
    assert!(relative == "native-source-layout" ||
        relative.strip_prefix("native-source-layout/packages/").is_some_and(|tail|
            tail.len() == 6 && tail.bytes().all(|byte| byte.is_ascii_digit())),
        "source transport package namespace");
    let selected = dir.join("native-source-layout");
    let directory = dir.join(relative);
    let calls = directory.join("transport");
    let source: Vec<u8> = hia_producer_unpack(product).into_iter()
        .flat_map(|(_, raw)| raw).collect();
    let total = product.len();
    assert!((24..=64 << 20).contains(&total));
    assert!((1..=64 << 20).contains(&source.len()));
    let count = total.div_ceil(HIA_SOURCE_TRANSPORT_WINDOW);
    let image_hash = hia_json_hash(selection, "kernel_image_sha256");
    let source_hash = hia_sha256(&source);
    let plan_hash = hia_sha256(layout);
    let output_hash = hia_sha256(product);
    let observer_hash = hia_json_hash(selection, "transport_observer_sha256");
    let driver_hash = hia_json_hash(selection, "transport_driver_sha256");
    hia_checked(&selected.join("kernel.image.bin"), &image_hash);
    for (key, value) in [
        ("transport_backend", "\"native-hia-source-package-window-v1\""),
        ("transport_input_unchanged", "true"),
        ("transport_output_complete", "true"),
        ("package_budget_cpu_seconds", "10"),
        ("package_budget_wall_seconds", "20"),
    ] { hia_archive_expect(recipe, key, value); }
    let _ = hia_shared_seconds(recipe, "package_cpu_seconds", 10.0);
    let _ = hia_shared_seconds(recipe, "package_wall_seconds", 20.0);
    hia_archive_expect(recipe, "transport_source_bytes", &source.len().to_string());
    hia_archive_expect(recipe, "transport_window_count", &count.to_string());
    assert_eq!(hia_json_hash(recipe, "transport_source_sha256"), source_hash);
    assert_eq!(hia_json_hash(recipe, "layout_sha256"), plan_hash);
    assert_eq!(hia_source_transport_checked(&calls.join("opaque-source.bin"), &source_hash), source);
    assert_eq!(hia_checked(&calls.join("plan.bin"), &plan_hash), layout);
    assert_eq!(hia_source_transport_checked(&calls.join("output.partial.bin"), &output_hash), product);
    let observer = hia_checked(&root.join("experimental/native_source_package_layout/transport_child.py"), &observer_hash);
    assert_eq!(hia_checked(&calls.join("observer.py"), &observer_hash), observer);
    assert_eq!(hia_checked(&selected.join("transport-child.py"), &observer_hash), observer);
    assert_eq!(hia_checked(&selected.join("transport-execute.py"), &driver_hash),
        hia_checked(&root.join("experimental/native_source_package_layout/transport_execute.py"), &driver_hash));
    assert!(hia_checked(&calls.join("stderr"), &hia_sha256(b"")).is_empty());
    let request_hash = hia_json_hash(recipe, "transport_request_sha256");
    let request = hia_archive_json(&calls.join("request.json"), &request_hash);
    assert_eq!(
        hia_shared_fields(&request),
        11,
        "source transport request inventory"
    );
    hia_archive_expect(
        &request,
        "schema",
        "\"codex.hia.source-package-transport-request.v1\"",
    );
    for (key, value) in [
        ("image_sha256", &image_hash),
        ("source_sha256", &source_hash),
        ("plan_sha256", &plan_hash),
    ] {
        assert_eq!(hia_json_hash(&request, key), *value);
    }
    hia_archive_expect(&request, "source_bytes", &source.len().to_string());
    assert!(
        hia_shared_uint(&request, "source_fd") >= 3,
        "source transport inherited descriptor"
    );
    let suffix = format!("/{relative}/transport/");
    for (key, tail) in [
        (
            "image",
            "/native-source-layout/kernel.image.bin".to_owned(),
        ),
        ("source_capture", format!("{suffix}opaque-source.bin")),
        ("plan", format!("{suffix}plan.bin")),
        ("invocation", format!("{suffix}invocation.json")),
    ] {
        hia_shared_path(&request, key, &tail);
    }
    let identity = hia_shared_nested(&request, "source_identity", "{", "}");
    assert_eq!(
        hia_shared_fields(&identity),
        5,
        "source transport sealed source inventory"
    );
    hia_archive_expect(&identity, "bytes", &source.len().to_string());
    hia_archive_expect(&identity, "seals", "15");
    assert_eq!(hia_json_hash(&identity, "sha256"), source_hash);
    let _device = hia_shared_uint(&identity, "device");
    assert!(
        hia_shared_uint(&identity, "inode") > 0,
        "source transport source inode"
    );
    let invocation_hash = hia_json_hash(recipe, "transport_invocation_sha256");
    let invocation = hia_archive_json(&calls.join("invocation.json"), &invocation_hash);
    assert_eq!(
        hia_shared_fields(&invocation),
        33,
        "source transport invocation inventory"
    );
    for (key, value) in [
        (
            "schema",
            "\"codex.hia.source-package-transport-invocation.v1\"",
        ),
        ("status", "\"returned\""),
        ("input_unchanged", "true"),
        ("ordered_coverage", "true"),
        ("dumpable", "0"),
        ("per_buffer_capacity", "1048576"),
        ("maximum_window_bytes", "1023904"),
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
        ("plan_sha256", &plan_hash),
        ("output_sha256", &output_hash),
    ] {
        assert_eq!(hia_json_hash(&invocation, key), *value);
    }
    for (key, value) in [
        ("source_bytes", source.len()),
        ("plan_bytes", layout.len()),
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
        "source transport original process limits"
    );
    assert!(
        hia_json_field(&invocation, "proc_limits").contains("Max cpu time"),
        "source transport process limits capture"
    );
    let pid = hia_shared_uint(&invocation, "pid");
    let ticks = hia_shared_uint(&invocation, "process_start_ticks");
    assert!(pid > 0 && ticks > 0, "source transport process identity");
    let elapsed = hia_shared_uint(&invocation, "elapsed_ns");
    assert!(
        elapsed <= 20_000_000_000usize,
        "source transport child cumulative deadline"
    );
    let user = hia_shared_seconds(&invocation, "cpu_user_seconds", 10.0);
    let system = hia_shared_seconds(&invocation, "cpu_system_seconds", 10.0);
    assert!(user + system <= 10.0, "source transport complete CPU budget");
    assert!(user + system <= hia_shared_seconds(recipe, "package_cpu_seconds", 10.0),
        "complete package CPU omitted its native observer");
    let windows = hia_entry_packing_windows(&invocation, count, 17);
    let (mut offset, mut native_elapsed) = (0usize, 0usize);
    for window in windows {
        let written = HIA_SOURCE_TRANSPORT_WINDOW.min(total - offset);
        let frame = hia_source_transport_frame(&source, layout, offset, written);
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
            .unwrap_or_else(|| panic!("source transport duration overflow"));
        offset = offset
            .checked_add(written)
            .unwrap_or_else(|| panic!("source transport offset overflow"));
    }
    assert_eq!(offset, total, "source transport complete coverage");
    assert!(
        native_elapsed <= elapsed,
        "source transport cumulative window duration"
    );
    let driver = hia_archive_json(
        &calls.join("driver.json"),
        &hia_json_hash(recipe, "transport_driver_receipt_sha256"),
    );
    assert_eq!(
        hia_shared_fields(&driver),
        39,
        "source transport driver inventory"
    );
    for (key, value) in [
        ("schema", "\"codex.hia.source-package-transport-driver.v1\""),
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
            "\"one child CPU limit; one cumulative transport deadline including host custody\"",
        ),
        ("stdout_file", "\"output.partial.bin\""),
        ("source_file", "\"opaque-source.bin\""),
        ("plan_file", "\"plan.bin\""),
        ("ordered_coverage", "true"),
        ("input_unchanged", "true"),
        ("stderr_bytes", "0"),
    ] {
        hia_archive_expect(&driver, key, value);
    }
    for (key, value) in [
        ("source_bytes", source.len()),
        ("plan_bytes", layout.len()),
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
        ("plan_sha256", &plan_hash),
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
    let transport_wall = hia_shared_seconds(&driver, "elapsed_seconds", 20.0);
    assert!(transport_wall <= hia_shared_seconds(recipe, "package_wall_seconds", 20.0),
        "complete package wall omitted opaque transport");
    let command = hia_shared_nested(&driver, "command", "[", "]");
    let arguments: Vec<_> = command.lines().collect();
    assert_eq!(arguments.len(), 8, "source transport launch argument count");
    assert_eq!(arguments[0], "[");
    assert!(
        arguments[1].starts_with("  \"/") && arguments[1].ends_with("\","),
        "source transport absolute interpreter"
    );
    let interpreter = arguments[1]
        .rsplit('/')
        .next()
        .unwrap_or_else(|| panic!("source transport interpreter basename"))
        .strip_suffix("\",")
        .unwrap_or_else(|| panic!("source transport interpreter argument suffix"));
    assert!(
        interpreter.starts_with("python3")
            && interpreter[7..]
                .bytes()
                .all(|b| b.is_ascii_digit() || b == b'.'),
        "source transport Python launcher"
    );
    for (index, flag) in [(2, "-I"), (3, "-S"), (4, "-B")] {
        assert_eq!(
            arguments[index],
            format!("  \"{flag}\","),
            "source transport isolated observer argument"
        );
    }
    assert!(
        arguments[5].starts_with("  \"/")
            && arguments[5].ends_with(&format!("{suffix}observer.py\",")),
        "source transport observer path"
    );
    assert!(
        arguments[6].starts_with("  \"/")
            && arguments[6].ends_with(&format!("{suffix}request.json\"")),
        "source transport request path"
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
                .unwrap_or_else(|| panic!("source transport removed selector format"));
            assert!(
                name.starts_with("HEPTA_") && name != "HEPTA_RUNTIME_JOB_ID" && name > last,
                "source transport removed selector inventory"
            );
            last = name;
        }
    }
    let job = hia_json_field(&driver, "runtime_job_id");
    assert!(
        job == "null" || (job.starts_with('"') && job.ends_with('"')),
        "source transport runtime job identity"
    );

}

fn hia_source_transport_checked(path: &std::path::Path, expected: &str) -> Vec<u8> {
    use std::io::Read;
    const LIMIT: u64 = 64 << 20;
    println!("cargo:rerun-if-changed={}", path.display());
    let metadata = std::fs::symlink_metadata(path)
        .unwrap_or_else(|error| panic!("transport metadata: {error:?}"));
    assert!(metadata.is_file() && (1..=LIMIT).contains(&metadata.len()), "transport captured bound");
    let mut raw = Vec::new();
    std::fs::File::open(path).unwrap_or_else(|error| panic!("transport open: {error:?}"))
        .take(LIMIT + 1).read_to_end(&mut raw)
        .unwrap_or_else(|error| panic!("transport read: {error:?}"));
    assert_eq!(raw.len() as u64, metadata.len(), "transport captured extent changed");
    assert_eq!(hia_sha256(&raw), expected, "transport captured bytes changed");
    raw
}

fn hia_source_transport_frame(source: &[u8], plan: &[u8], offset: usize, count: usize) -> Vec<u8> {
    fn word(raw: &[u8], at: usize) -> usize {
        let value: [u8; 8] = raw.get(at..at + 8)
            .unwrap_or_else(|| panic!("transport plan word extent"))
            .try_into().unwrap_or_else(|_| panic!("transport plan word width"));
        usize::try_from(u64::from_le_bytes(value)).unwrap_or_else(|_| panic!("transport plan host width"))
    }
    assert!(plan.len() >= 224 && plan.len() <= 32 + 192 * 128);
    assert_eq!(&plan[..8], b"HIAREL01");
    let members = word(plan, 8);
    assert!((1..=128).contains(&members));
    assert_eq!(plan.len(), 32 + 192 * members);
    assert_eq!(word(plan, 16), 0);
    let total = word(plan, 24);
    assert!((24..=64 << 20).contains(&total));
    assert!(offset < total && (1..=HIA_SOURCE_TRANSPORT_WINDOW).contains(&count));
    assert!(count <= total - offset);
    let (mut first, mut length, mut cursor, mut covered) = (0usize, 0usize, 0usize, 24usize);
    for index in 0..members {
        let at = word(plan, 32 + 192 * index);
        let start = word(plan, 40 + 192 * index);
        let size = word(plan, 48 + 192 * index);
        let label = word(plan, 56 + 192 * index);
        assert_eq!(at, covered);
        assert!((7..=123).contains(&label) && (1..=1 << 20).contains(&size));
        assert_eq!(start, at + 24 + label);
        assert!(start <= total && size <= total - start);
        let left = start.max(offset);
        let right = (start + size).min(offset + count);
        if left < right {
            let source_at = cursor + left - start;
            if length == 0 { first = source_at; } else { assert_eq!(source_at, first + length); }
            length += right - left;
        }
        covered = start + size;
        cursor += size;
    }
    assert_eq!(covered, total);
    assert_eq!(cursor, source.len());
    assert!(length <= count && first <= source.len() && length <= source.len() - first);
    let mut frame = Vec::with_capacity(64 + plan.len() + length);
    for word in [2usize, plan.len(), source.len(), offset, count, first, length, 0] {
        frame.extend_from_slice(&u64::try_from(word)
            .unwrap_or_else(|_| panic!("transport frame word width")).to_le_bytes());
    }
    frame.extend_from_slice(plan);
    frame.extend_from_slice(&source[first..first + length]);
    assert!(frame.len() <= 1 << 20);
    frame
}
