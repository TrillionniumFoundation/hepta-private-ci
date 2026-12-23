"""Static field/shape arithmetic only. Does not import science or read data arrays."""
import hashlib
import json
from pathlib import Path

CLOSURE = "16cbaa844f3f0e5dbcca39dd37b18a9a4be598e2a7703fa8813b9ef6d86eafb5"


def report():
    root = Path(__file__).resolve().parent
    raw = (root/"TORCH_QUALIFICATION_SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == CLOSURE
    sources = json.loads(raw)["files"]
    for name, expected in sources.items():
        source = (root.parent/name).read_bytes()
        assert len(source) == expected["bytes"]
        assert hashlib.sha256(source).hexdigest() == expected["sha256"]
    groups = {}
    # n=1/8, t=0/1/4/8, storage w=8/4. Original IDs cost at most eight bytes.
    numeric = sum(224+48*w+n*(1192+96*w+8*t)
                  for _ in range(6) for w in (8, 4) for n in (1, 8) for t in (0, 1, 4, 8))
    groups["numerical"] = dict(cases=96, npy_fields=96*21, raw_bytes=numeric)
    # Two-row baseline: inputs/body/branch coordinates+labels/readouts/gradients.
    groups["fd_baseline"] = dict(cases=6, npy_fields=6*21, raw_bytes=6*9608)
    # Per stencil: 14 fields, 6592 bytes. Four stencils, one analytic scalar,
    # then centered(2), Richardson(1), scaled errors(3), stored objectives(4).
    groups["fd_coordinate"] = dict(cases=336, npy_fields=336*(1+4*14+4),
        raw_bytes=336*(4*6592+8+80), per_case_raw_bytes=4*6592+8+80)
    # Per dtype: ten base records + row/linearity/frozen/version/second/proj/stride.
    groups["structure"] = dict(cases=20, npy_fields=2*155,
        raw_bytes=sum(48640+3424*w for w in (8, 4)))
    # The mixed-dtype U1 subtracts 64 bytes in F64 and adds 64 in F32.
    groups["invalid"] = dict(cases=35, npy_fields=2*186+1,
        raw_bytes=(48672-64)+(31120+64)+32)
    fields = sum(x["npy_fields"] for x in groups.values())
    cases = sum(x["cases"] for x in groups.values())
    raw_bytes = sum(x["raw_bytes"] for x in groups.values())
    max_name = len("reference_external_input_grad.npy")
    max_raw_field = 129*16*8
    npy_headers = 256*fields
    # Conditional format budget: does not assert the runtime compressor/version.
    zip_structure = (152+2*max_name)*fields+98*cases
    n = max_raw_field+256
    deflate_overhead = ((n >> 12)+(n >> 14)+(n >> 25)+13)*fields
    core = raw_bytes+npy_headers+zip_structure+deflate_overhead
    return dict(schema="hepta.ndu.torch-static-artifact-capacity.v1",
        scope="Static PASS-layout arithmetic; no Torch/NumPy import, scientific data or qualification execution",
        scientific_closure_sha256=CLOSURE, groups=groups, total_cases=cases,
        total_npy_fields=fields, raw_array_byte_upper_bound=raw_bytes,
        id_width_assumption="At most eight bytes per saved integer ID; no ID words read",
        largest_raw_array_bytes=max_raw_field, longest_npy_filename_bytes=max_name,
        fixed_22_source_bytes=sum(x["bytes"] for x in sources.values()),
        conditional_format_model=dict(npy_header_per_field=256, npy_headers=npy_headers,
            zip_structure=zip_structure, default_deflate_overhead_model=deflate_overhead,
            core_npz_bytes=core, remaining_to_32mib_before_other_content=33554432-core,
            assumptions=["Every primitive NPY header is at most 256 bytes",
                "Default zlib compressBound-style overhead model applies",
                "ZIP64/descriptor allowance is 152+2*filename bytes plus 98 end bytes per NPZ"],
            is_unconditional_producer_bound=False),
        complete_32mib_bound_proved=False, provider_cap_bytes=33554432,
        not_bounded_by_this_inventory=["Uncapped exception message and traceback text",
            "Uncapped environment/package/threadpool metadata",
            "EVIDENCE_INDEX/result JSON, six reference sources and receipts",
            "Outer archive, cloud status and complete stdout/stderr"],
        required_gate="Measure complete original output bytes before collection; preserve oversize/failed originals durably and never auto-release missing-main-archive output")


if __name__ == "__main__":
    value = report()
    destination = Path(__file__).with_name("TORCH_STATIC_CAPACITY.json")
    destination.write_text(json.dumps(value, indent=2, sort_keys=True)+"\n")
    print(json.dumps(value, sort_keys=True))
