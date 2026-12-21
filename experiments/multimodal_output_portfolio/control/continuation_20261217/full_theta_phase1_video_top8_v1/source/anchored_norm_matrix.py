"""Finite video-only null-ray family. No model/codec/solver calls in this file.

The 16 input views come from the charged current full93 quality forward.
Exact real affine nullity never certifies machine F32 feedback invariance.
"""
import hashlib
import math
import struct
from fractions import Fraction as F
import torch
import neural_media_model as media
import joint_ndu_bundle as joint
import anchored_radius as radius_core

P, ROWS, VIDEO_ROWS = 827123, 48, 12288
GEOMETRY = {"kind": "sum_largest_absolute", "dimension": 48, "k": 8,
            "old_L1_subset": True, "disjoint_basis_required": True,
            "original_radius_multiplier": 1}
W0, B0 = 618227, 814835
FIRST_VIDEO = (58, 67)
MODALITY_NAMES = ("text", "image", "audio", "video")
LAW_ORDER = ("continuous_q", "fine64_q", "legacy_hamilton16")
PROTECTED_NAMES = radius_core.PROTECTED_NAMES
PROTECTED_RANGES = radius_core.PROTECTED_RANGES
ALGORITHM_FROZEN_NAMES = tuple(n for n, _ in media.SHAPES if n not in ("head3_w","head3_b"))
RATIONAL_TERM_CAP, RATIONAL_BIT_CAP = 200000, 32768
SHIFT_MENU = tuple(range(33))
PROPOSAL_ORIGIN = "acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6"
FILTER_REFERENCE = "129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(value):
    value = F(value)
    return [str(value.numerator),str(value.denominator)]


def hexes(values):
    values = list(values)
    need(all(math.isfinite(v) for v in values),"complete finite F64 words")
    return struct.pack("<"+str(len(values))+"d",*values).hex()


def finite(value, shape, label):
    joint.finite(value,torch.float64,shape,label)


def validate_layout(layout):
    radius_core.validate_protected_layout(layout)
    records = {r["name"]:r for r in layout["layout"]}
    need(records["head3_w"]["offset"] == 4*W0 and records["head3_w"]["bytes"] == 4*VIDEO_ROWS*16
         and records["head3_b"]["offset"] == 4*B0 and records["head3_b"]["bytes"] == 4*VIDEO_ROWS,
         "exact shared video layout")
    need(len(ALGORITHM_FROZEN_NAMES) == 14,"four scientific protected plus ten additional frozen blocks")


validate_protected_layout = radius_core.validate_protected_layout


def remaining_radius(receipt, original_raw, anchor_raw, layout, round_identity):
    """Consume the existing exact endpoint receipt; do not infer from a bool."""
    validate_protected_layout(layout)
    need(type(original_raw) is type(anchor_raw) is bytes
         and len(original_raw) == len(anchor_raw) == 4 * P, "both complete F32 checkpoints")
    original_sha = hashlib.sha256(original_raw).hexdigest()
    anchor_sha = hashlib.sha256(anchor_raw).hexdigest()
    need(original_sha == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
         == round_identity["original_theta0_sha256"]
         and anchor_sha == round_identity["anchor_checkpoint_sha256"],
         "actual current checkpoint and unchanged original total-radius origin")
    need(receipt["schema"] == "cold-verified-proposal-origin-norm.v1"
         and receipt["proposal_origin_is_retained_reference"] is False
         and round_identity["filter_reference_checkpoint_sha256"] == FILTER_REFERENCE
         and anchor_sha == PROPOSAL_ORIGIN
         and receipt["original_theta0_sha256"] == original_sha
         and receipt["anchor_checkpoint_sha256"] == anchor_sha
         and receipt["source_index"] == round_identity["source_index"]
         and receipt["source_label"] == round_identity["source_label"]
         and receipt["verified_parameter_words"] == P
         and receipt["protected_words_checked"] == 291920
         and receipt["protected_parameter_blocks_byte_identical"] is True
         and receipt["candidate_generation_RNE_independently_recomputed"] is False,
         "cold proposal-origin norm, never a retained-reference claim")
    squared = radius_core.frac(receipt["actual_L2_squared"])
    need(0 <= squared <= F(1, 64)
         and receipt["actual_L2_at_most_one_eighth"] is True, "exact received anchor norm within original radius")
    protected = []
    for left, right, name in PROTECTED_RANGES:
        before, current = original_raw[4*left:4*right], anchor_raw[4*left:4*right]
        need(before == current, "protected anchor bytes equal theta0, including signed zero")
        protected.append({"name": name, "offset_words": left, "parameter_words": right-left,
                          "sha256": hashlib.sha256(current).hexdigest(), "bitwise_equal": True})
    numerator = squared.numerator << 20
    denominator = squared.denominator
    lower = math.isqrt(numerator // denominator)
    n = lower if lower * lower * denominator == numerator else lower + 1
    need(type(n) is int and 0 <= n <= 128
         and n*n*denominator >= numerator
         and (n == 0 or (n-1)*(n-1)*denominator < numerator), "exact least dyadic norm upper bound")
    record = {
        "schema": "sparse-video-proposal-origin-radius.v1",
        "proposal_origin_is_retained_reference": False,
        "filter_reference_checkpoint_sha256": FILTER_REFERENCE,
        "round_context_sha256": round_identity["round_context_sha256"],
        "norm_receipt": receipt,
        "baseline_sha256": original_sha, "anchor_sha256": anchor_sha,
        "received_exact_edit_l2_squared": pair(squared),
        "ceil_1024_times_norm": n, "anchor_norm_upper": [str(n), "1024"],
        "nominal_combined_radius": ["127", "1024"],
        "remaining_radius_numerator": 127-n,
        "positive_nominal_radius": n < 127,
        "actual_final_radius_gate": ["1", "8"],
        "F64_component_error_allowance": ["1", str(1 << 40)],
        "final_F32_component_error_allowance": ["1", str(1 << 23)],
        "unused_nominal_total_radius_margin": ["1", "1024"],
        "triangle_margin_does_not_replace_actual_endpoint_norm_check": True,
        "protected_blocks": protected,
        "source_is_prior_exact_receipt_not_a_new_norm_reconstruction": True,
        "no_positive_allowance_does_not_prove_original_infeasibility": True,
    }
    return max(0, 127-n), record

class ExactWork:
    def __init__(self, check):
        self.check, self.products_or_divisions, self.norm_evaluations = check, 0, 0

    def bounded(self, value):
        need(isinstance(value,F) and max(abs(value.numerator).bit_length(),value.denominator.bit_length())
             <= RATIONAL_BIT_CAP,"finite exact arithmetic bit budget")
        return value

    def multiply(self, a, b):
        self.products_or_divisions += 1
        need(self.products_or_divisions <= RATIONAL_TERM_CAP,"finite exact term budget")
        return self.bounded(a*b)

    def divide(self, a, b):
        self.products_or_divisions += 1
        need(b != 0 and self.products_or_divisions <= RATIONAL_TERM_CAP,"bounded exact division")
        return self.bounded(a/b)

    def dot(self, a, b):
        need(len(a) == len(b),"exact dot dimensions")
        total = F(0)
        for x,y in zip(a,b):
            total = self.bounded(total+self.multiply(x,y))
        return total

    def norm(self, values):
        self.norm_evaluations += 1
        return self.dot(values,values)


class FirstViewCapture:
    """Only read the charged bundle; no additional forward."""
    def __init__(self, check):
        self.check, self.contexts = check, []

    def capture(self, bundle, anchor):
        self.check()
        c = len(self.contexts)
        need(c < 8 and bundle.context == anchor["context"] == c
             and bundle.purpose == "quality" and bundle.vjp_calls == 0
             and bundle.seed_sha256 == anchor["seed_sha"] == PROPOSAL_ORIGIN,
             "current full93 graph before its six native VJPs")
        need(bundle.report["extra_reference_model_forwards"] == 0
             and bundle.report["canonical_actor_and_state_tensor_reuse"] is True,"same shared graph")
        rows = []
        for index in FIRST_VIDEO:
            x,_ = bundle.trace["linear"][("head:"+str(index),"head3")]
            joint.finite(x,torch.float32,(16,),"actual first-video private input")
            raw = joint.words(x)
            name = f"quality/context_{c:02d}/linear/head_{index}_head3_input.f32le"
            records = [r for r in bundle.report["forward_blobs"] if r["name"] == name]
            need(len(records) == 1 and records[0]["sha256"] == sha(raw)
                 and records[0]["bytes"] == 64 and records[0]["shape"] == [16]
                 and records[0]["dtype"] == "torch.float32","named actual input, not pre-innovation state")
            need(all(math.isfinite(v) and abs(v) <= 1 for v in struct.unpack("<16f",raw)),"bounded F32 view")
            rows.append({"payload_index":index,"private_f32_hex":raw.hex(),
                         "forward_segment":records[0],"augmented_bias":["1","1"]})
        self.contexts.append({"context":c,"video_id":anchor["video_id"],
            "proposal_origin_sha256":PROPOSAL_ORIGIN,"archive_pin":dict(anchor["archive_pin"]),
            "first_video_inputs":rows,"current_h0_sha256":sha(joint.words(bundle.trace["h0"])),
            "old_h1_or_private_last_views_reused":False})

    def matrix(self):
        need(len(self.contexts) == 8,"all sixteen current views")
        values = []
        for c,item in enumerate(self.contexts):
            need(item["context"] == c,"complete context order")
            for row in item["first_video_inputs"]:
                values.append([F.from_float(v) for v in struct.unpack("<16f",bytes.fromhex(row["private_f32_hex"]))]+[F(1)])
        need(len(values) == 16 and all(len(row) == 17 for row in values),"fixed 16x17 exact matrix")
        return values


def canonical_null(matrix, work):
    need(len(matrix) == 16 and all(len(row) == 17 for row in matrix),"16x17 input")
    a, pivots = [list(row) for row in matrix], []
    for column in range(17):
        work.check()
        rank = len(pivots)
        if rank == 16:
            break
        found = next((i for i in range(rank,16) if a[i][column] != 0),None)
        if found is None:
            continue
        a[rank],a[found] = a[found],a[rank]
        pivot = a[rank][column]
        a[rank] = [work.divide(v,pivot) for v in a[rank]]
        for i in range(16):
            if i == rank or a[i][column] == 0:
                continue
            factor = a[i][column]
            a[i] = [work.bounded(v-work.multiply(factor,w)) for v,w in zip(a[i],a[rank])]
        pivots.append(column)
    free = [j for j in range(17) if j not in pivots]
    need(free and 1 <= len(pivots) <= 16,"bias column nonzero; rectangular nullspace")
    chosen, vector = free[0], [F(0)]*17
    vector[chosen] = F(1)
    for i,pivot in enumerate(pivots):
        vector[pivot] = -a[i][chosen]
    magnitude = max(map(abs,vector))
    need(magnitude > 0,"nonzero exact null vector")
    vector = [work.divide(v,magnitude) for v in vector]
    if next(v for v in vector if v != 0) < 0:
        vector = [-v for v in vector]
    exact_residual = [work.dot(row,vector) for row in matrix]
    need(exact_residual == [F(0)]*16,"complete exact null witness")
    represented = [float(v) for v in vector]
    need(all(math.isfinite(v) and abs(v) <= 1 for v in represented)
         and max(map(abs,represented)) == 1,"bounded represented null ray")
    for real,machine in zip(vector,represented):
        neighbors = (math.nextafter(machine,-math.inf),machine,math.nextafter(machine,math.inf))
        distances = [abs(F.from_float(x)-real) for x in neighbors]
        need(distances[1] == min(distances),"nearest F64 null coefficient")
        if distances[0] == distances[1] or distances[2] == distances[1]:
            need(struct.unpack("<Q",struct.pack("<d",machine))[0] & 1 == 0,"ties-to-even F64")
    rounded = [F.from_float(v) for v in represented]
    residual = [work.dot(row,rounded) for row in matrix]
    return represented,{"schema":"first-video-exact-affine-null-witness.v1",
        "rank":len(pivots),"nullity":17-len(pivots),"pivot_columns":pivots,
        "free_columns":free,"chosen_free_column":chosen,"first_nonzero_sign_positive":True,
        "exact_matrix":[[pair(x) for x in row] for row in matrix],"exact_vector":[pair(v) for v in vector],
        "represented_f64_hex":hexes(represented),"exact_null_residual":[pair(v) for v in exact_residual],
        "represented_null_residual":[pair(v) for v in residual],
        "nonzero_exact_to_zero_F64_indices":[i for i,(x,y) in enumerate(zip(vector,represented)) if x and y == 0],
        "only_real_affine_nullity_proved":True,"F32_feedback_invariance_claimed":False}


def row_indices(pixel):
    need(type(pixel) is int and 0 <= pixel < VIDEO_ROWS,"video output row")
    return [W0+16*pixel+j for j in range(16)]+[B0+pixel]


def gradient_vector(record, read_gradient):
    need(record["dtype"] == "f64le" and record["parameter_words"] == P
         and record["file"]["bytes"] == 8*P,"complete fresh native row")
    raw = read_gradient(record["file"])
    need(type(raw) is bytes and len(raw) == 8*P and sha(raw) == record["file"]["sha256"],
         "complete native identity before sparse selection")
    result = torch.frombuffer(bytearray(raw),dtype=torch.float64)
    finite(result,(P,),"complete finite native F64 row")
    return result


def scored_rows(theta, records, read_gradient, null64, check):
    need(records[16]["context"] == records[17]["context"] == 2
         and records[16]["modality"] == records[17]["modality"] == 3
         and records[16]["family"] == "continuous_q" and records[17]["family"] == "legacy_fixed_cell",
         "fixed c2/video two-family training score")
    slopes = []
    for ordinal in (16,17):
        check()
        g = gradient_vector(records[ordinal],read_gradient)
        values = torch.zeros(VIDEO_ROWS,dtype=torch.float64)
        w = g[W0:B0].reshape(VIDEO_ROWS,16)
        for j in range(17):
            product = (w[:,j] if j < 16 else g[B0:])*null64[j]
            values.add_(product)
        finite(values,(VIDEO_ROWS,),"fixed complete target row slopes")
        slopes.append(values.tolist())
        del g,w,product,values
    candidates,blocked = [],[]
    for pixel in range(VIDEO_ROWS):
        if any(null64[j] != 0 and abs(theta[k]) == 4 for j,k in enumerate(row_indices(pixel))):
            blocked.append(pixel)
            continue
        candidates.append((max(abs(slopes[0][pixel]),abs(slopes[1][pixel])),pixel))
    need(len(candidates) >= 48,"FEWER_THAN_48_SYMMETRIC_HEADROOM_ROWS")
    candidates.sort(key=lambda item:(-item[0],item[1]))
    selected = [pixel for _,pixel in candidates[:48]]
    return selected,{"schema":"fixed-video-row-selection.v1","target_context":2,"modality":3,
        "modality_name":"video","score_rule":"max(abs(Gc dot z64),abs(Glegacy_media dot z64)); descending then pixel ascending",
        "candidate_rows":VIDEO_ROWS,"selected_rows":selected,"blocked_symmetric_box_rows":blocked,
        "all_target_slopes_f64_hex":[hexes(v) for v in slopes],
        "ordered_selected_scores_f64_hex":hexes([score for score,_ in candidates[:48]]),
        "all_projected_target_scores_zero":all(score == 0 for score,_ in candidates),
        "score_F64_products":2*VIDEO_ROWS*17,"selection_precedes_all_new_actual_endpoints":True}


def bounded_column(pixel, theta, null64, rho_numerator, matrix, work):
    indices = row_indices(pixel)
    headroom = [min(F(1),F(4)-abs(F.from_float(theta[k]))) for k in indices]
    need(all(h >= 0 for h in headroom),"valid original box")
    radius2, rejected = F(rho_numerator*rho_numerator,1<<20), []
    for shift in SHIFT_MENU:
        work.check()
        actual = [math.ldexp(v,-shift) for v in null64]
        rational = [F.from_float(v) for v in actual]
        norm2 = work.norm(rational)
        box_ok = all(abs(v) <= h for v,h in zip(rational,headroom))
        if norm2 <= radius2 and box_ok:
            break
        rejected.append({"shift":shift,"norm_pass":norm2 <= radius2,"box_pass":box_ok})
    else:
        raise ValueError("NO_COLUMN_WITHIN_FIXED_33_SHIFT_MENU")
    need(any(v != 0 for v in actual),"nonzero sparse column")
    residual = [work.dot(row,rational) for row in matrix]
    return actual,{"row":None,"video_output_row":pixel,"indices":indices,"basis_shift":shift,
        "basis_f64_hex":hexes(actual),"headroom_exact":[pair(v) for v in headroom],
        "represented_basis_squared_norm":pair(norm2),"nominal_L2_radius":pair(F(rho_numerator,1024)),
        "box_bound_exact":True,"previous_shift_failures":rejected,"shift_menu":[0,32],
        "nonzero_null64_to_zero_scaled_indices":[j for j,(x,y) in enumerate(zip(null64,actual)) if x and y == 0],
        "represented_first_affine_residual":[pair(v) for v in residual],
        "F32_first_head_or_feedback_invariance_claimed":False,
        "column_scaling_uniform_not_coordinate_headroom_multiplication":True}


def fixed_norm_functional_contract(check, observe):
    cases = [
        ("zero",[0.0]*17,F(0)),("first_one",[1.0]+[0.0]*16,F(1)),
        ("last_negative_one",[0.0]*16+[-1.0],F(1)),
        ("two_halves",[0.5,-0.5]+[0.0]*15,F(1,2)),
        ("seventeen_quarters",[0.25]*17,F(17,16)),
        ("alternating",[(-1.0 if i%2 else 1.0)*2**-10 for i in range(17)],F(17,1<<20)),
        ("least_subnormal",[float.fromhex("0x0.0000000000001p-1022")]+[0.0]*16,F(1,1<<2148)),
        ("maximum_finite",[float.fromhex("0x1.fffffffffffffp+1023")]+[0.0]*16,
             F(((1<<53)-1)**2*(1<<1942)))]
    work,rows = ExactWork(check),[]
    for label,values,expected in cases:
        with observe.phase("norm","fixture:"+label):
            check()
            found = work.norm([F.from_float(v) for v in values])
            need(found == expected,"exact sparse norm fixture")
            rows.append({"name":label,"f64_hex":hexes(values),"exact_squared_norm":pair(found),"pass":True})
    need(work.products_or_divisions == 136,"eight by seventeen exact squares")
    return {"schema":"fixed-eight-sparse-F64-norm-fixtures.v1","cases":rows,
            "rational_square_terms":136,"model_or_solver_calls":0}


def build_coefficients(theta_raw, gradient_records, read_gradient, check, progress,
                       observe, rho_numerator, first_views):
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127,"positive original-ball allowance")
    need(len(theta_raw) == 4*P and sha(theta_raw) == PROPOSAL_ORIGIN,"full93 proposal origin only")
    need(len(gradient_records) == 48,"complete new 48-row quality bundle")
    for i,record in enumerate(gradient_records):
        need((record["ordinal"],record["context"],record["modality"],record["family"])
             == (i,i//6,1+(i%6)//2,("continuous_q","legacy_fixed_cell")[i%2]),"fixed original row order")
    theta = list(struct.unpack("<827123f",theta_raw))
    need(all(math.isfinite(v) and abs(v) <= 4 for v in theta),"finite boxed proposal parameters")
    work = ExactWork(check)
    matrix = first_views.matrix()
    null64,witness = canonical_null(matrix,work)
    selected,selection = scored_rows(theta,gradient_records,read_gradient,null64,check)
    columns,records = [],[]
    for ordinal,pixel in enumerate(selected):
        with observe.phase("basis_row",str(ordinal)):
            with observe.phase("norm","sparse:"+str(ordinal)):
                values,record = bounded_column(pixel,theta,null64,rho_numerator,matrix,work)
            record["row"] = ordinal
            record["score_native_rows_sha256"] = [gradient_records[i]["file"]["sha256"] for i in (16,17)]
            columns.append(values); records.append(record)
            progress.update(stage="sparse_null_video_basis",basis_row=ordinal,video_output_row=pixel)
    index = torch.tensor([row_indices(pixel) for pixel in selected],dtype=torch.int64)
    basis = torch.tensor(columns,dtype=torch.float64)
    finite(basis,(48,17),"48 actual sparse represented columns")
    unique = torch.zeros((48,48),dtype=torch.float64)
    selected_native_hex = []
    with observe.phase("gram","all_2304_new_sparse_contractions"):
        for i,source in enumerate(gradient_records):
            check()
            gradient = gradient_vector(source,read_gradient)
            small = gradient[index]
            finite(small,(48,17),"selected complete sparse operands")
            selected_native_hex.append(hexes(small.reshape(-1).tolist()))
            contraction = torch.zeros(48,dtype=torch.float64)
            for j in range(17):
                product = small[:,j]*basis[:,j]
                contraction.add_(product)
            finite(contraction,(48,),"17-term separate-mul-add contractions")
            unique[i].copy_(contraction)
            progress.update(stage="sparse_quality_contractions",completed_native_rows=i+1)
            del gradient,small,product,contraction
    need(work.products_or_divisions <= RATIONAL_TERM_CAP,"bounded exact basis construction")
    report = {"schema":"current-video-null-48-basis-and-matrix.v1",
        "proposal_origin_sha256":PROPOSAL_ORIGIN,"filter_reference_sha256":FILTER_REFERENCE,
        "modality_names":list(MODALITY_NAMES),"basis":records,"rows":48,"parameter_words":P,
        "first_views":first_views.contexts,"exact_nullspace":witness,"row_selection":selection,
        "unique_coefficient_matrix_f64_hex":hexes(unique.reshape(-1).tolist()),
        "selected_native_operands_f64_hex":selected_native_hex,
        "full_native_files_read":50,"full_native_bytes_read":50*8*P,
        "score_F64_products":417792,"new_Gram_entries":2304,"Gram_F64_products":39168,
        "full_native_VJP_rows_preserved":48,"reused_old_gradient_rows":0,
        "rational_products_or_divisions":work.products_or_divisions,
        "exact_norm_evaluations_including_rejected_shifts":work.norm_evaluations,
        "declared_rational_term_cap":RATIONAL_TERM_CAP,"support_words":816,
        "finite_float_matrix_is_not_hard_codec_derivative":True,"only_head3_rows_may_change":True,
        "coefficient_geometry":dict(GEOMETRY),
        "formal_real_nullspace_and_actual_F32_endpoint_are_distinct":True}
    return unique,records,report


def compose_direction(theta_raw, gradient_records, scales, coefficients, read_gradient,
                      check, progress, rho_numerator):
    need(sha(theta_raw) == PROPOSAL_ORIGIN and len(scales) == len(coefficients) == 48,
         "same sparse family and one coefficient vector")
    need(all(math.isfinite(v) for v in coefficients),"finite coefficient words")
    exact_coefficients = [F.from_float(v) for v in coefficients]
    ordered = sorted(map(abs,exact_coefficients),reverse=True)
    top8 = sum(ordered[:8],F(0))
    coefficient_norm2 = sum((v*v for v in exact_coefficients),F(0))
    need(top8 <= 1 and coefficient_norm2 <= 1,"represented exact top8 and Euclidean coefficient domain")
    direction,used,trace = torch.zeros(P,dtype=torch.float64),set(),[]
    for ordinal,(column,coefficient) in enumerate(zip(scales,coefficients)):
        check()
        need(column["row"] == ordinal and column["indices"] == row_indices(column["video_output_row"]),
             "same ordered sparse columns")
        values = struct.unpack("<17d",bytes.fromhex(column["basis_f64_hex"]))
        need(all(math.isfinite(v) for v in values) and not (used & set(column["indices"])),
             "finite disjoint video rows")
        used.update(column["indices"])
        product = torch.tensor(values,dtype=torch.float64)*coefficient
        finite(product,(17,),"sparse F64 coefficient product")
        direction[column["indices"]] = product
        trace.append({"column":ordinal,"video_output_row":column["video_output_row"],
                      "coefficient_f64_hex":hexes([coefficient]),"product_f64_hex":hexes(product.tolist())})
    finite(direction,(P,),"complete sparse F64 direction")
    norm2 = sum((F.from_float(float(direction[k]))**2 for k in sorted(used)),F(0))
    bound = F(rho_numerator,1024)+F(1,1<<40)
    need(norm2 <= bound*bound,"exact represented sparse direction norm with F64 allowance")
    need(len(used) == 816,"complete disjoint finite support")
    progress.update(stage="shared_F64_direction_complete",support_words=len(used))
    return direction,{"schema":"sparse-video-disjoint-direction.v1","order":list(range(48)),
        "trace":trace,"support_indices":sorted(used),"actual_represented_squared_norm":pair(norm2),
        "coefficient_geometry":dict(GEOMETRY),"exact_coefficient_top8":pair(top8),
        "exact_coefficient_l2_squared":pair(coefficient_norm2),"coefficient_square_terms":48,
        "actual_F64_radius_with_allowance":pair(bound),
        "separate_F64_multiply_then_assignment":True,"disjoint_support_no_overlap_addition":True,
        "complete_F32_endpoint_radius_still_required":True,"native_rows_reread_here":0}


def make_fresh_lp_input(unique, basis_report, anchor, floors, radius_record, provenance, check):
    need(tuple(unique.shape) == (48,48) and len(floors) == 8,"new fixed matrix/floor shapes")
    finite(unique,(48,48),"complete new sparse matrix")
    values,rows = unique.tolist(),[]
    for law in LAW_ORDER:
        saved = anchor["laws"][law]
        need(saved["available"] is True and len(saved["quality"]) == 32,"complete full93 exact law")
        for context in range(8):
            for mode in range(4):
                check()
                item = saved["quality"][4*context+mode]
                need((item["context"],item["modality"]) == (context,mode),"all96 current coordinates")
                q0,kappa = radius_core.frac(item["expected"]),radius_core.frac(floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= kappa <= 1 and radius_core.frac(item["floor"]) == kappa,
                     "unchanged original kappa")
                index = None if mode == 0 else 6*context+2*(mode-1)+int(law == "legacy_hamilton16")
                if mode == 0:
                    need(q0 == kappa == 1,"protected full-support text equality")
                deficit = kappa-q0
                upper = radius_core.upper_float(deficit)
                row_values = [F(0)]*48 if index is None else [F.from_float(v) for v in values[index]]
                magnitude = max(map(abs,row_values))
                support = max(magnitude,sum(map(abs,row_values),F(0))/8)
                zero = F.from_float(upper) <= -support
                rows.append({"ordinal":len(rows),"law":law,"context":context,"modality":mode,
                    "modality_name":MODALITY_NAMES[mode],"anchor_quality":pair(q0),"kappa":pair(kappa),
                    "signed_exact_target_deficit":pair(deficit),"represented_deficit_f64_hex":hexes([upper]),
                    "upward_representation_error":pair(F.from_float(upper)-deficit),
                    "unique_gradient_row":index,"row_coefficient_linf_exact":pair(magnitude),
                    "row_coefficient_top8_support_exact":pair(support),
                    "solver_zero_replacement":zero,"redundant_on_top8_ball_and_nonnegative_t":zero,
                    "fine_uses_continuous_proposal_only":law == "fine64_q","original_scientific_row_retained":True})
    need(len(rows) == 96 and len(basis_report["basis"]) == 48,"complete current model")
    compact = []
    for i,column in enumerate(basis_report["basis"]):
        need(column["row"] == i,"same 48-column order")
        compact.append({key:column[key] for key in (
            "row","video_output_row","indices","basis_shift","basis_f64_hex",
            "represented_basis_squared_norm","nominal_L2_radius","box_bound_exact",
            "column_scaling_uniform_not_coordinate_headroom_multiplication")})
    return {"schema":"fresh-video-top8-signed-kappa-LP-data.v1",
        "coefficient_geometry":dict(GEOMETRY),
        "round_context_sha256":radius_record["round_context_sha256"],
        "anchor_checkpoint_sha256":PROPOSAL_ORIGIN,"filter_reference_checkpoint_sha256":FILTER_REFERENCE,
        "original_theta0_sha256":radius_record["baseline_sha256"],
        "unique_A_f64_hex":hexes(unique.reshape(-1).tolist()),"basis":compact,
        "scientific_quality_rows":rows,"radius":radius_record,"provenance":provenance,
        "new_VJP_rows":48,"new_Gram_contractions":2304,"saved_old_A_or_old_VJP_reused":False,
        "current_anchor_is_shared_across_all_rows":True,"no_added_baseline_nonregression_rows":True,
        "actual_hard_quality_gradient_claimed":False,"old_empirical_reserve_reused":False,
        "proposal_origin_is_retained_reference":False}
