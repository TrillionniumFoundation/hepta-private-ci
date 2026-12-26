#!/usr/bin/env python3
"""Independent grammar/algebra bound, not Rust execution or measured peak RSS."""
import json

shapes = [(p * p + a * p, p, a) for p in range(2, 66)
          for a in range(1, 17) if a * p <= 1024]
entries, p, a = max(shapes)
assert (entries, p, a) == (5200, 65, 15)
sets = 17  # at most 16 complete normalized contributions and their union
matrix_bytes = sets * entries * 16
assert matrix_bytes == 1_414_400
assert 256 * (1 << 27) ** 2 == 1 << 62
assert len(str(-(1 << 62))) == 20

# Canonical ASCII JSON: at most 3 digits per byte, 32 bytes per digest.
digest_json = 2 + 32 * 3 + 31
assert digest_json == 129
matrix_json = sets * (entries * 21 + 4)
row_json = 512 * (3 * digest_json + 5)
group_json = 256 * (2 * digest_json + 4) + 16 * (2 * digest_json + 8) + 2
supervision_and_source_fields = 32_768
other_material_fields = 65_536
# The original numeric dataset remains capped at 1 MiB by its existing API.
embedded_dataset = 2 * 1_048_576 + 2
material_bound = (matrix_json + row_json + group_json
                  + supervision_and_source_fields + other_material_fields
                  + embedded_dataset)
assert material_bound < 5 * 1_048_576 < 16 * 1_048_576

# Independent grant bound: 16 grants, each may coauthorize all 512 rows.
grant_rows = 16 * 512 * (1 + 2 * digest_json + 5)
grant_metadata = 16 * (2 * 130 + digest_json + 8)
# Bound material by the full configurable cap here, deliberately more generous
# than the grammar bound above; escaping ASCII strings costs at most twice.
frame_bound = (2 * 16 * 1_048_576 + 2
               + 2 * 1_048_576 + 2  # ordinary parent artifact string
               + 2 * 131_072 + 2  # exact existing request string
               + grant_rows + grant_metadata
               + 65_536)  # binding, 17 readbacks, field names and punctuation
assert frame_bound < 40 * 1_048_576 < 64 * 1_048_576

print(json.dumps({
    "kind": "conservative mathematical JSON bound; not native or RSS measurement",
    "maximizing_shape": {"input_width": p - 1, "p": p, "action_width": a,
                         "normalized_sources": 16, "matrix_sets": sets},
    "matrix_entries_per_set": entries,
    "raw_i128_matrix_bytes": matrix_bytes,
    "material_components": {"matrices": matrix_json, "all_row_commitments": row_json,
                            "groups": group_json, "source_fields_allowance": supervision_and_source_fields,
                            "remaining_fields_allowance": other_material_fields,
                            "embedded_dataset": embedded_dataset},
    "material_upper_bound_bytes": material_bound,
    "material_hard_ceiling_bytes": 16 * 1_048_576,
    "max_grant_row_assignments": 16 * 512,
    "admission_frame_upper_bound_bytes": frame_bound,
    "frame_hard_ceiling_bytes": 64 * 1_048_576,
}, indent=2, sort_keys=True))
