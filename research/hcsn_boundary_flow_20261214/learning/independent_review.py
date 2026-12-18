"""Independent local analytic derivative audit of the HCSN confinement model.

Reads the frozen coefficient bytes and the candidate implementation. The
reference re-evaluates Chebyshev and power polynomials directly and forms
analytic Jacobians, independently of the candidate's complex-step probes.
This is a small mathematical implementation check, not a training benchmark.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval
from numpy.polynomial.polynomial import polyder, polyval


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class IndependentField:
    def __init__(self, table, graph, strength):
        data = json.loads(Path(table).read_text())
        self.mid, self.half, self.scale = (data[k] for k in
            ("liquidity_mid", "liquidity_half", "state_scale"))
        self.coefficients = np.array(data["chebyshev_coefficients"])
        self.first = chebder(self.coefficients, axis=0) / self.half
        self.second = chebder(self.first, axis=0) / self.half
        self.graph = np.asarray(graph)
        self.strength = strength

    def channels(self, x, z, amplitude):
        tangent = np.tanh(z)
        sech2 = 1-tangent*tangent
        ell_z = amplitude*sech2
        t = amplitude*tangent / self.half
        c = chebval(t, self.coefficients)
        dc = chebval(t, self.first)
        ddc = chebval(t, self.second)
        b, rho = c[:2]
        bz = dc[0]*ell_z
        bzz = ddc[0]*ell_z*ell_z - 2*dc[0]*amplitude*tangent*sech2
        be = dc[0]*tangent
        bze = ddc[0]*tangent*ell_z + dc[0]*sech2
        if x > 0:
            u = x / self.scale
            p, q = c[2:33], c[33:64]
            pv, qv = polyval(u, p), polyval(u, q)
            call = x*x*pv
            ax = 2*x*pv + x*x*polyval(u, polyder(p))/self.scale
            ae = x*x*polyval(u, dc[2:33])
            risk = 1-rho-rho*x + x*x*qv
            rx = -rho + 2*x*qv + x*x*polyval(u, polyder(q))/self.scale
            re = -dc[1]*(1+x) + x*x*polyval(u, dc[33:64])
        else:
            call, ax, ae = 0., 0., 0.
            risk = 1-rho*np.exp(x)
            rx, re = -rho*np.exp(x), -dc[1]*np.exp(x)
        return dict(b=b, bz=bz, bzz=bzz, be=be, bze=bze,
                    call=call, ax=ax, az=ae*ell_z, ae=ae*tangent,
                    risk=risk, rx=rx, rz=re*ell_z, re=re*tangent,
                    call_xx_jump=2*c[2], risk_xx_jump=2*c[33]+rho)

    def force(self, x):
        low, high, core_low, core_high = -1., .3, -.12, .2
        def transition(t):
            if t <= 0:
                return 0., 0.
            if t >= 1:
                return 1., 0.
            return t*t*(3-2*t), 6*t*(1-t)
        l, dl = transition((core_low-x)/(core_low-low))
        r, dr = transition((x-core_high)/(high-core_high))
        value = self.strength*(l-r)
        derivative = -self.strength*(dl/(core_low-low)+dr/(high-core_high))
        return value, derivative

    def evaluate(self, state, theta, drive=0.):
        state, theta = np.asarray(state), np.asarray(theta)
        cells = len(self.graph)
        w, eta, amplitude = theta
        external = np.broadcast_to(np.asarray(drive), (cells,))
        channels = [self.channels(*state[3*i:3*i+3:2], amplitude) for i in range(cells)]
        b = np.array([c["b"] for c in channels])
        be = np.array([c["be"] for c in channels])
        output = np.zeros_like(state)
        jy = np.zeros((len(state), len(state)))
        jp = np.zeros((len(state), 3))
        for i, c in enumerate(channels):
            ix, ih, iz = 3*i, 3*i+1, 3*i+2
            x, h, z = state[ix:iz+1]
            k = 1+.25*c["call"]/(1+c["call"])
            ka = .25/(1+c["call"])**2
            current = external[i] + w*np.dot(self.graph[i], b)/.001
            dz = eta*(2*x-z)
            force, force_derivative = self.force(x)
            fa = -k*(x-.05)-1.62*c["risk"]+h+current
            output[ix:iz+1] = [fa-c["bz"]*dz+force,
                               .03*(1.62*c["risk"]-h), dz]
            jy[ix, ix] = -k-ka*c["ax"]*(x-.05)-1.62*c["rx"]-2*eta*c["bz"]+force_derivative
            jy[ix, ih] = 1.
            jy[ix, iz] = -ka*c["az"]*(x-.05)-1.62*c["rz"]-c["bzz"]*dz+eta*c["bz"]
            for j, other in enumerate(channels):
                jy[ix, 3*j+2] += w*self.graph[i,j]*other["bz"]/.001
            jy[ih, ix], jy[ih, ih], jy[ih, iz] = .03*1.62*c["rx"], -.03, .03*1.62*c["rz"]
            jy[iz, ix], jy[iz, iz] = 2*eta, -eta
            jp[ix] = [np.dot(self.graph[i], b)/.001,
                       -c["bz"]*(2*x-z),
                       -ka*c["ae"]*(x-.05)-1.62*c["re"]-c["bze"]*dz
                       +w*np.dot(self.graph[i], be)/.001]
            jp[ih, 2] = .03*1.62*c["re"]
            jp[iz, 1] = 2*x-z
        return output, jy, jp

    def terminal(self, state, theta):
        cells = len(self.graph)
        gy, gp, loss = np.zeros_like(state), np.zeros(3), 0.
        for i in range(cells):
            x, h, z = state[3*i:3*i+3]
            c = self.channels(x,z,theta[2])
            a = x+c["b"]
            loss += .5*(a*a+.3*(h-.1)**2+.2*z*z)
            gy[3*i:3*i+3] = [a, .3*(h-.1), .2*z+a*c["bz"]]
            gp[2] += a*c["be"]
        return loss, gy, gp


def error(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return dict(absolute=float(np.max(np.abs(a-b))),
                scaled=float(np.max(np.abs(a-b)/(1+np.abs(b)))))


def difference(function, argument, steps):
    argument = np.asarray(argument)
    columns = []
    for i, step in enumerate(steps):
        delta = np.zeros_like(argument)
        delta[i] = step
        columns.append((-function(argument+2*delta)+8*function(argument+delta)
                        -8*function(argument-delta)+function(argument-2*delta))/(12*step))
    return np.stack(columns, -1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--implementation", type=Path, default=Path(__file__).resolve().parents[1] / "confinement.py")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a fresh review output is required")
    before = sha(args.implementation)
    spec = importlib.util.spec_from_file_location("candidate_confinement", args.implementation)
    candidate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    table = args.implementation.parent / "reference/liquidity_field_table_v1.json"
    rng = np.random.default_rng(2026121429)
    model = candidate.ConfinedFlow()
    independent = IndependentField(table, model.graph, model.strength)
    theta = np.array([.2,.7,.0004])
    original = np.array([.018,0.,.3,-.012,0.,-.2])
    states = [original]
    for x in [-.12-1e-8,-.12,-.12+1e-8,-1e-10,0.,1e-10,.2-1e-8,.2,.2+1e-8,.28,-.9]:
        states.append(np.array([x,.5,-.2,x,.7,.4]))
    for _ in range(48):
        row = np.empty(6)
        row[::3] = rng.uniform(-.99,.29,2)
        row[1::3] = rng.uniform(.01,1.61,2)
        row[2::3] = rng.uniform(-1.99,.59,2)
        states.append(row)
    local = []
    for i,state in enumerate(states):
        parameters = theta if i<12 else np.array([rng.uniform(-.45,.45),rng.uniform(.31,1.19),rng.uniform(-.00048,.00048)])
        drive = np.array([.02,-.03])
        f,j,p = model.local_derivatives(state, parameters, drive)
        rf,rj,rp = independent.evaluate(state, parameters, drive)
        loss,ly,lp = independent.terminal(state,parameters)
        cy,cp = model.terminal_derivatives(state,parameters)
        local.append({"case":i,"rhs":error(f,rf),"state_jacobian":error(j,rj),
                      "parameter_jacobian":error(p,rp),"loss":error(model.terminal_loss(state,parameters),loss),
                      "loss_state":error(cy,ly),"loss_parameter":error(cp,lp)})
    discrete = []
    for index in [0,3,6,9,13,17,23]:
        state = states[index].copy()
        state[1::3] = np.maximum(state[1::3],.1)
        result,a,b,_ = model.step(state,theta,derivatives=True)
        af = difference(lambda q:model.step(q,theta)[0],state,np.full(6,1e-6))
        bf = difference(lambda p:model.step(state,p)[0],theta,[1e-5,1e-5,1e-8])
        discrete.append({"case":index,"A":error(a,af),"B":error(b,bf)})
    batch = np.array(states[12:28])
    parameters = np.tile(theta,(len(batch),1))
    parameters[:,0] = np.linspace(-.4,.4,len(batch))
    batched_rhs = model.rhs(batch,parameters)
    batched_step = model.step(batch,parameters)[0]
    batch_metrics = {
        "paired_parameter_batch_rhs":error(batched_rhs,np.stack([model.rhs(y,p) for y,p in zip(batch,parameters)])),
        "paired_parameter_batch_step":error(batched_step,np.stack([model.step(y,p)[0] for y,p in zip(batch,parameters)])),
        "shared_parameter_batch_rhs":error(model.rhs(batch,theta),np.stack([model.rhs(y,theta) for y in batch])),
    }
    shaped = batch.reshape(2,8,6)
    shared_rows = np.tile(theta,(2,1,1))
    shared_rows[1,0,0] = -.2
    exact_rows = np.repeat(shared_rows,8,axis=1)
    batch_metrics["matching_leading_dimensions"] = error(model.rhs(shaped,exact_rows),
        np.stack([np.stack([model.rhs(y,shared_rows[i,0]) for y in shaped[i]]) for i in range(2)]))
    graph = np.array([[0.,.5,-.5],[.5,.5,0.],[-.25,.25,.5]])
    cyclic = candidate.ConfinedFlow(graph)
    cyclic_reference = IndependentField(table,graph,4.)
    cy = np.array([.018,.1,.3,-.012,.2,-.2,.23,.4,.1])
    cf,cj,cp = cyclic.local_derivatives(cy,theta)
    rf,rj,rp = cyclic_reference.evaluate(cy,theta)
    cyclic_metrics = {"rhs":error(cf,rf),"A_local":error(cj,rj),"B_local":error(cp,rp)}
    # A short full rollout checks the direct absolute-readout parameter term.
    def rollout(parameters, fixed_absolute=False):
        y = original.copy()
        if fixed_absolute:
            y[::3] = model.absolute(original,theta)[::3]-model.boundary(y[2::3],parameters)[0]["b"]
        for _ in range(128):
            y = model.step(y,parameters)[0]
        return model.terminal_loss(y,parameters)
    y = original.copy()
    sensitivity = np.zeros((len(y),3))
    history=[]
    for _ in range(128):
        y,a,b,_ = model.step(y,theta,derivatives=True)
        sensitivity = a@sensitivity+b
        history.append((a,b))
    ly,lp = model.terminal_derivatives(y,theta)
    tangent = ly@sensitivity+lp
    adjoint, lam = lp.copy(), ly.copy()
    for a,b in reversed(history):
        adjoint += lam@b
        lam = a.T@lam
    fd = difference(rollout,theta,[1e-5,1e-5,1e-8])
    fd_absolute = difference(lambda p:rollout(p,True),theta,[1e-5,1e-5,1e-8])
    gradient_metrics = {"duration":1.,"fixed_margin_tangent":tangent.tolist(),
        "fixed_margin_adjoint":adjoint.tolist(),"fourth_order_fd":fd.tolist(),
        "tangent_vs_adjoint":error(tangent,adjoint),"adjoint_vs_fd":error(adjoint,fd),
        "omitting_direct_terminal_parameter_term_error":error(tangent-lp,tangent),
        "fixed_absolute_initial_fd":fd_absolute.tolist(),
        "fixed_margin_vs_fixed_absolute_difference":error(fd,fd_absolute)}
    counterexamples = {}
    for label,call in {
        "single_state_with_parameter_batch":lambda:model.rhs(original,np.tile(theta,(4,1))),
        "nonmatching_parameter_leading_dimensions":lambda:model.rhs(shaped,shared_rows),
        "per_sample_scalar_drive_vector":lambda:model.rhs(batch,theta,np.linspace(-.04,.04,len(batch))),
        "outside_recovery_rectangle_step":lambda:model.step(np.array([.299,100.,0.,.1,0.,0.]),theta),
    }.items():
        try:
            value=call()
            counterexamples[label]={"returned":True,"shape":list(np.shape(value[0] if isinstance(value,tuple) else value))}
        except Exception as exc:
            counterexamples[label]={"returned":False,"error_type":type(exc).__name__,"message":str(exc)}
    out_of_domain = np.array([.299,100.,0.,.1,0.,0.])
    try:
        _ = model.validate(out_of_domain,theta)
        counterexamples["outside_recovery_rectangle_validation"]={"accepted":True}
    except Exception as exc:
        counterexamples["outside_recovery_rectangle_validation"]={"accepted":False,"message":str(exc)}
    contact = independent.channels(0.,.3,theta[2])
    maxima = {key:max(row[key]["absolute"] for row in local) for key in
              ["rhs","state_jacobian","parameter_jacobian","loss","loss_state","loss_parameter"]}
    checks = {
        "independent_value_and_first_derivative":max(maxima.values())<2e-10,
        "actual_ssprk3_discrete_A_B":max(v[k]["absolute"] for v in discrete for k in ("A","B"))<3e-6,
        "batch_reference_agreement":max(v["absolute"] for v in batch_metrics.values())<2e-12,
        "cyclic_graph_reference_agreement":max(v["absolute"] for v in cyclic_metrics.values())<2e-10,
        "terminal_and_rollout_chain":gradient_metrics["adjoint_vs_fd"]["absolute"]<3e-6,
        "tangent_adjoint_consistency":gradient_metrics["tangent_vs_adjoint"]["absolute"]<1e-10,
        "source_unchanged_during_review":before==sha(args.implementation),
    }
    result={"schema":"hcsn-independent-confinement-review-v1","status":"pass" if all(checks.values()) else "fail",
        "checks":checks,"sources":{"implementation":before,"table":sha(table),"review_script":sha(__file__)},
        "scope":"CPU binary64 local analytic derivatives and one-second trajectory; no model training or uniform floating-point proof",
        "local_case_count":len(local),"local_maxima":maxima,"discrete_cases":discrete,
        "batch":batch_metrics,"cyclic_graph":cyclic_metrics,"full_rollout":gradient_metrics,
        "joint_contact_derivative_note":{"call_xx_jump":float(contact["call_xx_jump"]),"risk_xx_jump":float(contact["risk_xx_jump"])},
        "api_counterexamples":counterexamples,"local_cases":local}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ["status","checks","local_maxima","full_rollout","api_counterexamples"]},indent=2))
    if result["status"]!="pass":
        raise SystemExit(1)


if __name__=="__main__":
    main()
