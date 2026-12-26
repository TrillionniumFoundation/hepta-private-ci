"""Independent continuum, renewal, derivative and finite-grid qualifications."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.integrate import quad, solve_bvp
from scipy.linalg import solve_banded
from scipy.optimize import brentq
from rate import ContinuousRate


def backward_bvp(current, theta):
    x=np.linspace(0,current.top,101)
    guess=np.stack((x*(2*current.top-x)/(2*current.D),(current.top-x)/current.D))
    def ode(x,y):
        return np.stack((y[1],(-1-current.forces.drift(x,theta)*y[1])/current.D))
    boundary=lambda ya,yb: np.array([ya[0],yb[1]])
    coarse=solve_bvp(ode,boundary,x,guess,tol=1e-5,max_nodes=10000)
    if not coarse.success:
        raise ArithmeticError("independent coarse backward boundary solve failed: "+coarse.message)
    scale=max(1.,float(np.max(abs(coarse.y))))
    def scaled_ode(x,y):
        return np.stack((y[1],(-1/scale-current.forces.drift(x,theta)*y[1])/current.D))
    solution=solve_bvp(scaled_ode,boundary,coarse.x,coarse.y/scale,
                       tol=1e-10,max_nodes=20000)
    if not solution.success:
        raise ArithmeticError("independent scaled backward boundary solve failed: "+solution.message)
    return dict(mean_time=float(solution.sol(current.reset)[0])*scale,nodes=int(solution.x.size),scale=scale,
                coarse_nodes=int(coarse.x.size),coarse_message=coarse.message,
                max_rms_residual=float(max(solution.rms_residuals)),
                boundary_residual=scale*max(abs(float(solution.y[0,0])),abs(float(solution.y[1,-1]))))


def mesh(current, theta, h, *, corrected=False):
    cells=int(round(current.top/h))
    reset=int(round(current.reset/h))-1
    assert abs(cells*h-current.top)<1e-12 and abs((reset+1)*h-current.reset)<1e-12
    x=h*np.arange(1,cells+1)
    mu=current.forces.drift(x,theta)
    z=mu*h/current.D
    def bernoulli(v):
        result=np.empty_like(v)
        small=abs(v)<1e-5
        t=v[small]
        result[small]=1-t/2+t*t/12-t**4/720
        result[~small]=v[~small]/np.expm1(v[~small])
        return result
    up=current.D/h**2*bernoulli(-z)
    down=current.D/h**2*bernoulli(z)
    if corrected:
        down[-1]*=2
    diagonal=up+down
    diagonal[-1]=down[-1]
    ab=np.zeros((3,cells))
    ab[0,1:]=-up[:-1]
    ab[1]=diagonal
    ab[2,:-1]=-down[1:]
    times=solve_banded((1,1),ab,np.ones(cells))
    transposed=ab.copy()
    transposed[0,1:]=-down[1:]
    transposed[2,:-1]=-up[:-1]
    initial=np.zeros(cells);initial[reset]=1
    occupation=solve_banded((1,1),transposed,initial)
    assert np.all(occupation>=0) and np.all(times>0)
    stationary=occupation/occupation.sum()
    flux=stationary[0]*down[0]
    q=-np.diag(diagonal)+np.diag(up[:-1],1)+np.diag(down[1:],-1)
    q[0,reset]+=down[0]
    residual=float(max(abs(stationary@q)))
    renewal_error=abs(flux*times[reset]-1)
    assert residual<2e-9 and renewal_error<2e-10
    return dict(spacing=h,cells=cells,mean_time=float(times[reset]),rate=float(flux),
        renewal_relative_error=float(renewal_error),stationary_generator_residual=residual,
        min_stationary_mass=float(stationary.min()),max_abs_z=float(max(abs(z))),
        top_scheme="double_down_half_cell" if corrected else "original_self_up")


def financial_reference(financial_root):
    folder=Path(financial_root)/"tools/hcsn/paired_renewal_20261225"
    curves=json.loads(Path(__file__).resolve().parents[1].joinpath("CURVES.json").read_text())
    for name,expected in curves["source_sha256"].items():
        assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==expected,name
    sys.path[:0]=[str(folder/"active"),str(folder)]
    import torch
    from abandonment import contract, put_level
    from option_check import green
    torch.set_num_threads(1)
    current=ContinuousRate(top=3.2,order=48)
    x=np.array([0.,1e-4,.01,.1,.4,.8,1.6,2.4,3.2])
    q=torch.tensor(curves["physical_contract"]["q"],dtype=torch.float64)
    equity,option,_,b=contract(torch.tensor(x,dtype=torch.float64),q)
    a=equity.numpy()/float(b)
    pi=option.numpy()/float(put_level(b)[0])
    bg,_,eg,*_=green(float(q))
    independent=np.array([eg(float(v))/bg for v in x])
    report=dict(points=x.tolist(),numpy_call=current.forces.call(x).tolist(),torch_call=a.tolist(),
        green_call=independent.tolist(),max_numpy_torch_call_error=float(max(abs(current.forces.call(x)-a))),
        max_numpy_green_call_error=float(max(abs(current.forces.call(x)-independent))),
        max_put_error=float(max(abs(current.forces.put(x)-pi))))
    assert report["max_numpy_green_call_error"]<1e-9 and report["max_numpy_torch_call_error"]<1e-10
    return report


def run(financial_root, output):
    here=Path(__file__).resolve().parent
    if output.exists():
        raise FileExistsError("fresh continuum evidence required")
    started=perf_counter()
    protocol=json.loads((here/"PROTOCOL.json").read_text())
    report=dict(schema="hepta.hcsn.continuous-rate.qualification-results.v1",status="running",
        protocol=protocol,financial_reference=financial_reference(financial_root),rows=[],
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["fields.py","rate.py","check.py","PROTOCOL.json"]})
    for top in protocol["tops"]:
        operators=[ContinuousRate(top=top,reset=protocol["reset"],sigma=protocol["sigma"],order=n)
                   for n in protocol["quadrature_orders"]]
        fine=operators[-1]
        primitives=[]
        for x in np.linspace(0,top,11):
            value,error=quad(lambda u: float(fine.forces.call(u)),0,x,epsabs=2e-12,epsrel=2e-12)
            actual=-float(fine.forces.integrated_features(x)[1])
            primitives.append(dict(x=float(x),value=value,adaptive_error_estimate=error,
                                   absolute_difference=abs(value-actual)))
        assert max(r["absolute_difference"] for r in primitives)<3e-10
        for theta in protocol["parameters"]:
            theta=np.array(theta)
            results=[current.evaluate(theta) for current in operators]
            answer=results[-1]
            bvp=backward_bvp(fine,theta)
            relative_bvp_error=abs(answer["mean_time"]/bvp["mean_time"]-1)
            order_differences=[abs(result["mean_time"]/answer["mean_time"]-1) for result in results]
            assert relative_bvp_error<2e-8 and max(order_differences)<2e-9
            norm,quad_error=quad(lambda x: float(fine.density(x,theta)),0,top,points=[fine.reset],
                                epsabs=2e-10,epsrel=2e-10,limit=200)
            assert abs(norm-1)<2e-9
            grad_fd=[];hess_fd=[];hess_two=[]
            for j in range(3):
                h=np.eye(3)[j]*1e-4
                grad_fd.append((-fine.evaluate(theta+2*h)["log_rate"]+8*fine.evaluate(theta+h)["log_rate"]
                    -8*fine.evaluate(theta-h)["log_rate"]+fine.evaluate(theta-2*h)["log_rate"])/12e-4)
                hess_two.append((fine.evaluate(theta+h)["gradient_log_rate"]
                    -fine.evaluate(theta-h)["gradient_log_rate"])/2e-4)
                hess_fd.append((-fine.evaluate(theta+2*h)["gradient_log_rate"]
                    +8*fine.evaluate(theta+h)["gradient_log_rate"]
                    -8*fine.evaluate(theta-h)["gradient_log_rate"]
                    +fine.evaluate(theta-2*h)["gradient_log_rate"])/12e-4)
            grad_error=float(max(abs(np.array(grad_fd)-answer["gradient_log_rate"])))
            hess_error=float(np.max(abs(np.array(hess_fd).T-answer["hessian_log_rate"])))
            assert grad_error<2e-8 and hess_error<2e-6
            eigen=np.linalg.eigvalsh(answer["hessian_log_rate"])
            assert eigen[-1]<1e-10 and answer["gradient_log_rate"][0]<0 and np.all(answer["gradient_log_rate"][1:]>0)
            flux_checks=[]
            for x in [.13, min(top-.05,.51)]:
                h=1e-5
                density=float(fine.density(x,theta))
                slope=float((-fine.density(x+2*h,theta)+8*fine.density(x+h,theta)
                             -8*fine.density(x-h,theta)+fine.density(x-2*h,theta))/12/h)
                flux=float(fine.forces.drift(x,theta))*density-fine.D*slope
                expected=-answer["rate"] if x<fine.reset else 0
                flux_checks.append(dict(x=x,flux=flux,expected=expected,error=abs(flux-expected)))
            assert max(r["error"] for r in flux_checks)<3e-8
            meshes=[]
            for h in protocol["mesh_spacings"]:
                nominal=mesh(fine,theta,h)
                corrected=mesh(fine,theta,h,corrected=True)
                shifted=ContinuousRate(top=top+h/2,reset=fine.reset,sigma=fine.sigma,order=96).evaluate(theta)
                for result in [nominal,corrected]:
                    result["relative_mean_error"]=result["mean_time"]/answer["mean_time"]-1
                    result["relative_rate_error"]=result["rate"]/answer["rate"]-1
                nominal["relative_mean_error_at_shifted_top"]=nominal["mean_time"]/shifted["mean_time"]-1
                nominal["shifted_continuum_mean_time"]=shifted["mean_time"]
                meshes.append(dict(original=nominal,corrected=corrected))
            row=dict(top=top,parameters=theta.tolist(),mean_time=answer["mean_time"],rate=answer["rate"],
                log_rate=answer["log_rate"],gradient_log_rate=answer["gradient_log_rate"].tolist(),
                hessian_log_rate=answer["hessian_log_rate"].tolist(),hessian_eigenvalues=eigen.tolist(),
                gradient_fd_error=grad_error,hessian_fd_error=hess_error,
                hessian_two_point_fd_error=float(np.max(abs(np.array(hess_two).T-answer["hessian_log_rate"]))),
                bvp=bvp,bvp_relative_error=relative_bvp_error,
                quadrature_relative_differences=order_differences,primitive_checks=primitives,
                stationary_density_integral=norm,stationary_density_quadrature_error_estimate=quad_error,
                flux_checks=flux_checks,meshes=meshes,setup_seconds=[op.setup_seconds for op in operators])
            report["rows"].append(row)
            output.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
            print(json.dumps({"top":top,"parameters":theta.tolist(),"mean_time":answer["mean_time"],
                "bvp_relative_error":relative_bvp_error,"coarse_original_error":meshes[0]["original"]["relative_mean_error"],
                "fine_original_error":meshes[-1]["original"]["relative_mean_error"],
                "fine_corrected_error":meshes[-1]["corrected"]["relative_mean_error"]}),flush=True)
    test=ContinuousRate(top=.8,order=192)
    brownian=mesh(test,np.zeros(3),.1)
    corrected=mesh(test,np.zeros(3),.1,corrected=True)
    expected=test.reset*(2*test.top+.1-test.reset)/(2*test.D)
    exact=test.reset*(2*test.top-test.reset)/(2*test.D)
    assert abs(brownian["mean_time"]-expected)<3e-13 and abs(corrected["mean_time"]-exact)<3e-13
    report["brownian_top_identity"]=dict(original=brownian,corrected=corrected,
        continuous_nominal_mean=exact,exact_original_mean=expected)
    target=test.evaluate(np.array([.52,.4,.7]))["log_rate"]
    inverse=[]
    for kappa,rho in [(.4,.7),(.1,.3),(.8,1.)]:
        value=brentq(lambda i:test.evaluate(np.array([i,kappa,rho]))["log_rate"]-target,-2,2,xtol=5e-14)
        error=abs(test.evaluate(np.array([value,kappa,rho]))["log_rate"]-target)
        inverse.append(dict(input=value,kappa=kappa,rho=rho,log_rate_error=error))
        assert error<2e-11
    assert abs(inverse[0]["input"]-.52)<2e-11
    report["one_rate_multiple_parameters"]=inverse
    report.update(status="passed",seconds=perf_counter()-started)
    output.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--financial-root",required=True)
    parser.add_argument("--out",type=Path,default=Path(__file__).with_name("CHECKS.json"))
    arguments=parser.parse_args()
    run(arguments.financial_root,arguments.out)
