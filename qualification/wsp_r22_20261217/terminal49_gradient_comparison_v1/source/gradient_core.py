"""Fixed full-batch GD/Adam controls for the frozen49-word radius4 family.

This module performs gradient training. It neither reads data nor evaluates
root quality. The fixed source, problem and NumPy runtime are injected.
"""
from fractions import Fraction as F
import hashlib
import math
import struct
import time

CHECKPOINTS=(1,4,16,64,256,1024,4096)
MAXIMUM_STEPS=4096
DIMENSIONS=49
RADIUS2=F(16)
PROPOSAL_MARGIN=F(1025,1<<30)

def need(ok,message):
    if not ok:raise ValueError(message)

def squared_distance(core,origin,theta):
    need(len(origin)==len(theta)==DIMENSIONS,"complete49 projection extent")
    return core.bounded(sum(((core.ff(x)-core.ff(y))**2
                            for x,y in zip(theta,origin,strict=True)),F(0)))

def project(np,core,origin,proposed):
    """One numerical radius projection, exact serialized admission at each try."""
    need(type(origin) is list and type(proposed) is list,"F64 coordinate lists")
    before=squared_distance(core,origin,proposed)
    if before<=RADIUS2:
        return list(proposed),{"projected":False,"adjustments":0,
                              "exact_squared_distance":core.show(before)}
    o=np.array(origin,dtype="<f8")
    v=np.array(proposed,dtype="<f8")-o
    need(np.isfinite(v).all(),"finite projection displacement")
    numeric_square=float(np.dot(v,v))
    need(math.isfinite(numeric_square) and numeric_square>0,
         "finite positive projection squared norm")
    alpha=min(1.0,4.0/math.sqrt(numeric_square))
    need(math.isfinite(alpha) and 0<alpha<=1,"finite projection scale")
    for adjustment in range(65):
        candidate=[float(x) for x in o+alpha*v]
        exact=squared_distance(core,origin,candidate)
        if exact<=RADIUS2:
            return candidate,{"projected":True,"adjustments":adjustment,
                              "scale_word_le":core.fword(alpha).hex(),
                              "pre_projection_exact_squared_distance":core.show(before),
                              "exact_squared_distance":core.show(exact)}
        if adjustment<64:alpha=math.nextafter(alpha,0.0)
    raise ValueError("64 inward scale adjustments did not produce an exact radius4 iterate")

def image(core,original,theta):
    """Fixed-index serialization; complete source/mask checks occur at admission."""
    need(type(original) is bytes and len(original)==core.PAYLOAD_BYTES,"source image extent")
    need(type(theta) is list and len(theta)==DIMENSIONS,"candidate49 extent")
    out=bytearray(original)
    for index,value in zip(core.ALLOWED,theta,strict=True):
        out[index*8:(index+1)*8]=core.fword(value)
    return bytes(out)

def loss_gradient(np,A,theta):
    prediction=A@theta
    need(np.isfinite(prediction).all(),"finite linear predictions")
    residual=np.maximum(float(PROPOSAL_MARGIN)-prediction,0.0)
    loss=float(np.dot(residual,residual)/(2*len(A)))
    gradient=-(A.T@residual)/len(A)
    need(math.isfinite(loss) and np.isfinite(gradient).all(),"finite training loss/gradient")
    norm=float(np.linalg.norm(gradient))
    need(math.isfinite(norm),"finite gradient norm")
    return loss,gradient,norm

def fit(np,core,problem,original,method,emit_step=lambda record:None,
        emit_checkpoint=lambda record:None,check=lambda:None,emit_attempt=lambda record:None):
    """Same source/target/radius, fixed method, first exact passing checkpoint."""
    need(method in ("GD","ADAM"),"one predeclared gradient arm")
    need(core.CHECKPOINTS==CHECKPOINTS and core.PROPOSAL_MARGIN==PROPOSAL_MARGIN
         and core.RADIUS2==RADIUS2 and core.DIMS==DIMENSIONS,"unchanged direct definitions")
    need(core.source_coordinates(original)==problem["source"],"same complete original49 source")
    source=list(problem["source"]);theta=np.array(source,dtype="<f8")
    A=np.array([[float(v) for v in row] for row in problem["rows"]],dtype="<f8",order="C")
    need(A.shape==(len(problem["rows"]),DIMENSIONS) and 0<len(A)<=64
         and np.isfinite(A).all(),"bounded finite shared training rows")
    exact_lipschitz=core.bounded(sum((v*v for row in problem["rows"] for v in row),F(0))/len(A))
    need(exact_lipschitz>0,"positive augmented feature bound")
    # One predetermined nearest-F64 conversion of the feature-only exact step.
    eta=float(1/exact_lipschitz) if method=="GD" else 1.0/32.0
    need(math.isfinite(eta) and eta>0,"positive finite fixed learning rate")
    m=np.zeros(DIMENSIONS,dtype="<f8");v=np.zeros(DIMENSIONS,dtype="<f8")
    beta1=0.9;beta2=0.999;epsilon=1e-8
    updates=0;attempts=0;adjustments=0;projected_steps=0;checkpoints=[]
    started=time.monotonic();cpu_started=time.process_time()
    def outcome(status,step,admission,error=None):
        chosen=[float(x) for x in theta]
        need(squared_distance(core,source,chosen)<=RADIUS2,"final valid in-ball iterate")
        return {"method":method,"status":status,"selected_step":step,
                "candidate":chosen,"candidate_sha256":hashlib.sha256(image(core,original,chosen)).hexdigest(),
                "exact_admission":admission,"gradient_steps_attempted":attempts,
                "gradient_steps_completed":updates,"projection_steps":projected_steps,
                "projection_nextafter_adjustments":adjustments,"checkpoint_steps":checkpoints,
                "method_wall_seconds":time.monotonic()-started,
                "method_cpu_seconds":time.process_time()-cpu_started,
                "learning_rate_F64":eta,"learning_rate_word_le":core.fword(eta).hex(),
                "GD_feature_L_bound_exact":core.show(exact_lipschitz),
                "gradient_training":True,"autograd_library_calls":0,"RNG_consumed":False,
                "seed_recorded_but_unused":20261217,"error":error,
                "quality_or_root_outcomes_used_to_select":False}
    for step in range(1,MAXIMUM_STEPS+1):
        check();attempts+=1
        emit_attempt({"method":method,"step":step})
        try:
            loss,g,gnorm=loss_gradient(np,A,theta)
            if method=="GD":
                proposal=theta-eta*g
            else:
                m=beta1*m+(1-beta1)*g
                v=beta2*v+(1-beta2)*(g*g)
                mhat=m/(1-beta1**step);vhat=v/(1-beta2**step)
                proposal=theta-eta*mhat/(np.sqrt(vhat)+epsilon)
            need(np.isfinite(proposal).all(),"finite optimizer proposal")
            proposed=[float(x) for x in proposal]
            chosen,projection=project(np,core,source,proposed)
        except (ValueError,OverflowError,FloatingPointError) as error:
            emit_step({"step":step,"status":"FAILED_BEFORE_ITERATE_COMMIT",
                       "error_type":type(error).__name__,"error":str(error),
                       "last_valid_candidate_sha256":hashlib.sha256(
                           image(core,original,[float(x) for x in theta])).hexdigest()})
            return outcome("NUMERICAL_TRAINING_FAILURE_LAST_VALID_DIAGNOSTIC",updates,
                           core.admission(problem,[float(x) for x in theta]),
                           {"type":type(error).__name__,"message":str(error)})
        theta=np.array(chosen,dtype="<f8");updates+=1
        adjustments+=projection["adjustments"];projected_steps+=int(projection["projected"])
        raw=image(core,original,chosen)
        emit_step({"step":step,"status":"VALID_IN_BALL_ITERATE",
                   "loss_before_update":loss,"gradient_norm_before_update":gnorm,
                   "candidate_sha256":hashlib.sha256(raw).hexdigest(),
                   "coordinates_sha256":hashlib.sha256(struct.pack("<49d",*chosen)).hexdigest(),
                   "projection":projection})
        if step in CHECKPOINTS:
            primal=core.admission(problem,chosen)
            # Independent complete source-mask, finiteness and exact radius guard.
            need(core.serialize(original,chosen)==raw,"whole fixed-index image serialization")
            mask=core.verify_image(original,raw)
            record={"step":step,"candidate_sha256":hashlib.sha256(raw).hexdigest(),
                    "candidate_words_le":[core.fword(x).hex() for x in chosen],
                    "exact_admission":primal,"mask_and_budget":mask}
            checkpoints.append(step);emit_checkpoint(record)
            if primal["accepted"]:
                return outcome("FIRST_EXACT_MARGIN_AND_RADIUS_CHECKPOINT",step,primal)
    return outcome("FIXED_STEP_CAP_FINAL_VALID_DIAGNOSTIC",MAXIMUM_STEPS,
                   core.admission(problem,[float(x) for x in theta]))
