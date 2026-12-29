"""Fixed terminal-only real-binding finite differences, before one model update."""
import hashlib
import math
import numpy as np
from natural400_common import owned
from science_common import canonical

STEPS=(2.0**-12,2.0**-13)
ABS_TOL=5e-9
REL_TOL=2e-4
NONZERO=1e-14

def input_identity(rows,packet):
    value={"schema":"ndu.supervised-once.terminal-diagnostic-input.v1","packet":packet,
        "arrays":[{"dtype":a.dtype.str,"shape":list(a.shape),
                   "sha256":hashlib.sha256(a.tobytes()).hexdigest()} for a in rows]}
    return hashlib.sha256(canonical(value)).hexdigest()

def qualify(baseline,terminal,*,retain):
    checks=[]; calls=0; centres=[]
    if len(baseline["rows"])!=2:raise ValueError("Exact two actual rows")
    for i,row in enumerate(baseline["rows"]):
        frame=row["frames"][("static",15)]
        output=frame.output.validate()
        arrays=output.rows
        centre=terminal.evaluate(i,arrays,packet_identity=output.packet_identity,
                                 output_identity=output.identity)
        calls+=1;centres.append(centre)
        retain("actual_terminal.centre."+str(i),{
            "row":i,"output":output,"returned":centre,
            "diagnostic_input_identity":input_identity(arrays,output.packet_identity)})
        binding=terminal.bindings[i]
        for mode in range(4):
            if mode==0:
                indices=np.asarray([p*257+c for p in binding.text_positions
                                    for c in range(33,127)],dtype=np.int64)
            else:
                indices=np.asarray(binding.numeric_missing[mode-1],dtype=np.int64)
            flat=arrays[mode].reshape(-1)
            values=1.0+.5*np.sin(np.arange(len(indices),dtype="<f8")+11*i+3*mode)
            if mode:values=values*(1.0-np.abs(flat[indices]))
            values=values/max(1.0,float(np.linalg.norm(values)))
            direction=np.zeros_like(flat);direction[indices]=values
            direction=owned(direction.reshape(arrays[mode].shape))
            analytic=float(np.sum(centre["output_gradient"][mode]*direction))
            retain("actual_terminal.direction.%d.%d"%(i,mode),{
                "row":i,"mode":mode,"direction":direction,"analytic":analytic,
                "baseline_output_identity":output.identity,
                "target_binding_identity":binding.identity})
            if (not np.isfinite(direction).all() or not math.isfinite(analytic)
                or float(np.linalg.norm(direction))==0.0 or abs(analytic)<=NONZERO):
                raise ValueError("Fixed direction must exercise a nonzero real terminal derivative")
            for h in STEPS:
                returns=[];identities=[]
                for sign in (1,-1):
                    changed=list(arrays)
                    changed[mode]=owned(arrays[mode]+(sign*h)*direction)
                    changed=tuple(changed)
                    identity=input_identity(changed,output.packet_identity)
                    value=terminal.evaluate(i,changed,packet_identity=output.packet_identity,
                                            output_identity=identity)
                    calls+=1
                    retain("actual_terminal.perturbed_return",{
                        "row":i,"mode":mode,"h":h,"sign":sign,"outputs":changed,
                        "diagnostic_input_identity":identity,"returned":value,
                        "not_a_new_physical_generation":True})
                    returns.append(float(value["value"]));identities.append(identity)
                fd=(returns[0]-returns[1])/(2*h)
                error=abs(fd-analytic);tol=ABS_TOL+REL_TOL*max(abs(fd),abs(analytic))
                check={"row":i,"mode":mode,"h":h,"analytic":analytic,
                    "plus":returns[0],"minus":returns[1],"input_identities":identities,
                    "finite_difference":fd,"absolute_error":error,"tolerance":tol,
                    "passed":bool(error<=tol)}
                checks.append(check);retain("actual_terminal.FD_check",check)
    result={"schema":"ndu.supervised-once.actual-binding-terminal-qualification.v1",
        "passed":len(checks)==16 and all(c["passed"] for c in checks),
        "checks":checks,"evaluate_calls":calls,"centre_values":[float(c["value"]) for c in centres],
        "terminal_definition_identity":terminal.identity,"new_model_native_calls":0,
        "directions_fixed_before_any_model_update":True,"saved_plus_minus_complete":True}
    retain("actual_terminal.complete_qualification",result)
    if calls!=34 or not result["passed"]:raise ValueError("Actual binding terminal qualification")
    return result
