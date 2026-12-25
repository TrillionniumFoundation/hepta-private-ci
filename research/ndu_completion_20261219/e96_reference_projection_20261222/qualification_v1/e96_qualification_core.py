"""Synthetic finite checks for E96 cores; no Torch, model, or real inputs."""
import copy
from fractions import Fraction as F
from e96_arithmetic import Arithmetic, CAPS, need, record
from e96_cost import CostExpansion
from e96_projection import Aggregate, admit_old

SEED, Q = 7103, 1 << 52


def arithmetic_cases(h):
    def good(name, function):
        def run():
            ar = h.arithmetic()
            function(ar)
            return ar.report()
        h.case(name,run)
    def bad(name, function, expected):
        h.case(name,lambda:function(h.arithmetic()),expected)
    good("A01_half_dyadic",lambda a:need(a.dword((0.5).hex()) == (1,1),"half"))
    good("A02_negative_zero_rational",lambda a:need(a.dword((-0.0).hex()) == (0,0),"zero"))
    good("A03_subnormal",lambda a:need(a.dfloating(float.fromhex("0x0.0000000000001p-1022")) == (1,1074),"subnormal"))
    def operations(a):
        x,y = a.dfloating(0.125),a.dfloating(-0.25)
        need(a.to_fraction(a.dadd(x,y)) == F(-1,8)
             and a.to_fraction(a.dsub(x,y)) == F(3,8)
             and a.to_fraction(a.dmul(x,y)) == F(-1,32),"dyadic_operations")
    good("A04_exact_operations",operations)
    good("A05_reduced_fraction",lambda a:need(a.parse(record(F(3,7))) == F(3,7),"reduced"))
    bad("A06_reducible_record",lambda a:a.parse(dict(numerator_hex="0x2",denominator_hex="0x4")),"fraction_reduced")
    bad("A07_noncanonical_integer",lambda a:a.parse(dict(numerator_hex="0x01",denominator_hex="0x2")),"fraction_input_bits")
    bad("A08_returned_fraction_overflow",lambda a:a.fraction(F(1 << 16384)),"fraction_bit_cap")
    bad("A09_derived_denominator_overflow",lambda a:a.add(F(1,1 << 16383),F(1,3)),"fraction_bit_cap")
    bad("A10_product_bits",lambda a:a.dmul((1 << 8192,0),(1 << 8192,0)),"dyadic_product_cap")
    bad("A11_product_exponent",lambda a:a.dmul((1,8192),(1,8192)),"dyadic_product_cap")
    bad("A12_shift_bits",lambda a:a.dadd((1 << 8191,0),(1,8193)),"dyadic_shift_cap")
    bad("A13_nan_float",lambda a:a.dfloating(float("nan")),"dyadic_finite_float")
    bad("A14_inf_word",lambda a:a.dword("inf"),"canonical_finite_word")
    bad("A15_unknown_counter",lambda a:a.bump("unknown"),"arithmetic_cap:unknown")
    def cap(a):
        h.seed_counter(a,"dyadic_inputs",CAPS["dyadic_inputs"])
        a.dfloating(0.0)
    bad("A16_synthetic_counter_boundary",cap,"arithmetic_cap:dyadic_inputs")
    bad("A17_bool_dyadic",lambda a:a.dyadic(True,0),"dyadic_arguments")
    bad("A18_negative_exponent",lambda a:a.dyadic(1,-1),"dyadic_arguments")
    bad("A19_input_fraction_bits",lambda a:a.parse(record(F(1 << 16384))),"fraction_input_bits")
    bad("A20_noncanonical_float",lambda a:a.dword("0x1p+0"),"canonical_finite_word")


def cost_fixture(thirds=False, saturated=False):
    probabilities = [float(2/3),float(1/3),0.0] if thirds else [0.5,0.5,0.0]
    exact = [F.from_float(v) for v in probabilities]
    pi, rounded = exact[1]/sum(exact), float(exact[1]/sum(exact))
    saved = dict(schema="hepta.hard-mac.saved-cost-vector.v1",seed=SEED,complete=True,rows=512,
        cost_reference="saved dyadic anchored two-action sigmoid reference",
        model_roles=dict(alpha_image_hex=[[(0.0).hex(),(1.0).hex(),(0.0).hex()] for _ in range(64)],
                         scale_image_hex=[(1.0).hex()]*64),
        cost_gradient=[record(F(0)) for _ in range(64)])
    weight = [[0.0]*32 for _ in range(64)]
    weight[0][0] = 1.0
    row = dict(input_index=0,identifier=700,p0_counts=[Q]+[0]*9,
        actor0_counts=[[0,0,Q] for _ in range(10)],
        actor2_probability_hex=[[v.hex() for v in probabilities] for _ in range(10)],
        image_i_hex=[[(0.5).hex()]*64 for _ in range(10)])
    anchors = [dict(seed=SEED,input_index=0,identifier=700,prefix=i,
        saved_probability_hex=[v.hex() for v in probabilities],normalized_pi=record(pi),
        anchor_hex=rounded.hex(),signed_anchor_error=record(F.from_float(rounded)-pi)) for i in range(10)]
    hidden = [[0.0]*32 for _ in range(10)]
    if saturated:
        for values in hidden:
            values[0],values[1] = 1.0,-1.0
    return saved,weight,row,hidden,anchors,rounded


def cost_cases(h):
    def positive(thirds,saturated):
        saved,w,row,hidden,anchors,rounded = cost_fixture(thirds,saturated)
        ar = h.arithmetic()
        aggregate = CostExpansion(SEED,saved,w,ar)
        aggregate.add(row,hidden,anchors)
        expected = F.from_float(rounded)*(1-F.from_float(rounded))/4
        need(ar.to_fraction(aggregate.old[0]) == expected
             and ar.to_fraction(aggregate.cross[0][2]) == expected,"exact_one_row_cost")
        if saturated:
            need(aggregate.cross[0][0] == aggregate.cross[0][1] == (0,0),"saturated_hidden_derivative_zero")
        need(ar.counts["dyadic_operations"] == 44190 and ar.counts["dyadic_inputs"] == 970,
             "exact_one_row_cost_registration")
        return dict(rows=aggregate.rows,anchors=aggregate.anchors,expected=record(expected),arithmetic=ar.report())
    h.case("C01_saturated_hidden",lambda:positive(False,True))
    h.case("C02_nontrivial_normalized_anchor",lambda:positive(True,False))
    def changed(kind):
        saved,w,row,hidden,anchors,_ = cost_fixture()
        if kind == "anchor":
            anchors[0]["anchor_hex"] = (0.25).hex()
        elif kind == "prefix":
            anchors[0]["prefix"] = 1
        elif kind == "hidden":
            hidden[0][0] = 2.0
        elif kind == "scale":
            saved["model_roles"]["scale_image_hex"][0] = (0.0).hex()
        aggregate = CostExpansion(SEED,saved,w,h.arithmetic())
        if kind == "finish":
            return aggregate.finish()
        return aggregate.add(row,hidden,anchors)
    for name,kind,error in (
        ("C03_changed_anchor","anchor","original_saved_anchor_binding"),
        ("C04_wrong_prefix","prefix","original_saved_anchor_binding"),
        ("C05_hidden_out_of_range","hidden","actual_hidden_tanh_range"),
        ("C06_wrong_scale","scale","fixed_scale_floor"),
        ("C07_incomplete_cost","finish","all_5120_E96_cost_contexts")):
        h.case(name,lambda kind=kind:changed(kind),error)


def old_fixture():
    def vector(first=0):
        return [record(F(first))] + [record(F(0)) for _ in range(63)]
    gradients, cost_vector = [vector(1),vector(),vector()],vector(1)
    bias = [(0.0).hex()]*64
    weak = dict(schema="hepta.hard-mac.direction-certificate.v1",seed=SEED,
        original_bias_hex=bias.copy(),gradients=copy.deepcopy(gradients),cost_gradient=copy.deepcopy(cost_vector),
        LP=dict(complete=True,profile="weak_quality_pixel_cost",margins=[record(F(0))]*3,
            radius=record(F(1,16)),primal=vector(),dual=[record(F(0)),record(F(0)),record(F(1))],
            certificate=dict(optimal_value=record(F(0)),dual_upper=record(F(0)))))
    cost = dict(seed=SEED,original_bias_hex=bias.copy(),gradients=copy.deepcopy(gradients),
                cost_gradient=copy.deepcopy(cost_vector))
    proposal = dict(schema="hepta.root-law-bias.proposal.v1",seed=SEED,risk_parameter=5,rows=512,
        original_bias_hex=bias.copy(),
        gradients={k:copy.deepcopy(v) for k,v in zip(
            ("root_net_CE","mean_quality","minus_mean_pixel_error"),gradients)},
        mean_reference_moments=dict(moment=record(F(1)),quality=record(F(0)),pixel_error=record(F(0))),
        moment_derivative_sums=dict(moment=vector(-2560),quality=vector(),pixel_error=vector()))
    return weak,cost,proposal


def projection_cases(h):
    def positive():
        ar = h.arithmetic()
        old = admit_old(SEED,*old_fixture(),ar)
        aggregate = Aggregate(ar)
        values = dict(moment=1.0,quality=0.0,pixel_error=0.0)
        gradients = {k:[0.0]*96 for k in values}
        gradients["moment"][0],gradients["moment"][64] = -5.0,-10.0
        for i in range(512):
            h.checkpoint()
            aggregate.add(i,values,gradients)
        new_cost = (F(1),)+(F(0),)*31
        proof = dict(schema="hepta.e96.anchored-cost-extension.v1",seed=SEED,completed=True,
            old_slice_exact=True,rows=512,prefixes=5120,
            new_cost_gradient=[record(v) for v in new_cost],
            old_cost_gradient=old_fixture()[1]["cost_gradient"])
        result = aggregate.finish(old,new_cost,proof)
        need(result["new_projection_L1"] == record(F(1))
             and result["new_rows"][0][0] == record(F(2))
             and result["new_rows"][3][0] == record(F(-1))
             and result["saved_dual_annihilates_new_block"] is False
             and result["all_old_optimal_duals_tested"] is False
             and result["positive_reference_gain_proved"] is False
             and all(v == record(F(0)) for v in result["projection_identity_residuals"]),
             "same_root_formula_and_cost_dual_sign")
        need(ar.counts["fraction_checks"] == 301169,"fixed_synthetic_aggregation_count")
        return dict(exact_norm=result["new_projection_L1"],arithmetic=ar.report(),
                    synthetic_rows=512,real_models=0)
    h.case("P01_same_root_aggregation_and_MAC_sign",positive)
    def changed(kind):
        weak,cost,proposal = old_fixture()
        if kind == "dual":
            weak["LP"]["dual"][0] = record(F(-1))
        elif kind == "gradient":
            proposal["gradients"]["root_net_CE"][0] = record(F(2))
        elif kind == "bias":
            cost["original_bias_hex"][0] = (1.0).hex()
        elif kind == "value":
            weak["LP"]["certificate"]["optimal_value"] = record(F(1))
        ar = h.arithmetic()
        old = admit_old(SEED,weak,cost,proposal,ar)
        return Aggregate(ar).finish(old,(F(0),)*32,{})
    for name,kind,error in (
        ("P02_negative_old_dual","dual","old_primal_dual_domains"),
        ("P03_old_gradient_mismatch","gradient","same_saved_three_reference_rows"),
        ("P04_old_bias_mismatch","bias","same_original_bias_and_three_rows"),
        ("P05_old_dual_gap","value","old_exact_optimality_same_value"),
        ("P06_incomplete_root_aggregation","finish","complete_E96_aggregation")):
        h.case(name,lambda kind=kind:changed(kind),error)


def run(h):
    arithmetic_cases(h)
    cost_cases(h)
    projection_cases(h)
