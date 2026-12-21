"""Data binding and exact checks for the cell-reserve experiment.

No neural forward, reverse, solver or codec is called here. The parent charges
these finite exact operations inside its existing model-build/check budgets.
"""
import math
import struct
from fractions import Fraction as F
import exact_cell_model as cell

EXPECTED = {
    "historical288": (1562281, "3493851c6578f7e9103a4d2d7c0ae12435150220d876de9222fea8af0c77fe22",
                      "59c11984c56c5c7fce32db992f5faccd224748a3"),
    "focus36": (3080694, "64cc7dbf5fab1641751b9c3078a746a83263f203bc347af9e60051a1ff6a2026",
                "0ca3c3992614c1085ffda22f84c739ce76ec43b5"),
}
OLD_DIRECTION = "e74b55fd14c67fcfabfd37e7f0342b5908407c5ca8128ce6f10ab881c4d0968f"


def admit(record, read_pin, parse, need, check):
    need(set(record) == {"historical288", "focus36", "old_direction", "old_manifest"},
         "complete fixed repair-evidence input menu")
    documents = {}
    for name, (size, sha, git) in EXPECTED.items():
        check()
        pin = record[name]
        need((pin["bytes"], pin["sha256"], pin["git_blob"]) == (size, sha, git),
             "complete immutable original diagnostic identity")
        documents[name] = parse(read_pin(pin))
    historic, focus = documents["historical288"], documents["focus36"]
    need(historic["normal"] is True
         and historic["schema"] == "roundcontext-r2-reservation-288-exact-result-v1"
         and historic["analyzed_anchor"] == cell.ANCHOR
         and historic["original_theta0"] == cell.ORIGIN
         and len(historic["observed_common_buffers"]) == 96,
         "unchanged full historical diagnosis, same anchor and original ball")
    need(focus["normal"] is True and focus["context"] == 2
         and focus["schema"] == "roundcontext-r2-context2-content-routing-and-cells.v1"
         and focus["retained_checkpoint"] == cell.ANCHOR
         and len(focus["coordinates"]) == 36, "complete original focus report")
    need(record["old_manifest"]["git_blob"] == "ee89c8273b0275fbfdd43df6b791446044627f88"
         and record["old_manifest"]["bytes"] == 17326
         and record["old_manifest"]["sha256"] == "1a73012cd76ce3be192dff09108c64c0887c855b9c015e12216e1c0d6964a61d",
         "unchanged rejected R2 manifest")
    manifest = parse(read_pin(record["old_manifest"]))
    matches = [row for row in manifest["files"] if row["name"] == "DIRECTION.f64le"]
    need(manifest["publication_complete"] is True and len(matches) == 1,
         "original complete rejected direction publication")
    need(matches[0]["bytes"] == record["old_direction"]["bytes"] == 6616984
         and matches[0]["sha256"] == record["old_direction"]["sha256"] == OLD_DIRECTION,
         "one complete old nominal direction, not a new checkpoint or candidate")
    documents["source_pins"] = {name:dict(pin) for name,pin in record.items()}
    return documents


def project_and_compile(model, basis, anchors, evidence, check, need):
    need(model["anchor_checkpoint_sha256"] == cell.ANCHOR
         and model["original_theta0_sha256"] == cell.ORIGIN,
         "method frozen at the accepted 80/96 point, unchanged theta0 center")
    raw_nodes = basis["raw_policy_tangents"]["nodes"]
    need(len(raw_nodes) == 72 and len(anchors) == 8, "complete raw policy physical-node inputs")
    for ordinal, node in enumerate(raw_nodes):
        check()
        context, local = divmod(ordinal,9)
        actual = anchors[context]["nodes"][local]
        need((node["context"],node["node"]) == (context,local)
             and node["raw_f32_hex"] == actual["policy_f32_hex"]
             and node["legal"] == actual["legal_actions"] == [0,1,2,3,4],
             "raw K uses precisely the saved actual current F32 actor words")
        need(cell.cell_reference(node["raw_f32_hex"])["counts"] == actual["integer_counts"],
             "same original integer Hamilton rule before the proposed change")
    historical = evidence["historical288"]["observed_common_buffers"]
    buffer_rows = []
    for row in historical:
        buffer_rows.append({key:row[key] for key in
            ("index","law","context","modality","signed_b","observed_common_E","future_uniform_bound_claimed")})
    focus_rows = []
    for mode in (1,2,3):
        for label, lam in cell.LAMBDAS:
            found = [row for row in evidence["focus36"]["coordinates"]
                     if row["context"] == 2 and row["law"] == "legacy_hamilton16"
                     and row["modality"] == mode and row["label"] == label]
            need(len(found) == 1, "one actual M0 source row")
            row = found[0]
            need(cell.rational(row["lambda"]) == lam, "same original three lambda identities")
            focus_rows.append(dict(label=label,context=2,law="legacy_hamilton16",modality=mode,
                **{"lambda":cell.pair(lam)}, M0=row["media_at_old_probability"],
                kappa=row["kappa"],anchor_quality=row["anchor_quality"]))
    body = {"schema":"cell-reserve-parent-pinned-projection.v1",
            "anchor_checkpoint_sha256":cell.ANCHOR,
            "quality_semantics":"fixed-anchor-Hamilton-leaf-mass",
            "sources":evidence["source_pins"],"historical_buffer_rows":buffer_rows,
            "focus_M0_rows":focus_rows,"media_calibration":basis["old_direction_media_calibration"],
            "raw_policy_nodes":raw_nodes}
    model["schema"] = "fresh-joint-F64-cell-reserve-LP-data.v1"
    model["cell_reserve"] = body
    encoded = model["unique_A_f64_hex"]
    need(len(encoded) == 2304*16 and len(model["scientific_quality_rows"]) == 96,
         "same 48-by-48 new quality contractions")
    quality_rows = []
    for row in model["scientific_quality_rows"]:
        index = row["unique_gradient_row"]
        values = (["0000000000000000"]*48 if index is None else
                  [encoded[16*(48*index+j):16*(48*index+j+1)] for j in range(48)])
        quality_rows.append(dict(law=row["law"],context=row["context"],modality=row["modality"],
                                 signed_b=row["signed_exact_target_deficit"],A_f64_words=values))
    identity = dict(original_theta0_sha256=cell.ORIGIN,anchor_checkpoint_sha256=cell.ANCHOR,
                    calibration_git=cell.CALIBRATION_GIT,focus_git=cell.FOCUS_GIT,
                    new_legacy_quality_proxy="fixed-anchor-Hamilton-leaf-mass",
                    new_raw_policy_tangent="same-fresh-basis-full-feedback-chain")
    exact_model = cell.build_model(identity,quality_rows,raw_nodes,evidence["historical288"],
                                  evidence["focus36"],basis["old_direction_media_calibration"],check)
    return model, exact_model


def check_child(exact_model, coefficients, child_certificate, check, need):
    words = [struct.pack("<d",value).hex() for value in coefficients]
    report = cell.verify_direction(exact_model,words,check)
    candidate = child_certificate["candidate"]
    need(candidate is not None and candidate["target_lambda"] == ["1","2"],
         "complete child target-half certificate")
    need([row["full_increment"] for row in report["quality_rows"]] ==
         candidate["quality_changes_exact"], "parent independent original A dot c")
    need(report["required_buffered_elasticity"] == candidate["buffered_t_required_exact_rhs"]
         and report["all_predicted_full_guards_pass"] == candidate["all_exact_guard_rows_pass"]
         and report["buffered_t_at_most_zero_reference"] == candidate["buffered_exact_rhs_t_bound_pass"],
         "exact guarded-half predicates agree, without using them as hard quality gates")
    upper_values, upper_required, zero_reference = [], F(0), F(0)
    for row, predicted in zip(exact_model["quality_rows"], report["quality_rows"]):
        check()
        rhs = cell.rational(row["rhs"])
        value = float(rhs)
        need(math.isfinite(value), "finite buffered RHS conversion")
        if F.from_float(value) < rhs:
            value = math.nextafter(value,math.inf)
        upper = F.from_float(value)
        need(upper >= rhs and F.from_float(math.nextafter(value,-math.inf)) < rhs,
             "parent least upper buffered RHS")
        upper_values.append(cell.pair(upper))
        full = cell.rational(predicted["full_increment"])
        upper_required = max(upper_required,upper-full/2)
        zero_reference = max(zero_reference,upper)
    need(cell.pair(upper_required) == candidate["buffered_t_required_upper_F64_rhs"]
         and (upper_required <= zero_reference) == candidate["buffered_upper_F64_rhs_t_bound_pass"],
         "upper-RHS child flag independently agrees")
    increments, residuals, zero_gap_failures = [], [], []
    for ordinal, (row, predicted) in enumerate(zip(exact_model["guards"],report["guards"])):
        check()
        need((row["context"],row["node"],row["name"]) ==
             (predicted["context"],predicted["node"],predicted["name"]),
             "same complete guarded row order")
        old = cell.rational(row["original_raw_gap"])
        full_gap = cell.rational(predicted["menu"][0]["raw_gap"])
        increment = full_gap-old
        residual = full_gap-cell.rational(row["predicted_threshold"])
        increments.append(cell.pair(increment)); residuals.append(cell.pair(residual))
        if old == 0 and residual < 0:
            zero_gap_failures.append(ordinal)
    need(increments == candidate["guard_changes_exact"]
         and residuals == candidate["guard_residuals_exact"]
         and zero_gap_failures == candidate["zero_anchor_gap_failure_ordinals"],
         "all original-unit cell residuals agree after cleanup")
    report.update(child_same_exact_guard_and_quality_checks=True,
        upper_F64_rhs=upper_values,upper_F64_required=cell.pair(upper_required),
        upper_F64_zero_reference=cell.pair(zero_reference),
        upper_F64_t_at_most_zero_reference=upper_required <= zero_reference,
        zero_anchor_gap_failure_ordinals=zero_gap_failures,
        zero_anchor_gap_negative_direction_has_no_positive_radial_repair=True,
        no_radial_repair_attempted=True,
        model_build_dot_product_terms=245*len(exact_model["guards"])+9,
        direction_check_dot_product_terms=4608+48*len(exact_model["guards"]),
        additional_predicted_lambda_products=288+3*len(exact_model["guards"]),
        child_weak_dual_not_recomputed=True,
        K_gradient_and_Gram_not_independently_reproved=True,
        original_actual_filter_is_unchanged=True)
    return report


def actual_cells(label, cohort, anchors, check, need):
    """Report all real F32 cell inequalities separately from the original gates."""
    need(label in dict(cell.LAMBDAS) and len(cohort) == len(anchors) == 8,
         "one of the three complete current endpoint cohorts")
    records = []
    for context,(tree,anchor) in enumerate(zip(cohort,anchors)):
        nodes = [tree["root_node"]]+[branch["node"] for branch in tree["branches"]]
        need(len(nodes) == len(anchor["nodes"]) == 9,"nine actual physical actors")
        for local,(before,after) in enumerate(zip(anchor["nodes"],nodes)):
            check()
            common = dict(context=context,node=local,
                          anchor_raw_f32_hex=before["policy_f32_hex"],
                          candidate_raw_f32_hex=after["policy_f32_hex"],
                          actual_legal_actions=after["legal_actions"])
            if list(after["legal_actions"]) != [0,1,2,3,4]:
                records.append(dict(common,available=False,exact_cell_pass=False,
                                    reason="actual legal menu differs; original assessment still retained"))
                continue
            try:
                certificate = cell.actual_cell_certificate(before["policy_f32_hex"],after["policy_f32_hex"])
            except ValueError as error:
                records.append(dict(common,available=False,exact_cell_pass=False,
                                    reason=str(error),original_scientific_failure_not_inferred=True))
                continue
            need(certificate["reference"]["counts"] == before["integer_counts"]
                 and certificate["candidate"]["counts"] == after["integer_counts"],
                 "exact F32 cell law agrees with both actual original Hamilton counts")
            records.append(dict(common,available=True,exact_cell_pass=certificate["exact_cell_pass"],
                                counts_equal=certificate["counts_equal"],certificate=certificate))
    need(len(records) == 72,"all endpoint physical cells retained")
    return dict(schema="actual-F32-routing-cell-report.v1",label=label,nodes=records,
                all_nodes_available=all(row["available"] for row in records),
                all_exact_cells_pass=all(row["exact_cell_pass"] for row in records),
                same_counts=all(row.get("counts_equal",False) for row in records),
                continuous_affine_signs_not_substituted_for_integer_thresholds=True,
                original_quality_filter_not_changed_or_vetoed=True)


