"""Finite names and negative specifications only, shared as input metadata."""
POINT_KINDS = ("GRAPH", "CHARGES", "OWN", "MOMENT", "REVERSE", "DECOMPOSITION")
EXTRA_NAMES = ("P00.OPTIMAL.json", "P00.SELECTED_OWN.json", "P00.SELECTED_DECOMPOSITION.json",
               "P00.BETA0_OWN.json", "P00.BETA0_DECOMPOSITION.json")
PREFIX_NAMES = ("INPUT.original.json", "PHYSICAL_INPUT.original.json", "PARAMETER_STATE_BEFORE.json")
TAIL_NAMES = ("NOOP_DIAGNOSTICS.json", "FRESH_CALLS.json", "CANDIDATE_RECORD.json",
              "PARAMETER_STATE_PENDING.json", "SUMMARY.json")
POSITIVE_NAMES = PREFIX_NAMES + tuple("P%02d.%s.json" % (i, k)
                  for i in range(13) for k in POINT_KINDS) + EXTRA_NAMES + TAIL_NAMES
NEGATIVE_SPECS = (
    ("N01", "value", "P00.OWN.json", ("gamma",), "old_discount"),
    ("N02", "value", "P00.OWN.json", ("rows", "x0/root", "actions", 2, "charge", "time_fee"), "zero"),
    ("N03", "value", "P00.OWN.json", ("rows", "x0/root", "actions", 2, "pre_fee"), "compute_only"),
    ("N04", "value", "P00.OWN.json", ("rows", "x0/root", "actions", 2, "post_fees", 3), "compute_only"),
    ("N05", "value", "P00.OWN.json", ("rows", "x0/root", "actions", 1, "discount"), "old_discount"),
    ("N06", "graph", "P00.GRAPH.json", ("nodes", "x0/root/reset", "clock", "elapsed"), "quarter"),
    ("N07", "graph", "P00.GRAPH.json", ("nodes", "x0/root/reset", "b"), "refund"),
    ("N08", "ledger", "P00.CHARGES.json", ("nodes", "x0/root/A/e0", "compute_fee_paid"), "zero"),
    ("N09", "ledger", "P00.CHARGES.json", ("nodes", "x0/root/A/e0", "time_fee_paid"), "zero"),
    ("N10", "graph", "P00.GRAPH.json", ("nodes", "x0/root", "actions", 2, "p_jvp", 1), "zero_law"),
    ("N11", "reverse", "P00.REVERSE.json", ("nodes", "x0/root", "seeds", "q"), "psi_for_q"),
    ("N12", "graph", "P00.GRAPH.json", ("nodes", "x0/root/A/e0", "dz", 2, 0), "double"),
    ("N13", "decomposition", "P00.DECOMPOSITION.json", ("nodes", "x0/root", "compute_fee"), "double"),
    ("N14", "decomposition", "P00.DECOMPOSITION.json", ("nodes", "x0/root", "duration"), "zero"),
    ("N15", "candidate", "CANDIDATE_RECORD.json", ("candidates",), "drop_last"),
    ("N16", "candidate", "CANDIDATE_RECORD.json", ("selected_id",), "unregistered"),
)
ALL_NAMES = POSITIVE_NAMES + ("MATH_INDEX.json",) + tuple(n + ".json" for n, *_ in NEGATIVE_SPECS) + ("NEGATIVE_INDEX.json",)

