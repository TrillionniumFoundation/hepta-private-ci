"""Bind all147 previously completed geometric domains; do not solve them again.

Only the committed empty flag and complete representable interval are exposed
to the new compiler. Previous best words, L2 objectives, winners and rational
slacks are deliberately not part of the returned interface.
"""
from io_support import need, parse_unique
from planning_contracts import Family, RankInterval, COORDINATES, MAX_RANK
from f32_direct_projection import rank_word


def bind_all_families(blobs, counters):
    saved = parse_unique(blobs["family_results"])
    need(saved["support_at_most"] == 1 and
         saved["complete_original_F32_family_union_analyzed"] is True and
         saved["all_implicit_family_parameter_hypotheses_reported"] is True and
         saved["global_full_Q_or_NDU_optimality_claimed"] is False,
         "original completed support-at-most-one domain, not an all-weight optimum")
    records = saved["families"]
    raw_parent = blobs["family_base_q147_f32"]
    need(type(records) is list and len(records) == COORDINATES and
         len(raw_parent) == 4 * COORDINATES, "complete original147 axes")
    families, public_rows = [], []
    nonempty = 0
    for coordinate, row in enumerate(records):
        need(row["coordinate"] == coordinate and type(row["empty"]) is bool,
             "unique original unpermuted family axis")
        parent_word = int.from_bytes(raw_parent[4*coordinate:4*coordinate+4], "little")
        need((parent_word & 0x7f800000) != 0x7f800000, "finite fixed parent word")
        geometric = None
        domain_words = None
        if not row["empty"]:
            interval = row["complete_F32_interval"]
            lo, hi = interval["lower_rank"], interval["upper_rank"]
            need(interval["empty"] is False and type(lo) is int and type(hi) is int
                 and 0 <= lo <= hi <= MAX_RANK, "previous complete nonempty rank interval")
            need(interval["sqrt_evaluations"] == 0, "original exact squared ball comparison")
            for key, rank in (("lower_word", lo), ("upper_word", hi)):
                token = interval[key]
                need(type(token) is str and len(token) == 8 and
                     all(c in "0123456789abcdef" for c in token), "original canonical F32 hex")
                word = int(token, 16)
                # Numeric rank identifies both signed zero storage words.
                expected = rank_word(rank)
                need(word == expected or
                     ((word & 0x7fffffff) == 0 and (expected & 0x7fffffff) == 0),
                     "saved endpoint word agrees with the original numeric rank")
                counters["saved_geometric_endpoint_word_rank_checks"] += 1
            geometric = RankInterval(lo, hi)
            domain_words = [interval["lower_word"], interval["upper_word"]]
            nonempty += 1
        families.append(Family(coordinate, parent_word, geometric, coordinate))
        public_rows.append({"coordinate": coordinate, "row": coordinate // 49,
            "feature_or_bias": coordinate % 49, "parent_f32_word": f"{parent_word:08x}",
            "previous_geometric_empty": row["empty"],
            "original_rank_interval": None if geometric is None else [geometric.lower, geometric.upper],
            "original_endpoint_words": domain_words})
        counters["saved_geometric_family_records_bound"] += 1
    need(nonempty == saved["nonempty_families"] == 95, "original95 nonempty and52 empty")
    return tuple(families), {"schema": "hepta.shared147.original-geometric-domains.v1",
        "families": public_rows, "nonempty_families": nonempty, "empty_families": 52,
        "common_parent_applies_separately_to_every_family": True,
        "previous_objectives_or_winner_used_by_new_algorithm": False,
        "new_slack_or_ball_or_rank_search": False,
        "geometric_result_is_prior_saved_output_not_new_result": True}
