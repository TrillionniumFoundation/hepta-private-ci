"""Plot analytic readouts from one already qualified stationary-QVI case.

No boundary solver, optimizer, trajectory simulation, data fitting or training.
"""
from pathlib import Path
import argparse,hashlib,json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--base",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    expected="23a738513bdad6ee23f803acefe3f2e324aa0c6ee1e0a09916c49f90ee72302c"
    raw=args.base.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("Qualified source array identity differs")
    args.output.mkdir(parents=True,exist_ok=False)
    with np.load(args.base,allow_pickle=False) as archive:
        mu,sigma,rho,r,H,c,a,K=archive["parameters"]
        b=float(archive["boundary_boundary"]);lam=float(archive["boundary_lambda"])
        ub=float(archive["output_value_at_boundary"])
    x=np.unique(np.r_[np.linspace(b-.4,H+1.,401),b,H])
    margin=np.maximum(x-b,0)
    surplus=(a/rho)*(margin+np.expm1(-lam*margin)/lam)
    value=ub+surplus
    uh=ub+(a/rho)*(H-b+np.expm1(-lam*(H-b))/lam)
    z=np.unique(np.r_[np.linspace(-.8,5.,501),0.])
    positive=np.maximum(z,0.)
    call=np.expm1(-positive)+positive
    smooth=(1+positive)*np.exp(-positive)
    exact=np.exp(-positive)
    plt.rcParams.update({"font.size":10,"axes.titlesize":12,"axes.labelsize":10,
                         "axes.spines.top":False,"axes.spines.right":False,
                         "svg.fonttype":"none","pdf.fonttype":42})
    navy,teal,orange="#193E5B","#087E83","#C55B24"
    fig,axes=plt.subplots(1,2,figsize=(12.5,4.7),layout="constrained")
    ax=axes[0]
    ax.axvspan(x.min(),b,color="#E7E9ED",alpha=.8)
    ax.plot(x,value,color=navy,lw=2.5,label=r"Optimal value $U(x)$")
    ax.axhline(ub,color="#74818C",lw=1,ls=":")
    ax.axvline(b,color=orange,lw=1.4,ls="--")
    ax.axvline(H,color=teal,lw=1.2,ls=":")
    ax.scatter([b,H],[ub,uh],color=[orange,teal],s=32,zorder=4)
    ax.text(b-.025,ax.get_ylim()[1]-.05,r"$b$",ha="right",va="top",color=orange)
    ax.text(H+.025,ax.get_ylim()[1]-.05,r"$H$",ha="left",va="top",color=teal)
    ax.annotate(r"$U(b)=-K+e^{-\rho r}U(H)$"+"\n"+r"$U'(b)=0$",
                xy=(b,ub),xytext=(b+.22,ub+1.0),
                arrowprops={"arrowstyle":"-","color":"#84919C"},fontsize=10)
    ax.text(b-.2,ub+.22,"Reset\nregion",ha="center",va="center",color="#5F6971",fontsize=9)
    ax.set_xlabel(r"Absolute state $x$");ax.set_ylabel(r"Value $U(x)$")
    ax.set_title("A. Endogenous boundary and smooth fit",loc="left")
    ax.grid(alpha=.15);ax.set_xlim(x.min(),x.max())
    ax.set_ylim(ub-.23,float(value.max())+.16)
    ax.legend(frameon=False,loc="lower right")
    ax=axes[1]
    ax.axvspan(z.min(),0,color="#E7E9ED",alpha=.8)
    ax.axvline(0,color="#74818C",lw=1,ls=":")
    c_line,=ax.plot(z,call,color=navy,lw=2.5,label=r"Normalized call ($C^1$)")
    ax.set_xlabel(r"Dimensionless margin $z=\lambda(x-b)$")
    ax.set_ylabel(r"Normalized value surplus $(\rho\lambda/a)C$",color=navy)
    ax.tick_params(axis="y",labelcolor=navy)
    ax.set_ylim(-.1,4.4);ax.set_xlim(z.min(),z.max());ax.grid(alpha=.15)
    risk_ax=ax.twinx();risk_ax.spines["right"].set_visible(True)
    p_line,=risk_ax.plot(z,smooth,color=teal,lw=2.5,label=r"Smooth risk ($C^1$)")
    e_line,=risk_ax.plot(z,exact,color=orange,lw=1.8,ls="--",label="Exact event transform (kink)")
    risk_ax.set_ylim(-.025,1.08);risk_ax.set_ylabel("Risk / discounted first-event transform")
    ax.set_title("B. Smooth readouts and exact event quantity",loc="left")
    ax.legend(handles=[c_line,p_line,e_line],frameon=False,loc="upper center",fontsize=9)
    fig.suptitle("Stationary reset QVI: analytic illustration from the frozen positive-drift case",fontsize=14)
    fig.supxlabel("Curves evaluate the proved formulas at saved parameters; they are not a new task or training experiment.",fontsize=9,color="#59636D")
    for ext in ("png","svg","pdf"):
        fig.savefig(args.output/("HCSN_Stationary_QVI_Operators."+ext),dpi=180)
    plt.close(fig)
    np.savez_compressed(args.output/"HCSN_Stationary_QVI_Plot_Data.npz",
        x=x,value=value,z=z,normalized_call=call,smooth_risk=smooth,exact_first_event=exact,
        parameters=np.array([mu,sigma,rho,r,H,c,a,K]),boundary=np.array(b),decay=np.array(lam))
    items=[]
    for p in sorted(args.output.iterdir()):
        d=p.read_bytes();items.append({"file":p.name,"bytes":len(d),"sha256":hashlib.sha256(d).hexdigest(),
          "git_blob":hashlib.sha1(b"blob "+str(len(d)).encode()+b"\0"+d).hexdigest()})
    identity={"schema":"hcsn.stationary-qvi.analytic-figure.v1","source_base_sha256":expected,
       "qualified_publication":"ce55a50fe51cbe0380284a409c39199ff466bf50",
       "matplotlib":matplotlib.__version__,"numpy":np.__version__,"files":items,
       "boundary_solver_calls":0,"training_performed":False,
       "scope":"Analytic visualization from saved qualified parameters. No empirical comparison or new model qualification."}
    (args.output/"HCSN_Stationary_QVI_Figure_Identity.json").write_text(json.dumps(identity,indent=2)+"\n")
    print(json.dumps(identity))

if __name__=="__main__":main()

