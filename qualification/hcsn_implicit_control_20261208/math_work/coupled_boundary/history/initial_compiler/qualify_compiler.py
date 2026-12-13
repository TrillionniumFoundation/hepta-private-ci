"""Conditional compilation and independent replay of new QVI hidden weights."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import compiler
from layer import Layer
import oracle
from qualify import fixture
from tight_bounds import TightLayer


HERE=Path(__file__).resolve().parent


def convert(v):
    if isinstance(v,np.ndarray):return v.tolist()
    if isinstance(v,(np.integer,np.floating)):return v.item()
    if isinstance(v,dict):return {k:convert(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [convert(x) for x in v]
    return v


def context(rng,layer):
    return {"inputs":rng.uniform(-1.2,1.2,2),
            "laws":tuple(rng.dirichlet(np.full(n,2.)) for n in layer.state_sizes)}


def predict(layer,program,ctx):
    return compiler.evaluate(layer,program,ctx["inputs"],ctx["laws"])


def independent(layer,program,ctx):
    _,gains,links=program.expand()
    floors=np.array([c.minimum_cost for c in layer.cells])
    return oracle.solve(layer.cells,program.drive(ctx["inputs"]),ctx["laws"],gains,links,floors)


def qualify():
    started=time.perf_counter()
    rng=np.random.default_rng(2026120803)
    old_layer,initial_gains,_=fixture()
    layer=TightLayer(old_layer.cells)
    drive=np.array([[.2,.9,-.4],[-.4,-.3,.8],[.3,0.,0.],[-.2,0.,0.]])
    links=np.array([[.03,0.,0.,0.],[0.,-.02,0.,0.],[.1,-.08,.02,0.],[-.06,.12,0.,-.01]])
    original=compiler.from_expanded(drive,initial_gains,links)
    weights=np.array([1.,1.,1.4,1.4]);budget=.75
    assert np.max(compiler.weighted_row_bounds(layer,original,weights))<budget
    clocks={}

    tick=time.perf_counter()
    retention=[context(rng,layer) for _ in range(2)]
    for ctx in retention:ctx["control"]=predict(layer,original,ctx)["control"]
    clocks["old_retention_target_acquisition_seconds"]=time.perf_counter()-tick

    tick=time.perf_counter()
    retention_design=np.stack([compiler.design_context(layer,c["inputs"],c["laws"],c["control"])[0] for c in retention])
    source_rows=original.rows.copy();retention_rank=[]
    for i in range(4):
        A=retention_design[:,i,:]
        retention_rank.append(int(np.linalg.matrix_rank(A)))
        null=np.eye(6)-np.linalg.pinv(A,rcond=1e-12)@A
        direction=null@rng.normal(size=6)
        direction/=np.linalg.norm(direction)
        source_rows[i]+=.03*direction
    source=compiler.Program(source_rows)
    if np.max(compiler.weighted_row_bounds(layer,source,weights))>=budget:
        raise AssertionError("Predeclared source edit left its contraction budget")
    clocks["admissible_source_program_construction_seconds"]=time.perf_counter()-tick

    tick=time.perf_counter()
    targets=[context(rng,layer) for _ in range(8)]
    for ctx in targets:ctx["control"]=predict(layer,source,ctx)["control"]
    clocks["new_target_acquisition_seconds"]=time.perf_counter()-tick
    combined=retention+targets

    tick=time.perf_counter()
    systems=[compiler.design_context(layer,c["inputs"],c["laws"],c["control"]) for c in combined]
    designs=np.stack([s[0] for s in systems]);preactivation=np.stack([s[1] for s in systems])
    clocks["target_value_field_and_design_seconds"]=time.perf_counter()-tick
    tick=time.perf_counter()
    compiled=compiler.project_design(layer,original,designs,preactivation,weights,
                                     contraction_budget=budget,maximum_change=.2)
    clocks["four_linear_projections_and_domain_checks_seconds"]=time.perf_counter()-tick
    candidate=compiled["program"]
    weight_error=float(np.max(abs(candidate.rows-source.rows)))
    assert weight_error<=3e-8
    assert compiled["per_row_rank"]==[6]*4

    cold_rng=np.random.default_rng(2026120804)
    cold=[context(cold_rng,layer) for _ in range(12)]
    replay=[]
    tick=time.perf_counter()
    for group,contexts,reference_program in (("retention",retention,original),
                                             ("requested_targets",targets,source),
                                             ("independent_inputs_and_laws",cold,source)):
        for index,ctx in enumerate(contexts):
            expected=predict(layer,reference_program,ctx)
            actual=independent(layer,candidate,ctx)
            control_error=float(np.max(abs(expected["control"]-actual["control"])))
            boundary_error=float(np.max(abs(expected["boundary"]-actual["boundary"])))
            assert max(control_error,boundary_error)<=3e-9
            replay.append({"group":group,"index":index,"inputs":ctx["inputs"],"laws":ctx["laws"],
                           "reference_control":expected["control"],"compiled_control":actual["control"],
                           "reference_boundary":expected["boundary"],"compiled_boundary":actual["boundary"],
                           "max_control_error":control_error,"max_boundary_error":boundary_error})
    clocks["independent_replay_with_reference_forward_seconds"]=time.perf_counter()-tick

    # Fully spanning retention fixes every row and can prohibit a requested edit.
    full_retention=[context(rng,layer) for _ in range(12)]
    for ctx in full_retention:ctx["control"]=predict(layer,original,ctx)["control"]
    full_design=np.stack([compiler.design_context(layer,c["inputs"],c["laws"],c["control"])[0] for c in full_retention])
    full_ranks=[int(np.linalg.matrix_rank(full_design[:,i,:])) for i in range(4)]
    assert full_ranks==[6]*4
    refusals=[]
    checks=[("full_rank_retention_conflict",lambda:compiler.compile_targets(
        layer,original,full_retention+[targets[0]],weights,contraction_budget=budget)),
            ("edit_size_budget",lambda:compiler.project_design(
                layer,original,designs,preactivation,weights,contraction_budget=budget,maximum_change=1e-8))]
    unsafe_rows=original.rows.copy();unsafe_rows[0,3]=2/layer.value_control_bounds[0,0]
    identity_design=np.stack([np.tile(np.eye(6)[j],(4,1)) for j in range(6)])
    checks.append(("unsafe_equality_candidate",lambda:compiler.project_design(
        layer,original,identity_design,unsafe_rows.T,weights,contraction_budget=budget)))
    for name,fn in checks:
        try:fn()
        except compiler.CompilationRefused as error:refusals.append({"case":name,"reason":str(error)})
        else:raise AssertionError("Required refusal did not occur: "+name)

    # New bound expands a declared small-delay gain domain; equations unchanged.
    short_cells=[replace(c,contract=replace(c.contract,delay=.05),
                         refractory_remaining=np.array([.05/3,2*.05/3,.05])) for c in layer.cells]
    loose=Layer(short_cells);tight=TightLayer(short_cells)
    risk_gains=np.zeros((4,2));risk_gains[:,1]=.4/tight.value_control_bounds[:,1]
    empty_links=np.zeros((4,4))
    old_rejection=None
    try:loose.domain(risk_gains,empty_links)
    except ValueError as error:old_rejection=str(error)
    assert old_rejection is not None
    admitted=tight.domain(risk_gains,empty_links)
    laws=tuple(np.full(n,1/n) for n in tight.state_sizes)
    fixed_drive=np.array([.5,.2,-.2,.8])
    actual=tight.solve(fixed_drive,laws,risk_gains,empty_links)
    reference=oracle.solve(short_cells,fixed_drive,laws,risk_gains,empty_links,
                           np.array([c.minimum_cost for c in short_cells]))
    tight_error=float(np.max(abs(actual["control"]-reference["control"])))
    assert tight_error<3e-10
    tight_witness={"delay":.05,"old_risk_control_bounds":loose.value_control_bounds[:,1],
                   "new_risk_control_bounds":tight.value_control_bounds[:,1],
                   "old_domain_rejection":old_rejection,"new_contraction":admitted["contraction"],
                   "independent_primal_error":tight_error,"risk_gains":risk_gains[:,1]}

    program_path=HERE/"COMPILED_QVI_PROGRAM.npz"
    with program_path.open('xb') as stream:
        np.savez_compressed(stream,rows=candidate.rows,schema=np.array("hcsn.qvi-compact-2plus2.v1"))
    with np.load(program_path,allow_pickle=False) as data:
        assert np.array_equal(data["rows"],candidate.rows)
    compiled_info={k:v for k,v in compiled.items() if k!="program"}
    changed_groups={"lower_input_and_bias":int(np.count_nonzero(abs(candidate.rows[:2,:3]-original.rows[:2,:3])>1e-12)),
                    "lower_own_value_gains":int(np.count_nonzero(abs(candidate.rows[:2,3:5]-original.rows[:2,3:5])>1e-12)),
                    "lower_self_boundary":int(np.count_nonzero(abs(candidate.rows[:2,5]-original.rows[:2,5])>1e-12)),
                    "upper_bias":int(np.count_nonzero(abs(candidate.rows[2:,0]-original.rows[2:,0])>1e-12)),
                    "upper_own_value_gains":int(np.count_nonzero(abs(candidate.rows[2:,1:3]-original.rows[2:,1:3])>1e-12)),
                    "upper_boundary_links":int(np.count_nonzero(abs(candidate.rows[2:,3:6]-original.rows[2:,3:6])>1e-12))}
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (HERE/"compiler.py",HERE/"qualify_compiler.py",HERE/"COMPILER_PROTOCOL.md",
                      HERE/"tight_bounds.py",HERE/"layer.py",HERE/"oracle.py",HERE/"qualify.py",program_path)}
    return {"schema":"hcsn.qvi-hidden-compiler.v1","status":"PASS","source_hashes":hashes,
            "scope":"Conditional targets; fixed-law same-step layer; 24 compact internal parameters; no task-target learning",
            "summary":{"compiled_parameters":24,"retention_contexts":2,"requested_contexts":8,"fresh_contexts":12,
                       "maximum_preactivation_residual":compiled["maximum_preactivation_residual"],
                       "maximum_weight_recovery_error":weight_error,
                       "maximum_control_replay_error":max(r["max_control_error"] for r in replay),
                       "maximum_boundary_replay_error":max(r["max_boundary_error"] for r in replay),
                       "maximum_weighted_row_bound":float(max(compiled["weighted_row_bounds"])),
                       "changed_parameter_groups":changed_groups,"elapsed_seconds":time.perf_counter()-started},
            "cost_accounting":clocks,"retention_design_rank":retention_rank,
            "full_retention_design_rank":full_ranks,"original_program":original.rows,
            "conditional_source_program":source.rows,"compiled_program":candidate.rows,
            "linear_systems":{"design":designs,"preactivation":preactivation},
            "compile_report":compiled_info,"independent_replay":replay,
            "refused_cases":refusals,"tighter_bound_witness":tight_witness}


if __name__=="__main__":
    path=HERE/"COMPILER_RESULTS.json"
    if path.exists():raise SystemExit("Refusing to overwrite COMPILER_RESULTS.json")
    result=convert(qualify())
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result["summary"],indent=2))
    print(json.dumps(result["cost_accounting"],indent=2))
