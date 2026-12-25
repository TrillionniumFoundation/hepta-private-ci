"""Three exact template refusals and full custody; no second SMT invocation."""
from hepta.hia_safe_core import SafeCoreRejected, require


def run_remaining(modules, payload, proof, read_query, expected_solver,
                  source_hashes, cases, checkpoint):
    receipt = modules["hia_affine_publish_tail_receipt"]
    binding = modules["hia_affine_publish_tail_binding"]
    row = dict(name="T10_saved_query_and_retained_custody",
               attempted=True,passed=False,status="incomplete")
    cases.append(row)
    detail = receipt.check_tail_receipt(proof,read_query,expected_solver,source_hashes)
    row.update(passed=True,status="passed",detail=detail)
    original = payload["image"][binding.START:binding.END]
    call, word = bytearray(original), bytearray(original)
    call[binding.CALL-binding.START+1] ^= 1
    word[8177-binding.START+2] = 0
    fixtures = (
        ("T11_short_window",original[:-1],"publication tail exact extent"),
        ("T12_changed_call_target",bytes(call),"publication tail exact instruction"),
        ("T13_changed_completion_word",bytes(word),"publication tail exact instruction"),
    )
    for name,raw,marker in fixtures:
        checkpoint()
        row = dict(name=name,attempted=True,passed=False,status="incomplete",
            actual_image_modified=False,synthetic_template_bytes=len(raw),new_solver_checks=0)
        cases.append(row)
        error = None
        try:
            binding.decode_tail(raw)
        except SafeCoreRejected as exc:
            error = str(exc)
        require(error is not None and marker in error,"fixed tail template rejection:"+name)
        row.update(passed=True,status="passed",actual_rejection=error)
    checkpoint()
    return dict(synthetic_negative_cases=3,extra_solver_checks=0,
                same_original_image=True,fixture_bytes=[162,163,163])
