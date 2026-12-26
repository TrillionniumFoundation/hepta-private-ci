"""Audit saved adjacent rows and derivative reductions; never construct a trajectory."""
import math
from reader_io import NAMES,KINDS,GRIDS,THETA,STEPS,require,same,vec_same,bits
def forward_labels():
    out=[]
    for m in GRIDS:
        for kind in KINDS:out.append(("grids/M%d/%s/forward"%(m,kind),m,kind,True,THETA))
    for k in range(6):
        for i,step in enumerate(STEPS):
            for sign,word in ((-1,"minus"),(1,"plus")):
                theta=list(THETA);theta[k]+=sign*step
                for kind in KINDS:
                    out.append(("fd/d%d/h%d/%s/%s"%(k,i,word,kind),32,kind,False,theta))
    return out
def inspect_forwards(a,report):
    expected=forward_labels()
    require({n for n in a.data if n.endswith("/u.f64le")}==
            {"science/data/"+r[0]+"/u.f64le" for r in expected},"all 56 forward tapes")
    traces={};counts={"forward_tapes":0,"tangent_tapes":0,"u_words":0,"du_words":0,
       "saved_forward_pair_residuals":0,"saved_tangent_pair_residuals":0,"gradient_endpoints":0}
    for label,m,kind,tangent,theta in expected:
        report.event("forward_tape_read_attempt",label=label)
        req=a.j(label+"/REQUEST.json");n=m*m//16
        require(req["grid"]==m and req["kind"]==kind and req["steps"]==n and
                req["tangent"] is tangent and req["theta"]==list(theta) and req["context"]==.7,
                "fixed request mapping")
        layout=a.j(label+"/LAYOUT.json")
        require(layout["dtype"]=="little-endian float64" and layout["state_shape"]==[n+1,m] and
                layout["tangent_shape"]==([n+1,6,m] if tangent else None),"tape layout")
        status=a.j(label+"/TAPE_STATUS.json")
        require(status["completed_layers_written"]==status["expected_layers"]==n+1,"full tape layers")
        expected_files=[label+"/u.f64le"]+([label+"/du.f64le"] if tangent else [])
        require([r["path"] for r in status["files"]]==expected_files,"tape file declaration")
        from reader_io import sha
        for r in status["files"]:
            data=a.data["science/data/"+r["path"]]
            require(len(data)==r["bytes"] and sha(data)==r["sha256"],"tape status words")
        u=a.f64(label+"/u.f64le",(n+1)*m)
        du=a.f64(label+"/du.f64le",(n+1)*6*m) if tangent else None
        coefficients=a.j(label+"/COEFFICIENTS.json");p=coefficients["profile"]
        f=coefficients["factor"];pm,p0,pp=coefficients["probabilities"];jac=p["jacobian"]
        require(min(pm,p0,pp)>=0 and math.isfinite(f) and f>0,"retained coefficient domain")
        h,dx=req["h"],req["dx"];same(h,1/n,"h");same(dx,2*math.pi/m,"dx")
        alpha=.5 if kind=="ndu" else 1.0;same(p["alpha"],alpha,"criterion alpha")
        same(pm,h*p["sigma"]**2/(dx*dx)/2-h*p["drift"]/(2*dx),"retained pm")
        same(p0,1-h*p["sigma"]**2/(dx*dx),"retained p0")
        same(pp,h*p["sigma"]**2/(dx*dx)/2+h*p["drift"]/(2*dx),"retained pp")
        # Each residual uses two independently retained neighboring rows.
        # No newly computed row is fed into the next residual.
        for t in range(n):
            if t%32==0:report.check()
            old=u[t*m:(t+1)*m];new=u[(t+1)*m:(t+2)*m]
            for j in range(m):
                jm,jp=(j-1)%m,(j+1)%m
                same(new[j],f*(pm*old[jm]+p0*old[j]+pp*old[jp]),"saved forward pair")
                counts["saved_forward_pair_residuals"]+=1
                if tangent:
                    for k in range(6):
                        offset=(t*6+k)*m;next_offset=((t+1)*6+k)*m
                        local=(h*p["sigma"]*jac["sigma"][k]/(dx*dx)*
                               (old[jm]-2*old[j]+old[jp])+
                               h*jac["drift"][k]/(2*dx)*(old[jp]-old[jm]))
                        wanted=(f*(pm*du[offset+jm]+p0*du[offset+j]+pp*du[offset+jp]+local)
                                -alpha*h*jac["reward"][k]*new[j])
                        same(du[next_offset+j],wanted,"saved tangent pair")
                        counts["saved_tangent_pair_residuals"]+=1
        w=a.f64(label+"/readout_weights.f64le",m);wx=a.f64(label+"/readout_dx.f64le",m)
        final=u[n*m:];moment=math.fsum(x*y for x,y in zip(w,final))
        ux=math.fsum(x*y for x,y in zip(wx,final))
        saved=a.j(label+"/RETURN.json")["result"];before=a.j(label+"/READOUT_BEFORE_LOG.json")
        same(moment,before["moment"],"before-log moment");same(ux,before["x_derivative"],"before-log ux")
        same(moment,saved["moment"],"forward moment");require(moment>0,"retained positive moment")
        same(-math.log(moment)/alpha,saved["utility"],"saved scalar log")
        same(ux,saved["x_derivative"],"forward ux")
        same(min(u[:m]),saved["terminal_min"],"terminal minimum")
        same(min(final),saved["final_min"],"final minimum")
        same(math.fsum(w),saved["mass_readout"],"signed reconstruction weight sum")
        if tangent:
            mg=[math.fsum(w[j]*du[(n*6+k)*m+j] for j in range(m))+ux*jac["x0"][k]
                for k in range(6)]
            ug=[-x/(alpha*moment) for x in mg]
            vec_same(mg,saved["moment_gradient"],"tangent moment reduction")
            vec_same(ug,saved["utility_gradient"],"tangent utility reduction")
            vec_same(mg,a.f64(label+"/moment_gradient.f64le",6),"raw tangent moment endpoints")
            vec_same(ug,a.f64(label+"/utility_gradient.f64le",6),"raw tangent utility endpoints")
            counts["tangent_tapes"]+=1;counts["du_words"]+=len(du);counts["gradient_endpoints"]+=12
        else:require(saved["moment_gradient"] is None and saved["utility_gradient"] is None,"FD value-only")
        traces[label]={"m":m,"n":n,"u":u,"du":du,"w":w,"wx":wx,"p":p,"f":f,
             "probabilities":(pm,p0,pp),"h":h,"dx":dx,"result":saved}
        counts["forward_tapes"]+=1;counts["u_words"]+=len(u)
        report.event("forward_tape_verified",label=label,m=m,layers=n+1,tangent=tangent)
    require(counts["u_words"]==399840 and counts["du_words"]==1800000,"complete forward word counts")
    require(counts["saved_forward_pair_residuals"]==397824 and
            counts["saved_tangent_pair_residuals"]==1797120,"pair residual counts")
    return traces,counts
def inspect_adjoints(a,report,traces):
    plans=[("grids/M%d/%s/adjoint"%(m,k),"grids/M%d/%s/forward"%(m,k),None)
           for m in GRIDS for k in KINDS]
    plans += [("omissions/%s/%s"%(om,k),"grids/M32/%s/forward"%k,om)
              for om in NAMES for k in KINDS]
    require({n for n in a.data if n.endswith("/adjoint.f64le")}==
            {"science/data/"+x[0]+"/adjoint.f64le" for x in plans},"all 20 adjoint tapes")
    counts={"adjoint_tapes":0,"adjoint_words":0,"saved_adjoint_pair_residuals":0,
            "gradient_endpoints":0};returned={}
    for label,forward,omission in plans:
        report.event("adjoint_tape_read_attempt",label=label,forward=forward)
        tr=traces[forward];m,n=tr["m"],tr["n"];ret=a.j(label+"/RETURN.json")
        require(ret["forward_label"]==forward and ret["shape"]==[n+1,m],"adjoint binding/shape")
        rows=a.f64(label+"/adjoint.f64le",(n+1)*m)
        vec_same(rows[:m],tr["w"],"adjoint terminal seed")
        p,f,h,dx=tr["p"],tr["f"],tr["h"],tr["dx"];pm,p0,pp=tr["probabilities"]
        channels={"encoder":tr["result"]["x_derivative"],"drift":0.,"sigma":0.,"reward":0.,"head":0.}
        for reverse_index in range(n):
            if reverse_index%32==0:report.check()
            step=n-1-reverse_index;old=tr["u"][step*m:(step+1)*m]
            new=tr["u"][(step+1)*m:(step+2)*m]
            bar=rows[reverse_index*m:(reverse_index+1)*m]
            previous=rows[(reverse_index+1)*m:(reverse_index+2)*m];db,ds,dr=[],[],[]
            for j in range(m):
                jm,jp=(j-1)%m,(j+1)%m
                same(previous[j],f*(p0*bar[j]+pm*bar[jp]+pp*bar[jm]),"saved transpose pair")
                db.append(bar[j]*f*h/(2*dx)*(old[jp]-old[jm]))
                ds.append(bar[j]*f*h*p["sigma"]/(dx**2)*(old[jm]-2*old[j]+old[jp]))
                dr.append(-p["alpha"]*h*bar[j]*new[j])
                counts["saved_adjoint_pair_residuals"]+=1
            if omission!="drift":channels["drift"]+=math.fsum(db)
            if omission!="sigma":channels["sigma"]+=math.fsum(ds)
            if omission!="reward":channels["reward"]+=math.fsum(dr)
        if omission=="encoder":channels["encoder"]=0.
        if omission!="head":
            channels["head"]=math.fsum(rows[n*m+j]*tr["du"][4*m+j] for j in range(m))
        jac=p["jacobian"]
        mg=[channels["encoder"]*jac["x0"][k]+channels["drift"]*jac["drift"][k]+
            channels["sigma"]*jac["sigma"][k]+channels["reward"]*jac["reward"][k]
            for k in range(6)]
        mg[4]+=channels["head"]
        if omission=="policy":mg[5]=0.
        ug=[-x/(p["alpha"]*tr["result"]["moment"]) for x in mg]
        saved=ret["result"];require(saved["omission"]==omission,"omission identity")
        for k,v in channels.items():same(v,saved["channels_moment"][k],"saved channel reduction")
        vec_same(mg,saved["moment_gradient"],"saved reverse moment")
        vec_same(ug,saved["utility_gradient"],"saved reverse utility")
        vec_same(mg,a.f64(label+"/moment_gradient.f64le",6),"raw reverse moment endpoints")
        vec_same(ug,a.f64(label+"/utility_gradient.f64le",6),"raw reverse utility endpoints")
        if omission:
            # Omission changes parameter reductions, not the saved transpose states.
            kind="ndu" if p["alpha"]==.5 else "external"
            require(a.data["science/data/"+label+"/adjoint.f64le"]==
                    a.data["science/data/grids/M32/"+kind+"/adjoint/adjoint.f64le"],
                    "omission state transpose unchanged")
        returned[label]=saved;counts["adjoint_tapes"]+=1
        counts["adjoint_words"]+=len(rows);counts["gradient_endpoints"]+=12
        report.event("adjoint_tape_verified",label=label,m=m,layers=n+1,omission=omission)
    require(counts["adjoint_words"]==324960 and counts["saved_adjoint_pair_residuals"]==324096,
            "adjoint complete word/pair counts")
    return returned,counts
