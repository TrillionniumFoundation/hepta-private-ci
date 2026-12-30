//! Only this integration-test executable observes its allocator. Malformed
//! inputs and their digest pins are built before measurement starts.

use std::alloc::GlobalAlloc;
use std::alloc::Layout;
use std::alloc::System;
use std::cell::Cell;
use std::fmt::Debug;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::decode_cell_head_canonical_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct AllocationStats {
    requests: usize,
    requested_bytes: usize,
}

thread_local! {
    static ALLOCATIONS: Cell<Option<AllocationStats>> = const { Cell::new(None) };
}

struct ProbeAllocator;

#[global_allocator]
static ALLOCATOR: ProbeAllocator = ProbeAllocator;

fn record_allocation(bytes: usize) {
    // The constant-initialized Cell neither allocates nor unwinds. Ignore
    // other threads and calls after this thread's TLS has been destroyed.
    let _ = ALLOCATIONS.try_with(|counter| {
        if let Some(mut stats) = counter.get() {
            stats.requests = stats.requests.saturating_add(1);
            stats.requested_bytes = stats.requested_bytes.saturating_add(bytes);
            counter.set(Some(stats));
        }
    });
}

// SAFETY: all operations forward unchanged pointers/layouts to System. The
// observational counter does not affect allocation or deallocation.
unsafe impl GlobalAlloc for ProbeAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record_allocation(layout.size());
        // SAFETY: caller supplies the original valid GlobalAlloc layout.
        unsafe { System.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record_allocation(layout.size());
        // SAFETY: caller supplies the original valid GlobalAlloc layout.
        unsafe { System.alloc_zeroed(layout) }
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        record_allocation(new_size);
        // SAFETY: caller supplies System's allocation and valid new size.
        unsafe { System.realloc(ptr, layout, new_size) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        // SAFETY: all allocations above originate from System.
        unsafe { System.dealloc(ptr, layout) }
    }
}

struct ResetCounter;

impl Drop for ResetCounter {
    fn drop(&mut self) {
        let _ = ALLOCATIONS.try_with(|counter| counter.set(None));
    }
}

fn measured<T>(operation: impl FnOnce() -> T) -> (T, AllocationStats) {
    assert!(ALLOCATIONS.with(Cell::get).is_none());
    let reset = ResetCounter;
    ALLOCATIONS.with(|counter| counter.set(Some(AllocationStats::default())));
    let result = operation();
    let stats = match ALLOCATIONS.with(Cell::take) {
        Some(stats) => stats,
        None => panic!("allocation measurement disappeared"),
    };
    drop(reset);
    (result, stats)
}

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("fixture failed: {error:?}"))
}

#[test]
fn head_codec_rejects_malformed_extents_without_allocating() {
    let cell = must(StableId::new("cell:codec-probe"));
    let generation = must(Generation::new(7));
    let encoder = Digest32::of_bytes(b"codec-probe-encoder");
    let weights = vec![0; 6];
    let bias = vec![0; 3];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 2, /*action_width*/ 1, &weights,
        &bias, /*threshold*/ 0,
    );
    let head = must(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 2, /*action_width*/ 1,
        weights, bias, /*threshold*/ 0,
    ));
    let bytes = head.canonical_bytes();
    let id_length_offset = b"hepta.neuron.cell-head.v1".len();
    let generation_offset = id_length_offset + 8 + head.cell_id().as_str().len();
    let mut rejected = 0usize;
    let mut reject = |bytes: &[u8]| {
        let pin = Digest32::of_bytes(bytes);
        let (result, stats) = measured(|| decode_cell_head_canonical_v1(bytes, pin));
        assert!(result.is_err());
        assert_eq!(stats, AllocationStats::default());
        rejected += 1;
    };
    for length in 0..bytes.len() {
        reject(&bytes[..length]);
    }
    for offset in [
        id_length_offset,
        generation_offset + 40,
        generation_offset + 48,
        generation_offset + 64,
        generation_offset + 120,
    ] {
        let mut changed = bytes.clone();
        changed[offset..offset + 8].copy_from_slice(&u64::MAX.to_be_bytes());
        reject(&changed);
    }
    let mut changed = bytes.clone();
    changed.extend_from_slice(&[0; 8]);
    reject(&changed);
    // A legitimate decode must allocate owned values: this checks that the
    // same instrumentation is active, rather than passing with a dead probe.
    let (decoded, success_stats) = measured(|| decode_cell_head_canonical_v1(&bytes, digest));
    assert_eq!(must(decoded), head);
    assert!(success_stats.requests > 0);
    assert!(success_stats.requested_bytes > 0);
    let report = serde_json::json!({
        "schema": "hepta.cell-head-codec.allocation-probe.v1",
        "malformed_cases": rejected,
        "malformed_requested_bytes_each": 0,
        "malformed_allocations_each": 0,
        "valid_input_bytes": bytes.len(),
        "valid_requests": success_stats.requests,
        "valid_requested_bytes": success_stats.requested_bytes,
    });
    println!("HEPTA_HEAD_CODEC_ALLOCATION {report}");
}
