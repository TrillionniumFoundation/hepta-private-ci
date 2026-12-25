"""Fixed main goals plus three countermodels; no extra solver checks."""
from .hia_safe_core import require
from .hia_affine_publish_tail_projection import reduce_tail_goals

QUERIES = (
    ("tail_contract_nonvacuous", "sat"),
    ("tail_fixed_call_table_and_accesses", "unsat"),
    ("tail_original_f3_contract_and_normal_domain", "unsat"),
    ("tail_no_callee_private_readback", "unsat"),
    ("tail_complete_external_byte_projection", "unsat"),
    ("tail_return_slot_and_epilogue", "unsat"),
    ("mutant_completion_offset_8", "sat"),
    ("mutant_completion_value_0", "sat"),
    ("mutant_return_value_255", "sat"),
)


def obligations(model, code):
    z, b, f = model.z, model.bv, model.frame
    normal = model.run(code)
    call = normal["calls"][0]
    args, r = call["words"], normal["registers"]
    wrong_call = [args[0] != model.work, args[1] != model.wlen,
                  args[2] != b(24), args[3] != b(1),
                  call["arguments"] != f-b(3376),
                  call["result"] != f-b(2864),
                  call["sp"] != f-b(3384),
                  call["continuation"] != model.codebase+b(8269)]
    callee = model.callee_assumptions(call)
    # Instantiates the retained f3 theorem's original 20 assumptions unchanged.
    callee_bad = z.Or(z.Not(z.And(*callee)), z.Not(normal["normal"]))
    private_lo, private_hi = call["sp"]-b(4096), call["sp"]+b(8)
    require(len(normal["post_call_reads"]) == 5,
            "tail exact five loads after summarized return")
    readback = z.Or(*[
        z.Not(model.separate(a, a+b(8), private_lo, private_hi))
        for a in normal["post_call_reads"]])
    wrong_return = [r["rax"] != b(256), r["rdx"] != model.result,
                    r["rsp"] != f+b(16), r["rbp"] != model.saved_rbp,
                    normal["return_pc"] != model.return_pc]
    wrong_return.extend(r[name] != value for name, value in model.initial_saved.items())
    external_goal, return_goal = reduce_tail_goals(model, normal, wrong_return)
    goals = [
        model.true, z.Or(*normal["faults"], *wrong_call),
        callee_bad, readback, external_goal, return_goal,
    ]
    for mutation in ("offset_8", "completion_0", "return_255"):
        changed = model.run(code, mutation)
        goals.append(z.And(changed["normal"], z.Not(z.Or(*changed["faults"])),
                           model.byte_mismatch(changed)))
    require(len(goals) == len(QUERIES) == 9 and model.complete_runs == 4,
            "tail complete finite obligation inventory")
    return tuple((goal, list(model.h)) for goal in goals)

