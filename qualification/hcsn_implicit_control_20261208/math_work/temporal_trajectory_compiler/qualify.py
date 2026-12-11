"""Small synthetic qualification; no external task data or training optimizer."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from compiler import CompilationRejected,compile_parameters,oracle,trajectory_from_replay

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def teacher_parameters(rng):
    scales = dict(input=1.1,bias=.25,raw_gains=.3,links=.6,initial_boundary=.35,readout=.15,offset=.15)
    values = {key:rng.normal(0,scales[key],shape) for key,shape in oracle.PARAMETER_SHAPES.items()}
    values["links"][:8] *= .35/.6
    assert np.max(values["raw_gains"])<20
    return values


def inputs(rng,batch,steps):
    innovation = rng.normal(0,.8,(batch,steps,5))
    offset = rng.normal(0,.5,(batch,1,5))
    ramp = np.linspace(-1,1,steps)[None,:,None]*rng.normal(0,.4,(batch,1,5))
    return innovation+offset+ramp


def inadmissible_gain_boundaries(parameters,sequence):
    """Negative control outside the model: one effective Call gain is negative.

    Every boundary step and full-law transition is otherwise legal. This
    helper supplies only its boundary path to the compiler; no observations
    are accepted by the compiler API.
    """
    grid = oracle.Grid()
    batch,steps,_ = sequence.shape
    b = np.broadcast_to(oracle.LOW+oracle.SPAN*oracle._sigmoid(parameters["initial_boundary"]),(batch,8)).copy()
    boundaries = [b.copy()]
    active = oracle.deposit(b,grid=grid)
    age,escape = np.zeros((batch,8,grid.age_cells)),np.zeros((batch,8))
    links = np.zeros((8,8));np.fill_diagonal(links,parameters["links"][:8])
    links[4:,:4] = parameters["links"][8:].reshape(4,4)
    gains = np.logaddexp(0.,parameters["raw_gains"])*np.array([-1.,1.])
    gains[0,0] = abs(gains[0,0])
    for step in range(steps):
        ca,psi,amp,cage,rage = oracle._phase_fields(b,"qvi",grid)
        call = np.einsum("bng,g->bn",active,ca)+np.sum(age*cage,axis=-1)
        risk = amp*np.einsum("bng,g->bn",active,psi)+np.sum(age*rage,axis=-1)
        obs = np.stack((call,risk),axis=-1)
        drive = np.broadcast_to(parameters["bias"],(batch,8)).copy()
        drive[:,:4] += sequence[:,step]@parameters["input"].T
        drive += np.sum(gains*obs,axis=-1)+(2*(b-oracle.LOW)/oracle.SPAN-1)@links.T
        target = oracle.LOW+oracle.SPAN*oracle._sigmoid(drive)
        velocity = oracle.RELAXATION*(target-b)
        active,age,escape,_ = oracle.law_step_dense(active,age,escape,b,velocity,grid=grid)
        b = b+grid.dt*velocity
        boundaries.append(b.copy())
    return np.stack(boundaries,axis=1)


def main():
    began = time.perf_counter()
    out = HERE/"qualification"
    out.mkdir(exist_ok=False)
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    rng = np.random.default_rng(protocol["seed"])
    teacher = teacher_parameters(rng)
    train_x = inputs(rng,24,32)
    generation_start = time.perf_counter()
    target,target_b,target_law = trajectory_from_replay(teacher,train_x)
    generation_seconds = time.perf_counter()-generation_start
    np.savez_compressed(out/"TARGETS.npz",inputs=train_x,boundaries=target_b,target_logits=target["logits"])
    np.savez_compressed(out/"TEACHER_FOR_VERIFICATION_ONLY.npz",**teacher)
    # Deliberately do not supply a prior or any teacher field/parameter.
    compiled = compile_parameters(train_x,target_b,target["logits"])
    candidate = compiled["parameters"]
    np.savez_compressed(out/"COMPILED_PARAMETERS.npz",**candidate)
    np.savez_compressed(out/"RECONSTRUCTED_LAW.npz",laws=compiled["reconstructed"]["laws"],
                        observations=compiled["reconstructed"]["observations"],
                        features=compiled["reconstructed"]["features"])
    parameter_error = {key:float(abs(candidate[key]-teacher[key]).max()) for key in teacher}
    reconstruction = dict(law=float(abs(compiled["reconstructed"]["laws"]-target_law).max()),
                          observations=float(abs(compiled["reconstructed"]["observations"]-target["trace"]["observations"]).max()))
    coverage = {key:dict(written=candidate[key].size,
                        nonzero_vs_zero_reference=int(np.count_nonzero(candidate[key])),
                        maximum_teacher_error=parameter_error[key]) for key in candidate}
    holdouts = []
    for shape in protocol["holdout_contexts"]:
        x = inputs(rng,shape["sequences"],shape["steps"])
        start = time.perf_counter()
        expected,expected_b,expected_law = trajectory_from_replay(teacher,x)
        teacher_seconds = time.perf_counter()-start
        start = time.perf_counter()
        actual,actual_b,actual_law = trajectory_from_replay(candidate,x)
        replay_seconds = time.perf_counter()-start
        errors = dict(boundaries=float(abs(expected_b-actual_b).max()),
                      full_law=float(abs(expected_law-actual_law).max()),
                      observations=float(abs(expected["trace"]["observations"]-actual["trace"]["observations"]).max()),
                      logits=float(abs(expected["logits"]-actual["logits"]).max()),
                      mass_error=float(actual["maximum_mass_error"]))
        holdouts.append(dict(**shape,errors=errors,teacher_generation_seconds=teacher_seconds,
                             autonomous_replay_seconds=replay_seconds))
        np.savez_compressed(out/f"HOLDOUT_{shape['steps']}.npz",inputs=x,
                            target_boundaries=expected_b,actual_boundaries=actual_b,
                            target_logits=expected["logits"],actual_logits=actual["logits"])
    failures = []

    def expect(name,x,b,logits,code):
        start = time.perf_counter()
        try:
            compile_parameters(x,b,logits)
        except CompilationRejected as error:
            failures.append(dict(name=name,rejected=True,code=error.code,expected_code=code,
                                 expected_reason=error.code==code,details=error.details,
                                 seconds=time.perf_counter()-start))
        else:
            failures.append(dict(name=name,rejected=False,expected_code=code,expected_reason=False,
                                 seconds=time.perf_counter()-start))

    bad_x = train_x.copy();bad_x[0,0,0] = np.nan
    expect("nonfinite_input",bad_x,target_b,target["logits"],"invalid_inputs")
    expect("wrong_boundary_shape",train_x,target_b[:,:-1],target["logits"],"invalid_boundaries")
    bad_b = target_b.copy();bad_b[0,1,0] = oracle.LOW
    expect("boundary_box",train_x,bad_b,target["logits"],"boundary_domain")
    bad_b = target_b.copy();bad_b[0,0,0] += 1e-4
    expect("sample_specific_initial_boundary",train_x,bad_b,target["logits"],"incompatible_initial_boundary")
    bad_b = target_b.copy();bad_b[0,1,0] = bad_b[0,0,0]+.02
    expect("impossible_inverse_target",train_x,bad_b,target["logits"],"target_speed_domain")
    zero_x = np.zeros_like(train_x)
    start = time.perf_counter()
    zero_target,zero_b,_ = trajectory_from_replay(teacher,zero_x)
    zero_generation_seconds = time.perf_counter()-start
    expect("rank_deficient_controller",zero_x,zero_b,zero_target["logits"],"rank_deficient")
    expect("rank_deficient_head",np.repeat(train_x[:1],24,axis=0),np.repeat(target_b[:1],24,axis=0),
           np.repeat(target["logits"][:1],24,axis=0),"rank_deficient")
    noisy_logits = target["logits"].copy();noisy_logits[0,0] += .01
    expect("inconsistent_logits",train_x,target_b,noisy_logits,"excessive_residual")
    start = time.perf_counter()
    illegal_gain_b = inadmissible_gain_boundaries(teacher,train_x)
    illegal_generation_seconds = time.perf_counter()-start
    expect("negative_effective_call_gain",train_x,illegal_gain_b,target["logits"],"nonpositive_gain")

    gates = protocol["qualification_gates"]
    passed = (max(parameter_error.values())<=gates["maximum_parameter_recovery_error"]
              and reconstruction["law"]<=gates["forced_reconstruction_vs_teacher_law"]
              and reconstruction["observations"]<=gates["forced_reconstruction_vs_teacher_observations"]
              and sum(v["written"] for v in coverage.values())==166
              and all(row["expected_reason"] for row in failures))
    for row in holdouts:
        e = row["errors"]
        passed &= (e["boundaries"]<=gates["holdout_boundary_error"] and
                   e["full_law"]<=gates["holdout_full_law_error"] and
                   e["logits"]<=gates["holdout_logit_error"] and e["mass_error"]<=gates["mass_error"])
    sources = ("compiler.py","qualify.py","PROTOCOL.json","upstream/numpy_oracle.py","upstream/neuron.py")
    result = dict(success=bool(passed),protocol=protocol,compiler_received=["inputs","boundaries","target_logits"],
                  compiler_received_teacher_parameters=False,compiler_received_teacher_observations=False,
                  parameter_recovery_error_by_group=parameter_error,parameter_coverage=coverage,
                  reconstruction_vs_teacher=reconstruction,compilation=compiled["diagnostics"],holdouts=holdouts,
                  negative_controls=failures,
                  timing_seconds=dict(teacher_target_generation=generation_seconds,
                                      zero_input_negative_target_generation=zero_generation_seconds,
                                      illegal_gain_negative_target_generation=illegal_generation_seconds,
                                      total_qualification=time.perf_counter()-began),
                  source_sha256={name:digest(HERE/name) for name in sources},
                  artifact_sha256={p.name:digest(p) for p in sorted(out.glob("*.npz"))})
    (out/"RESULTS.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(dict(success=bool(passed),parameter_error=parameter_error,
                         controller_conditions=[r["condition_number"] for r in compiled["diagnostics"]["systems"]],
                         compile_seconds=compiled["diagnostics"]["timing_seconds"],
                         reconstruction=reconstruction,holdouts=holdouts,
                         rejections=[dict(name=r["name"],code=r.get("code"),passed=r["expected_reason"]) for r in failures],
                         seconds=result["timing_seconds"]),indent=2),flush=True)
    if not passed:
        raise ArithmeticError("Conditional temporal compilation qualification failed")


if __name__=="__main__":
    main()
