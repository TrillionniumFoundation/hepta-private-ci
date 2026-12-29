"""Fixed numerical menu. Importing this module does not execute any case."""
import math
from . import config as C


def close(actual, expected, atol, rtol):
    return math.isfinite(actual) and math.isfinite(expected) and abs(actual-expected) <= atol+rtol*abs(expected)


def matrix_close(actual, expected, atol, rtol):
    def flat(x):
        if isinstance(x,(tuple,list)):
            return [y for part in x for y in flat(part)]
        return [float(x)]
    aa, bb = flat(actual), flat(expected)
    return len(aa)==len(bb) and all(close(a,b,atol,rtol) for a,b in zip(aa,bb))


def build_profiles(e):
    """Analytic carry-seam construction; no search or candidate call."""
    e.take("fixture_builds")
    alpha, u, v = 51/160, 1/32, 7/8
    denominator = -math.expm1(-alpha)
    def curve(s):
        e.take("fixture_curve_evals")
        return -math.expm1(-alpha*s)/denominator, alpha*math.exp(-alpha*s)/denominator
    gu, gpu = curve(u)
    gs, gps = curve(u+v)
    price = 2*(1-gs)*gps
    dp = 2*gpu*(1-4*gu)
    cp = price-6*gu*gpu
    h1 = 1+.5*.4
    delta = (4*price-cp/h1)/(dp-cp/h1)
    if not .05 < delta < .95 or not 0 < price < 1:
        raise ArithmeticError("predeclared analytic seam fixture outside domain")
    rows = list(C.BASE_ROWS)+[("optimal_carry_seam",(1.,delta,.5,.4,0.,0.,price))]
    e.event("analytic_seam_fixture",{"u":u,"v":v,"s":u+v,"delta":delta,
                                   "price":price,"Dprime":dp,"Cprime":cp,"h1":h1})
    return rows


def profile_tests(e, envelope, rows):
    baseline = []
    for label, row in rows:
        e.case("baseline:"+label)
        result = envelope.evaluate(row,e)
        baseline.append(result)
        e.check(label+":status",result["solution"]["status"] in envelope.ACCEPTED_STATUSES,result["solution"]["status"])
        e.check(label+":finite_gradient",all(math.isfinite(g) for g in result["gradient"]),result["gradient"])
        e.check(label+":price_sensitivity_nonpositive",result["gradient"][6] <= 1e-12,result["gradient"][6])
        if label == "left_boundary":
            e.check(label+":left_optimum",result["solution"]["status"]=="observed_left_boundary" and result["solution"]["u"]==0,result["solution"]["u"])
        if label == "zero_cost":
            e.check(label+":interior_early",0 < result["solution"]["u"] < .25,result["solution"]["u"])
        if label == "optimal_carry_seam":
            e.check(label+":u",abs(result["solution"]["u"]-1/32)<=C.SEAM_LOCATION_TOLERANCE,result["solution"]["u"])
            e.check(label+":v",abs(result["solution"]["v"]-7/8)<=C.SEAM_LOCATION_TOLERANCE,result["solution"]["v"])
    for index,(label,row) in enumerate(rows):
        for coordinate,field in enumerate(C.FIELDS):
            e.case("profile_fd:"+label+":"+field)
            e.take("profile_fd_coordinates")
            forward = ((label=="zero_cost" and field=="service_cost")
                       or (label=="optimal_carry_seam" and field in ("utility_curvature","risk_weight")))
            multiples = (1,2) if forward else (-1,1)
            perturbed = []
            for multiple in multiples:
                e.take("profile_fd_perturbations")
                point = list(row)
                point[coordinate] += multiple*C.FD_STEP
                answer = envelope.solve_profile(point,e)
                perturbed.append(answer)
            if forward:
                fd = (-3*baseline[index]["value"]+4*perturbed[0]["value"]-perturbed[1]["value"])/(2*C.FD_STEP)
            else:
                fd = (perturbed[1]["value"]-perturbed[0]["value"])/(2*C.FD_STEP)
            expected = baseline[index]["gradient"][coordinate]
            observation = {"scheme":"forward_order2" if forward else "central",
                           "step":C.FD_STEP,"analytic":expected,"finite_difference":fd,
                           "difference":fd-expected,
                           "values":[q["value"] for q in perturbed],
                           "activities":[q["final_reduced"]["activity"] for q in perturbed]}
            e.event("profile_fd_observation",observation)
            e.check(label+":"+field+":reoptimized_value_fd",
                    close(fd,expected,C.FD_ATOL,C.FD_RTOL),observation)
            if label=="optimal_carry_seam" and field=="service_cost":
                e.check("seam:lower_price_carry",perturbed[0]["final_reduced"]["activity"]=="carry_binding",observation["activities"])
                e.check("seam:higher_price_interior",perturbed[1]["final_reduced"]["activity"]=="target_interior",observation["activities"])
    return baseline


def value_layer_tests(e, torch, layer, rows, baseline):
    e.case("torch_batch")
    leaf = torch.tensor([row for _,row in rows],dtype=torch.float64,requires_grad=True)
    viewed = leaf.t().contiguous().t()
    e.check("batch:noncontiguous_input",not viewed.is_contiguous(),list(viewed.stride()))
    values = layer.optimal_value(viewed,e)
    e.check("batch:shape",tuple(values.shape)==(5,),list(values.shape))
    cotangent = torch.tensor(C.BATCH_COTANGENT,dtype=torch.float64)
    e.take("autograd_calls")
    got = torch.autograd.grad((values*cotangent).sum(),leaf)[0]
    expected = [[c*g for g in b["gradient"]] for c,b in zip(C.BATCH_COTANGENT,baseline)]
    e.check("batch:values",matrix_close(values.detach().tolist(),[b["value"] for b in baseline],C.CHAIN_ATOL,C.CHAIN_RTOL),values.detach().tolist())
    e.check("batch:profile_vjp",matrix_close(got.tolist(),expected,C.CHAIN_ATOL,C.CHAIN_RTOL),{"actual":got.tolist(),"expected":expected})
    e.case("torch_scalar")
    point = torch.tensor(rows[1][1],dtype=torch.float64,requires_grad=True)
    value = layer.optimal_value(point,e)
    e.check("scalar:shape",value.ndim==0,list(value.shape))
    e.take("autograd_calls")
    got = torch.autograd.grad(C.SCALAR_COTANGENT*value,point)[0]
    expected = [C.SCALAR_COTANGENT*g for g in baseline[1]["gradient"]]
    e.check("scalar:value",close(float(value.detach()),baseline[1]["value"],C.CHAIN_ATOL,C.CHAIN_RTOL),float(value.detach()))
    e.check("scalar:profile_vjp",matrix_close(got.tolist(),expected,C.CHAIN_ATOL,C.CHAIN_RTOL),{"actual":got.tolist(),"expected":expected})


def encoder_constants():
    m0 = [[(j+1)/32,-(j+1)/64] for j in range(7)]
    m1 = [[(-1)**j/32,(j+2)/64] for j in range(7)]
    bias = [(j-3)/64 for j in range(7)]
    return m0,m1,bias


def encoder_profiles(theta):
    """Independent stdlib expression for the three-parameter linear fixture."""
    m0,m1,bias = encoder_constants()
    rows = []
    for x,base in zip(C.ENCODER_X,C.ENCODER_BASE):
        row = []
        for j in range(7):
            t0 = math.fsum(x[k]*m0[j][k] for k in range(2))
            t1 = math.fsum(x[k]*m1[j][k] for k in range(2))
            row.append(base[j]+C.ENCODER_SCALE*math.fsum((theta[0]*t0,theta[1]*t1,theta[2]*bias[j])))
        rows.append(row)
    return rows


def encoder_jacobian():
    m0,m1,bias = encoder_constants()
    return [[[C.ENCODER_SCALE*math.fsum(x[k]*m0[j][k] for k in range(2)),
              C.ENCODER_SCALE*math.fsum(x[k]*m1[j][k] for k in range(2)),
              C.ENCODER_SCALE*bias[j]] for j in range(7)] for x in C.ENCODER_X]


def encoder_test(e, torch, layer, envelope):
    e.case("encoder_chain_sensitivity_probe")
    m0,m1,bias = encoder_constants()
    theta = torch.tensor(C.ENCODER_THETA,dtype=torch.float64,requires_grad=True)
    x = torch.tensor(C.ENCODER_X,dtype=torch.float64)
    base = torch.tensor(C.ENCODER_BASE,dtype=torch.float64)
    weight = theta[0]*torch.tensor(m0,dtype=torch.float64)+theta[1]*torch.tensor(m1,dtype=torch.float64)
    bias_tensor = theta[2]*torch.tensor(bias,dtype=torch.float64)
    e.take("encoder_linear_forward")
    raw = torch.nn.functional.linear(x,weight,bias_tensor)
    def backward_arrival(gradient):
        e.take("encoder_backward")
        return gradient
    raw.register_hook(backward_arrival)
    predicted = base+C.ENCODER_SCALE*raw
    expected_profiles = encoder_profiles(C.ENCODER_THETA)
    e.check("encoder:stdlib_profile_map",matrix_close(predicted.detach().tolist(),expected_profiles,C.CHAIN_ATOL,C.CHAIN_RTOL),
            {"torch":predicted.detach().tolist(),"stdlib":expected_profiles})
    # Only this fixed-observation calibration loss is a training-like objective.
    # The value probe below is solely a derivative test, with zero optimizer steps.
    calibration = .5*((predicted-base)**2).sum()
    e.take("autograd_calls")
    calibration_gradient = torch.autograd.grad(calibration,theta,retain_graph=True)[0]
    jacobian = encoder_jacobian()
    expected_calibration = [math.fsum((expected_profiles[i][j]-C.ENCODER_BASE[i][j])*jacobian[i][j][k]
                           for i in range(3) for j in range(7)) for k in range(3)]
    e.check("encoder:fixed_observation_calibration_gradient",
            matrix_close(calibration_gradient.tolist(),expected_calibration,C.CHAIN_ATOL,C.CHAIN_RTOL),
            {"actual":calibration_gradient.tolist(),"expected":expected_calibration,"loss":float(calibration.detach())})
    before = len(e.state["envelopes"])
    values = layer.optimal_value(predicted,e)
    records = e.state["envelopes"][before:]
    if len(records)!=3:
        raise AssertionError("one envelope record per encoder profile")
    cotangent = torch.tensor(C.ENCODER_COTANGENT,dtype=torch.float64)
    probe = (values*cotangent).sum()
    e.take("autograd_calls")
    got = torch.autograd.grad(probe,theta)[0]
    expected = [math.fsum(C.ENCODER_COTANGENT[i]*records[i]["gradient"][j]*jacobian[i][j][k]
                         for i in range(3) for j in range(7)) for k in range(3)]
    e.check("encoder:shared_parameter_accumulation",matrix_close(got.tolist(),expected,C.CHAIN_ATOL,C.CHAIN_RTOL),
            {"actual":got.tolist(),"explicit_chain":expected})
    e.event("encoder_semantics",{"observed_environment_targets":C.ENCODER_BASE,
            "predicted_profiles":predicted.detach().tolist(),"calibration_loss":float(calibration.detach()),
            "value_probe":float(probe.detach()),"value_probe_is_training_objective":False,
            "optimizer_updates":0,"parameters":3,"linear_weight_MAC":42,"linear_bias_additions":21})
    for coordinate in range(3):
        e.case("encoder_fd:"+str(coordinate))
        e.take("encoder_fd_coordinates")
        values_pm = []
        for sign in (-1,1):
            e.take("encoder_fd_perturbations")
            point = list(C.ENCODER_THETA)
            point[coordinate] += sign*C.THETA_FD_STEP
            scores = []
            for row,weight in zip(encoder_profiles(point),C.ENCODER_COTANGENT):
                e.take("encoder_fd_profile_solves")
                scores.append(weight*envelope.solve_profile(row,e)["value"])
            values_pm.append(math.fsum(scores))
        fd = (values_pm[1]-values_pm[0])/(2*C.THETA_FD_STEP)
        observation = {"autograd":float(got[coordinate]),"finite_difference":fd,
                       "difference":fd-float(got[coordinate]),"values":values_pm,"step":C.THETA_FD_STEP}
        e.event("encoder_fd_observation",observation)
        e.check("encoder:theta:"+str(coordinate),close(fd,float(got[coordinate]),C.FD_ATOL,C.FD_RTOL),observation)
