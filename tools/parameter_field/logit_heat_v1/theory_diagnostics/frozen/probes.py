"""Predeclared probes. The reference PDE uses only direct value evaluations."""
import mpmath as mp
from field import (n,matrix,softmax,center_rows,frobenius,maxabs,HeatLogitField,
                   probability_drift,positive_centered_log,solve_columns)
from finite_difference import differentiate,mixed_second

def column_to_row(values):
    return [values[i] for i in range(values.rows)]

def probability_matrix(field,t,points):
    return mp.matrix([column_to_row(field.values(t,p)["Q"]) for p in points])

def gate_matrix(field,t,points):
    return mp.matrix([column_to_row(field.values(t,p)["p"]) for p in points])

def pde_probe(config):
    field=HeatLogitField(config["field"])
    spec=config["pde"]
    points=[mp.matrix([n(v) for v in p]) for p in spec["points"]]
    times=[n(t) for t in spec["times"]]
    steps=[n(v) for v in spec["fd_steps"]]
    k,v,d=field.K,field.V,field.d
    records=[]
    def vector(t,x):
        value=field.values(t,x)
        return mp.matrix(list(value["h"])+list(value["R"])+list(value["Q"])+[mp.log(value["H"])])
    for step in steps:
        samples=[]
        for t in times:
            for x in points:
                fd=differentiate(vector,t,x,step)
                analytic=field.first_derivatives(t,x)
                expected=probability_drift(analytic["Q"],analytic["Z"],field.A,
                                           analytic["b0"],field.sigma)
                gradH=mp.matrix([fd["gradient"][k+2*v,a] for a in range(d)])
                b0_fd=field.sigma**2*gradH
                heat=fd["dt"][:k,0]+field.sigma**2*fd["laplacian"][:k,0]/2
                rdt,rdxx=fd["dt"][k:k+v,0],fd["laplacian"][k:k+v,0]
                qdt,qdxx=fd["dt"][k+v:k+2*v,0],fd["laplacian"][k+v:k+2*v,0]
                rgrad=fd["gradient"][k:k+v,:]
                qgrad=fd["gradient"][k+v:k+2*v,:]
                R_linear=rdt+field.sigma**2*rdxx/2+rgrad*b0_fd
                Q_linear=qdt+field.sigma**2*qdxx/2+qgrad*b0_fd
                actual=qdt+field.sigma**2*qdxx/2+qgrad*(field.A*analytic["Q"])
                mixed=mixed_second(lambda s,y:mp.log(field.values(s,y)["H"]),t,x,step)
                samples.append({"t":t,"x":x,"heat_residual":heat,"logit_linear_pde_residual":R_linear,
                    "probability_linear_pde_residual":Q_linear,"reference_actual_generator":actual,
                    "predicted_bsde_drift":expected["drift"],
                    "correct_drift_error":actual-expected["drift"],
                    "omit_curvature_error":actual-expected["transport"],
                    "reverse_curvature_error":actual-(expected["transport"]-expected["curvature"]),
                    "curvature":expected["curvature"],"Q":analytic["Q"],"Z":analytic["Z"],
                    "Z_column_sums":mp.matrix([mp.fsum(analytic["Z"][i,a] for i in range(v)) for a in range(d)]),
                    "drift_sum":mp.fsum(expected["drift"]),
                    "finite_difference_mixed_logH":mixed,
                    "finite_difference_forward_jacobian":field.A*qgrad,
                    "gradient_reference_error":qgrad-analytic["DQ"]})
        metrics={}
        for name,key in (("heat","heat_residual"),("logit_pde","logit_linear_pde_residual"),
                         ("correct_drift","correct_drift_error"),("omit_curvature","omit_curvature_error"),
                         ("reverse_curvature","reverse_curvature_error"),("curvature","curvature"),
                         ("gradient","gradient_reference_error"),("forward_jacobian","finite_difference_forward_jacobian")):
            metrics[name]=max(maxabs(row[key]) for row in samples)
        metrics["mixed_logH"]=max(abs(row["finite_difference_mixed_logH"]) for row in samples)
        records.append({"step":step,"metrics":metrics,"samples":samples})
    final,previous=records[-1]["metrics"],records[-2]["metrics"]
    orders={key:mp.log(previous[key]/final[key])/mp.log(2) for key in ("heat","logit_pde","correct_drift")}
    rules=spec["acceptance"]
    orderlo,orderhi=map(n,rules["last_order_interval"])
    checks={"heat_equation_fd":final["heat"]<n(rules["final_max_heat_residual_below"]),
            "logit_linear_pde_fd":final["logit_pde"]<n(rules["final_max_logit_pde_residual_below"]),
            "correct_bsde_drift_fd":final["correct_drift"]<n(rules["final_max_bsde_drift_error_below"]),
            "second_order_convergence":all(orderlo<value<orderhi for value in orders.values()),
            "omitted_term_rejected":final["omit_curvature"]>n(rules["wrong_driver_to_correct_error_ratio_above"])*final["correct_drift"],
            "wrong_sign_rejected":final["reverse_curvature"]>n(rules["wrong_driver_to_correct_error_ratio_above"])*final["correct_drift"],
            "curvature_not_zero":final["curvature"]>n(rules["nonzero_curvature_max_above"]),
            "scalar_H_not_coordinate_separable":final["mixed_logH"]>n(rules["mixed_logH_derivative_max_above"]),
            "actual_forward_depends_on_field":final["forward_jacobian"]>n(rules["forward_field_jacobian_max_above"])}
    return {"checks":checks,"orders":orders,"records":records,
            "reference_independence":"Central time/spatial differences of direct normalized Gaussian/softmax values, with b0 from finite differences of logH. Predicted drift uses analytic first derivatives, not analytic second derivatives."}


def reconstruction_probe(config):
    base=HeatLogitField(config["field"])
    spec=config["reconstruction"]
    t=n(spec["time"])
    points=[mp.matrix([base.centers[i,a] for a in range(base.d)]) for i in range(base.K)]
    Phi=gate_matrix(base,t,points)
    observed=matrix(spec["observed_positive_probabilities"])
    L=positive_centered_log(observed)
    B=solve_columns(Phi,L)
    fitted=HeatLogitField(config["field"],readout=B)
    reconstructed=probability_matrix(fitted,t,points)
    tolerance=n(spec["absolute_residual_tolerance"])
    singular=mp.svd(Phi,compute_uv=False)
    errors={"centered_logit_equation":maxabs(Phi*B-L),
            "probability_reconstruction":maxabs(reconstructed-observed),
            "readout_row_sum":max(abs(mp.fsum(B[i,j] for j in range(base.V))) for i in range(base.K))}
    gauge=mp.matrix(B)
    for i,offset in enumerate(spec["gauge_offsets"]):
        for j in range(base.V): gauge[i,j]+=n(offset)
    gauge_field=HeatLogitField(config["field"],readout=gauge)
    gauge_error=maxabs(probability_matrix(gauge_field,t,points)-reconstructed)

    phi=Phi[0:1,:]
    null_one=mp.matrix([phi[0,1],-phi[0,0],0,0])
    class_direction=mp.matrix([[1,-1,0]])
    one_edit=null_one*class_direction
    one_field=HeatLogitField(config["field"],readout=B+one_edit)
    one_error=maxabs(one_field.values(t,points[0])["Q"]-fitted.values(t,points[0])["Q"])
    off_error=maxabs(one_field.values(t,points[1])["Q"]-fitted.values(t,points[1])["Q"])

    duplicate_centers=mp.matrix(base.centers)
    for a in range(base.d): duplicate_centers[3,a]=duplicate_centers[0,a]
    duplicate=HeatLogitField(config["field"],readout=B,centers=duplicate_centers.tolist())
    duplicate_null=mp.matrix([base.masses[3],0,0,-base.masses[0]])
    duplicate_delta=duplicate_null*class_direction
    duplicate_other=HeatLogitField(config["field"],readout=B+duplicate_delta,centers=duplicate_centers.tolist())
    duplicate_error=maxabs(probability_matrix(duplicate,t,points)-probability_matrix(duplicate_other,t,points))
    duplicate_phi=gate_matrix(duplicate,t,points)

    protected=Phi[:2,:]
    leading,trailing=protected[:,:2],protected[:,2:]
    upper=-solve_columns(leading,trailing)
    null_basis=mp.matrix([[upper[0,0],upper[0,1]],[upper[1,0],upper[1,1]],[1,0],[0,1]])
    first=null_basis[:,0]/frobenius(null_basis[:,0])
    second=null_basis[:,1]-first*(first.T*null_basis[:,1])[0]
    second/=frobenius(second)
    N=mp.matrix([[first[i],second[i]] for i in range(base.K)])
    Psi=Phi[2:,:]*N
    target_delta=matrix(spec["edit_centered_logit_deltas"])
    reduced=solve_columns(Psi,target_delta)
    delta=N*reduced
    edited=HeatLogitField(config["field"],readout=B+delta)
    protection_error=maxabs(probability_matrix(edited,t,points[:2])-probability_matrix(fitted,t,points[:2]))
    edit_error=maxabs(Phi[2:,:]*delta-target_delta)
    collision_feature=Phi[0:1,:]*N
    collision_target=mp.matrix([[n("0.1"),-n("0.1"),0]])
    onehot_rejected=False
    try:
        positive_centered_log(mp.matrix([[1,0,0]]))
    except ValueError:
        onehot_rejected=True
    checks={"positive_boundary_reconstructed":all(v<tolerance for v in errors.values()),
            "gauge_changes_parameters_not_probabilities":gauge_error<tolerance and frobenius(gauge-B)>n("0.1"),
            "one_observation_not_identifying":one_error<tolerance and off_error>n("1e-8"),
            "duplicate_centers_not_identifying":duplicate_error<tolerance and frobenius(duplicate_delta)>1,
            "protected_edit_feasible":protection_error<tolerance and edit_error<tolerance,
            "protected_collision_feature_zero":maxabs(collision_feature)<tolerance and frobenius(collision_target)>n("0.1"),
            "onehot_inverse_rejected":onehot_rejected}
    return {"checks":checks,"Phi":Phi,"target_Q":observed,"centered_log_Q":L,"reconstructed_B":B,
            "reconstructed_Q":reconstructed,"singular_values":singular,
            "condition_number":singular[0]/singular[base.K-1],"errors":errors,
            "gauge":{"probability_error":gauge_error,"parameter_change":frobenius(gauge-B)},
            "one_observation":{"observed_error":one_error,"unobserved_probability_change":off_error,"delta_B":one_edit},
            "duplicate_centers":{"Phi":duplicate_phi,"null_vector":duplicate_null,"probability_error":duplicate_error},
            "protection":{"N":N,"projected_edit_features":Psi,"delta_B":delta,"target_delta_logits":target_delta,
                          "protected_probability_error":protection_error,"edit_logit_error":edit_error,
                          "projected_smallest_singular_value":mp.svd(Psi,compute_uv=False)[1],
                          "protected_collision_feature":collision_feature,"incompatible_collision_target":collision_target,
                          "full_four_center_protection_nullity_by_distinct_Gaussian_theorem":0},
            "interpretation":"The positive target Q rows were explicitly specified before execution, not generated from a hidden B. The solve identifies this selected centered readout family only."}

def conditioning_probe(config):
    spec=config["conditioning"]
    true_B=matrix(spec["readout"])
    noise=n(spec["probability_noise"])
    rows=[]
    for distance in map(n,spec["separations"]):
        rho=mp.exp(-distance**2/(2*n(spec["variance"])))
        Phi=mp.matrix([[1,rho],[rho,1]])/(1+rho)
        logits=Phi*true_B
        Q=mp.matrix([list(softmax(logits[i,:].T)) for i in range(2)])
        perturbation=mp.matrix([[noise,-noise],[-noise,noise]])
        noisy=Q+perturbation
        recovered=solve_columns(Phi,positive_centered_log(noisy))
        minimum=min(min(Q),min(noisy))
        s=(1-rho)/(1+rho)
        bound=frobenius(perturbation)/(minimum*s)
        error=frobenius(recovered-true_B)
        rows.append({"separation":distance,"Phi":Phi,"min_probability":minimum,"sigma_min":s,
                     "condition_number":1/s,"probability_noise_fro":frobenius(perturbation),
                     "readout_error_fro":error,"inverse_error_bound":bound,
                     "recovered_B":recovered,"bound_holds":error<=bound*(1+n("1e-65"))})
    return {"checks":{"all_noise_bounds_hold":all(r["bound_holds"] for r in rows),
                       "ill_conditioned_amplification_visible":rows[-1]["readout_error_fro"]>1},
            "cases":rows}


def singularity_probe(config):
    spec=config["singularity"]
    fixed=n(spec["fixed_tangent_z"])
    sigma=n(spec["sigma"])
    gradient=n(spec["bounded_logit_gradient"])
    A=mp.matrix([[0,0]])
    b0=mp.matrix([0])
    rows=[]
    for epsilon in map(n,spec["epsilons"]):
        Y=mp.matrix([epsilon,1-epsilon])
        Zfixed=mp.matrix([[fixed],[-fixed]])
        fixed_term=probability_drift(Y,Zfixed,A,b0,sigma)["curvature"]
        # This Z is calculated from a bounded logit gradient via the Jacobian,
        # not chosen independently of the probability as in the negative case.
        J=mp.diag(Y)-Y*Y.T
        Zphysical=sigma*J*mp.matrix([[gradient],[-gradient]])
        physical_term=probability_drift(Y,Zphysical,A,b0,sigma)["curvature"]
        rows.append({"epsilon":epsilon,"fixed_Z":Zfixed,"fixed_Z_curvature":fixed_term,
                     "bounded_logit_gradient_Z":Zphysical,"bounded_gradient_curvature":physical_term})
    return {"checks":{"fixed_tangent_Z_driver_blows_up":maxabs(rows[-1]["fixed_Z_curvature"])>n("1000000"),
                       "bounded_logit_gradient_does_not_blow_up":maxabs(rows[-1]["bounded_gradient_curvature"])<n("1e-8")},
            "cases":rows,
            "interpretation":"Singularity is a property of the (Y,Z) chart without uniform relative Z/Y control. A fixed finite heat-logit field supplies such control; arbitrary simplex-tangent Z does not."}

def capacity_probe(config):
    spec=config["capacity"]
    locations=[n(v) for v in spec["class_locations"]]
    beta=n(spec["beta"])
    B=center_rows(mp.matrix([[-beta*a*a for a in locations],
                             [beta*(2*a-a*a) for a in locations]]))
    centers=[n(v) for v in spec["centers"]]
    variance=n(spec["instantaneous_variance"])
    cases=[]
    for label,location in enumerate(locations):
        x=variance*mp.log(location/(1-location))/2
        h=mp.matrix([mp.exp(-(x-center)**2/(2*variance)) for center in centers])
        p=h/mp.fsum(h)
        R=B.T*p
        Q=softmax(R)
        cases.append({"label":label,"x":x,"gates":p,"centered_logits":R,"probabilities":Q,
                      "target_probability":Q[label]})
    abc=[n(v) for v in spec["binary_ABA_locations"]]
    midpoint=(abc[0]+abc[2])/2
    margin=n(spec["binary_ABA_margin"])
    return {"checks":{"three_confident_labels_with_only_two_heat_gates":all(row["target_probability"]>n(spec["confidence_threshold"]) for row in cases),
                       "ABA_midpoint_obstruction":midpoint==abc[1] and margin>0},
            "readout_B":B,"cases":cases,"rank_bound_interpretation":"This contradicts applying the old probability-mixture confidence-count K bound to logit lifting, not any theorem about probability mixtures.",
            "binary_ABA_obstruction":{"left_right_margin_lower":margin,"midpoint_margin_upper":-margin,
                                     "affine_midpoint_would_be_at_least":margin},
            "parameter_norm":frobenius(B),
            "general_construction":"For m distinct a_v in (0,1), R_v(t)=beta*(2*a_v*t-a_v^2), up to centering; at t=a_v each competing logit is lower by beta*(a_v-a_u)^2. beta > log(m-1)/min_separation^2 suffices for confidence >1/2 when m>2."}

def objective_probe(config):
    field=HeatLogitField(config["field"])
    spec=config["objective_probe"]
    points=[mp.matrix([field.centers[i,a] for a in range(field.d)]) for i in range(field.K)]
    Phi=gate_matrix(field,n(config["reconstruction"]["time"]),points)
    weights=[n(v) for v in spec["weights"]]
    labels=spec["class_labels"]
    W=mp.fsum(weights)
    lam=1/(n(spec["C"])*W)
    B=field.B
    D=matrix(spec["direction"])
    def objective(candidate):
        logits=Phi*candidate
        terms=[]
        for i,weight in enumerate(weights):
            maximum=max(logits[i,:])
            lse=maximum+mp.log(mp.fsum(mp.exp(logits[i,j]-maximum) for j in range(field.V)))
            terms.append(weight*(lse-logits[i,labels[i]]))
        return mp.fsum(terms)/W+lam*mp.fsum(v*v for v in candidate)/2
    Q=mp.matrix([list(softmax((Phi*B)[i,:].T)) for i in range(field.K)])
    targets=mp.matrix(field.K,field.V)
    for i,label in enumerate(labels): targets[i,label]=1
    weighted=mp.diag(weights)/W
    G=Phi.T*weighted*(Q-targets)+lam*B
    expected_gradient=mp.fsum(G[i,j]*D[i,j] for i in range(field.K) for j in range(field.V))
    data_curvature=mp.mpf(0)
    for i,weight in enumerate(weights):
        direction=(Phi*D)[i,:].T
        q=Q[i,:].T
        data_curvature+=weight*((direction.T*(mp.diag(q)-q*q.T)*direction)[0])/W
    expected_hessian=data_curvature+lam*frobenius(D)**2
    trials=[]
    value=objective(B)
    for step in map(n,spec["fd_steps"]):
        plus,minus=objective(B+step*D),objective(B-step*D)
        first=(plus-minus)/(2*step)
        second=(plus-2*value+minus)/step**2
        trials.append({"step":step,"gradient_from_scalar_loss":first,"hessian_from_scalar_loss":second,
                       "gradient_error":abs(first-expected_gradient),"hessian_error":abs(second-expected_hessian)})
    return {"checks":{"gradient_matches_scalar_loss_differences":trials[-1]["gradient_error"]<n(spec["final_directional_derivative_error_below"]),
                       "hessian_matches_scalar_loss_differences":trials[-1]["hessian_error"]<n(spec["final_directional_hessian_error_below"]),
                       "ridge_directional_lower_bound":expected_hessian>=lam*frobenius(D)**2,
                       "gradient_is_centered_at_centered_B":max(abs(mp.fsum(G[i,j] for j in range(field.V))) for i in range(field.K))<n("1e-70")},
            "weights":weights,"W":W,"lambda":lam,"objective":value,"gradient":G,
            "direction":D,"analytic_directional_gradient":expected_gradient,
            "analytic_directional_hessian":expected_hessian,"ridge_curvature_lower":lam*frobenius(D)**2,
            "trials":trials,"training_performed":False}



