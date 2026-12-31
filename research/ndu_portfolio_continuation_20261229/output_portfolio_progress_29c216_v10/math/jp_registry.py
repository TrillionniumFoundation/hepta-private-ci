"""Fixed complete output and mutation registry; no numerical work."""
POINT_KINDS = ("GRAPH", "CHARGES", "OPTIMAL", "SELECTED_OWN", "DECOMPOSITION", "MOMENT", "REVERSE")
PREFIX_NAMES = ("INPUT.original.json", "DURATION_INPUT.original.json", "PHYSICAL_INPUT.original.json", "STATE_BEFORE.json")
EXTRA_NAMES = ("BASELINE_FIXED_OWN.json", "BASELINE_FIXED_DECOMPOSITION.json")
TAIL_NAMES = ("FRESH_CALLS.json", "CANDIDATE_RECORD.json", "STATE_PENDING.json", "SUMMARY.json")
POSITIVE_NAMES = PREFIX_NAMES + tuple("P%02d.%s.json" % (i,k) for i in range(13) for k in POINT_KINDS) + EXTRA_NAMES + TAIL_NAMES
NEGATIVE_SPECS = (
    ("N01", "optimal", "P00.OPTIMAL.json", ("gamma",), "old_gamma", "EXACT_SAVED_JOIN", "P00_opt.gamma"),
    ("N02", "own", "P00.SELECTED_OWN.json", ("rows","x0/root","actions",2,"child_values",0), "shift_box", "EXACT_SAVED_JOIN", "P00_own/x0/root::A"),
    ("N03", "optimal", "P00.OPTIMAL.json", ("rows","x0/root","actions"), "drop_last", "ALL_ACTIONS", "x0/root"),
    ("N04", "own", "P00.SELECTED_OWN.json", ("choices","x0/root"), "unregistered", "EXACT_SAVED_JOIN", "P00_own.full_policy"),
    ("N05", "graph", "P00.GRAPH.json", ("nodes","x0/root","actions",2,"p_jvp",1), "zero_law", "EXACT_SAVED_JOIN", "x0/root.complete_actions"),
    ("N06", "graph", "P00.GRAPH.json", ("nodes","x0/root/reset","b"), "refund", "EXACT_SAVED_JOIN", "x0/root/reset.b"),
    ("N07", "graph", "P00.GRAPH.json", ("nodes","x0/root/reset","clock","elapsed"), "quarter", "EXACT_SAVED_JOIN", "x0/root/reset.clock"),
    ("N08", "ledger", "P00.CHARGES.json", ("nodes","x0/root","actions","A","time_fee"), "zero", "EXACT_SAVED_JOIN", "x0/root.complete_ledger"),
    ("N09", "decomposition", "P00.DECOMPOSITION.json", ("nodes","x0/root","quality"), "shift_q", "EXACT_SAVED_JOIN", "x0/root.full_nominal_decomposition"),
    ("N10", "decomposition", "P00.DECOMPOSITION.json", ("nodes","x0/root","risk_cost"), "shift_box", "EXACT_SAVED_JOIN", "x0/root.full_nominal_decomposition"),
    ("N11", "candidate", "CANDIDATE_RECORD.json", ("candidates",0,"eligible"), "toggle", "EXACT_SAVED_JOIN", "joint.complete_candidates"),
    ("N12", "candidate", "CANDIDATE_RECORD.json", ("baseline","optimal_value"), "shift_box", "EXACT_SAVED_JOIN", "joint.complete_candidates"),
    ("N13", "candidate", "CANDIDATE_RECORD.json", ("candidates",), "drop_last", "EXACT_SAVED_JOIN", "joint.complete_candidates"),
    ("N14", "candidate", "CANDIDATE_RECORD.json", ("selected_id",), "unregistered", "EXACT_SAVED_JOIN", "joint.complete_candidates"),
    ("N15", "pending", "STATE_PENDING.json", ("candidate","policy_identity","sha256"), "bad_sha", "EXACT_SAVED_JOIN", "joint.pending_state"),
    ("N16", "summary", "SUMMARY.json", ("continuous_parameter_global_optimum_claimed",), "toggle", "EXACT_SAVED_JOIN", "joint.complete_summary"),
)
ALL_NAMES = POSITIVE_NAMES + ("MATH_INDEX.json",) + tuple(x[0]+".json" for x in NEGATIVE_SPECS) + ("NEGATIVE_INDEX.json",)
