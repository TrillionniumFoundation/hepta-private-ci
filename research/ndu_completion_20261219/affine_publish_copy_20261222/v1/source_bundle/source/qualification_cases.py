"""Three fixed byte-template refusals plus complete saved-query custody."""
from hepta.hia_safe_core import SafeCoreRejected, require


def run_remaining(modules, payload, proof, read_query, expected_solver,
                  source_hashes, cases, checkpoint):
    receipt = modules["hia_affine_publish_receipt"]
    binding = modules["hia_affine_publish_binding"]
    row = dict(name="P13_saved_query_custody",attempted=True,passed=False,status="incomplete")
    cases.append(row)
    detail = receipt.check_publish_receipt(proof,read_query,expected_solver,source_hashes)
    row.update(passed=True,status="passed",detail=detail)
    original = payload["image"][binding.START:binding.END]
    branch = bytearray(original)
    branch[8056-binding.START] ^= 1
    direction = bytearray(original)
    direction[binding.CLD-binding.START] = 0xfd
    fixtures = (
        ("P14_short_window",original[:-1],"publication window extent"),
        ("P15_changed_branch_displacement",bytes(branch),"publication exact instruction bytes"),
        ("P16_direction_opcode_changed",bytes(direction),"publication exact instruction bytes"),
    )
    for name,raw,marker in fixtures:
        checkpoint()
        row = dict(name=name,attempted=True,passed=False,status="incomplete",
                   actual_image_modified=False,synthetic_template_bytes=len(raw),new_solver_checks=0)
        cases.append(row)
        error = None
        try:
            binding.decode_window(raw)
        except SafeCoreRejected as exc:
            error = str(exc)
        require(error is not None and marker in error,"fixed copy negative rejection:"+name)
        row.update(passed=True,status="passed",actual_rejection=error)
    checkpoint()
    return dict(synthetic_negative_cases=3,extra_solver_checks=0,
                same_original_image=True,fixture_bytes=[200,201,201])
