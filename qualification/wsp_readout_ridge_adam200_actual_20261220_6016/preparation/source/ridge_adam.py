"""One F64 full-batch Adam200 trajectory for the SAME fixed ridge objective.

Eight delta coordinates, zero moments and zero initial delta.  No cross-entropy,
autograd, body update, data permutation, RNG, early stopping or best iterate.
"""
import struct
import time


class NonfiniteNumeric(ArithmeticError):
    pass


def need(ok, why):
    if not ok:
        raise ValueError(why)


def run_once(np, phi, q0, signed_y, journal, counts, budget):
    need(phi.shape==(32,8) and q0.shape==(8,) and signed_y.shape==(32,),"fixed32 by8 problem")
    need(all(x.dtype.str=="<f8" and np.isfinite(x).all() for x in (phi,q0,signed_y)),
         "same finite F64 inputs")
    counts["adam200_run_intents"]=counts.get("adam200_run_intents",0)+1
    need(counts["adam200_run_intents"]==1,"one fixed training trajectory")
    cpu0=time.process_time();wall0=time.monotonic()
    delta=np.zeros(8,dtype="<f8");m=np.zeros(8,dtype="<f8");v=np.zeros(8,dtype="<f8")
    lr,beta1,beta2,epsilon,ridge=0.003,0.9,0.999,1e-8,2.0**-10
    trace={};stage="initial";step=0

    def words(value):
        array=np.asarray(value)
        need(array.dtype.str=="<f8","actual F64 numerical operation")
        return ["%016x"%w for w in struct.unpack("<%dQ"%array.size,array.tobytes(order="C"))]

    def calc(name, function, shape):
        nonlocal stage
        stage=name
        key="adam_numeric_"+name
        counts[key+"_intents"]=counts.get(key+"_intents",0)+1
        value=function()
        counts[key+"_returns"]=counts.get(key+"_returns",0)+1
        array=np.asarray(value)
        need(array.shape==shape and array.dtype.str=="<f8","fixed numerical shape: "+name)
        trace[name]=words(array)
        if not np.isfinite(array).all():
            raise NonfiniteNumeric("nonfinite Adam intermediate: "+name)
        return value

    def score_loss():
        q=calc("q",lambda:q0+delta,(8,))
        score=calc("score",lambda:phi@q,(32,))
        counts["adam_score_matvecs_returned"]=counts.get("adam_score_matvecs_returned",0)+1
        counts["adam_score_logical_rows"]=counts.get("adam_score_logical_rows",0)+32
        counts["adam_score_reference_dot_products"]=counts.get("adam_score_reference_dot_products",0)+256
        residual=calc("residual",lambda:score-signed_y,(32,))
        residual_square_sum=calc("residual_square_sum",lambda:np.dot(residual,residual),())
        delta_square_sum=calc("delta_square_sum",lambda:np.dot(delta,delta),())
        calc("objective",lambda:residual_square_sum/64.0+ridge*delta_square_sum/2.0,())
        counts["adam_numeric_objectives_returned"]=counts.get("adam_numeric_objectives_returned",0)+1
        return residual

    journal.append({"kind":"HEADER","updates":200,"coordinate_order":[0,1,2,3,4,5,6,8],
        "initial_delta":words(delta),"initial_m":words(m),"initial_v":words(v),
        "q0":words(q0),"signed_y":words(signed_y),
        "hyperparameter_F64_words":{"lr":words(np.float64(lr)),"beta1":words(np.float64(beta1)),
            "beta2":words(np.float64(beta2)),"epsilon":words(np.float64(epsilon)),"lambda":words(np.float64(ridge))},
        "objective":"sum((Phi*(q0+delta)-signed_y)^2)/64 + lambda*sum(delta^2)/2",
        "gradient":"Phi.T*(Phi*(q0+delta)-signed_y)/32 + lambda*delta",
        "bias_correction":"Python binary64 beta**step; no AMSGrad; no additional weight decay"})
    try:
        # Nonfinite operations return their words for preservation before rejection.
        with np.errstate(over="ignore",invalid="ignore",divide="ignore",under="ignore"):
            for step in range(1,201):
                budget();trace={}
                journal.append({"kind":"UPDATE_BEGIN","step":step,"delta_before":words(delta),
                                "m_before":words(m),"v_before":words(v)})
                counts["adam_update_intents"]=counts.get("adam_update_intents",0)+1
                residual=score_loss()
                raw_gradient=calc("data_gradient_product",lambda:phi.T@residual,(8,))
                counts["adam_transpose_gradient_matvecs_returned"]=counts.get("adam_transpose_gradient_matvecs_returned",0)+1
                counts["adam_gradient_reference_dot_products"]=counts.get("adam_gradient_reference_dot_products",0)+256
                data_gradient=calc("data_gradient",lambda:raw_gradient/32.0,(8,))
                ridge_gradient=calc("ridge_gradient",lambda:ridge*delta,(8,))
                gradient=calc("gradient",lambda:data_gradient+ridge_gradient,(8,))
                counts["analytic_gradient_returns"]=counts.get("analytic_gradient_returns",0)+1
                new_m=calc("moment1",lambda:beta1*m+(1.0-beta1)*gradient,(8,))
                gradient_square=calc("gradient_square",lambda:gradient*gradient,(8,))
                new_v=calc("moment2",lambda:beta2*v+(1.0-beta2)*gradient_square,(8,))
                correction1=calc("bias_correction1",lambda:np.float64(1.0-beta1**step),())
                correction2=calc("bias_correction2",lambda:np.float64(1.0-beta2**step),())
                mhat=calc("moment1_corrected",lambda:new_m/correction1,(8,))
                vhat=calc("moment2_corrected",lambda:new_v/correction2,(8,))
                root=calc("sqrt_moment2",lambda:np.sqrt(vhat),(8,))
                denominator=calc("step_denominator",lambda:root+epsilon,(8,))
                numerator=calc("step_numerator",lambda:lr*mhat,(8,))
                update=calc("step",lambda:numerator/denominator,(8,))
                new_delta=calc("delta_after",lambda:delta-update,(8,))
                counts["adam_updates_computed"]=counts.get("adam_updates_computed",0)+1
                journal.append({"kind":"UPDATE_RETURN","step":step,"actual_F64_words":trace})
                delta,m,v=new_delta,new_m,new_v
                counts["adam_updates_durably_committed"]=counts.get("adam_updates_durably_committed",0)+1
            budget();trace={};score_loss()
            journal.append({"kind":"FINAL_ITERATE200","step":200,"delta":words(delta),
                            "actual_F64_words":trace,"selection":"fixed final iterate only"})
        need(counts["adam_update_intents"]==counts["adam_updates_durably_committed"]==200
             and counts["analytic_gradient_returns"]==200
             and counts["adam_score_matvecs_returned"]==201,"fixed complete Adam operation counts")
        endpoint=delta.astype("<f8",copy=False).tobytes()
        report={"status":"FINITE_FIXED_ITERATE200","endpoint_F64_words":words(delta),
                "updates":200,"analytic_gradients":200,"feature_score_matvecs":201,
                "same_real_objective_as_direct":True,"neural_backpropagation":0,
                "objective_computation_is_rounded_F64":True,"best_iterate_selection":False}
        journal.append({"kind":"COMPLETE","report":report})
        counts["adam200_run_returns"]=1
        return endpoint,report
    except NonfiniteNumeric as error:
        report={"status":"NO_FINITE_ADAM_FINAL_ENDPOINT","step":step,"stage":stage,
                "error":str(error),"completed_updates":counts.get("adam_updates_durably_committed",0),
                "partial_actual_F64_words":trace,"earlier_iterate_not_selected":True}
        journal.append({"kind":"NUMERIC_ABSTENTION","report":report})
        return None,report
    except BaseException as error:
        if not journal.e.poison:
            journal.append({"kind":"EXCEPTION","step":step,"stage":stage,
                            "error_type":type(error).__name__,"error":str(error),
                            "partial_actual_F64_words":trace})
        raise
    finally:
        counts["adam200_CPU_including_journal"]=time.process_time()-cpu0
        counts["adam200_wall_including_journal"]=time.monotonic()-wall0
        if not journal.closed and not journal.e.poison:
            journal.close()
