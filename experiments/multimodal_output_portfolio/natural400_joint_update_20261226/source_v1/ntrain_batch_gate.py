"""New initial-owner N8 versus four N2 compatibility; no old model replay claim."""
import math
import struct
import numpy as np

ATOL=1e-10
RTOL=1e-10
SCALAR_ATOL=1e-12
STATE=("boundary","active","age","escape")

def views(tree):
    node=tree.nodes[()]
    result={"encoded":tree.input_tape.output,"readout":node.readout_tape.output}
    result.update((name,a) for name,a in zip(STATE,node.state.arrays()))
    result.update(("head"+str(i),a) for i,a in enumerate(node.head_tape.outputs))
    return result

def run(m,original,full,microbatches,pooled,*,label,require_micro):
    m.case=label
    fresh=full.generated.tree
    if (fresh.owner.identity!=original.owner.identity or not fresh.static
        or full.generated.indices!=original.observations.indices):
        raise ValueError("Only initial theta_B and original N8 observations for this gate")
    expected={"encoded":original.input_output,"readout":original.root_features,
              **original.root_state,**{"head"+str(i):a for i,a in enumerate(original.root_head_outputs)}}
    fresh_values=views(fresh);rows=[]
    def compare(group,left,right):
        nonlocal rows
        for name in expected:
            a,b=left[name],right[name]
            if a.shape!=b.shape or a.dtype!=b.dtype or not np.isfinite(a).all() or not np.isfinite(b).all():
                raise ValueError("Batch comparison finite F64 layout differs")
            m.arithmetic("batch_word_comparison_attempted")
            error=np.abs(a-b);bound=ATOL+RTOL*np.maximum(np.abs(a),np.abs(b))
            row={"group":group,"name":name,"shape":list(a.shape),
                "coordinates":int(a.size),"bitwise_equal":a.tobytes()==b.tobytes(),
                "max_absolute":float(error.max(initial=0)),
                "max_scaled":float(np.max(error/bound,initial=0)),"passed":bool(np.all(error<=bound))}
            m.keep("batch_comparison_"+group+"_"+name,{"left":a,"right":b,"return":row})
            rows.append(row);m.arithmetic("batch_word_comparison_returned")
    compare("original_to_N8",expected,fresh_values)
    payloads=[]
    old=original.emissions[()];now=full.generated.emissions[()]
    for row in range(8):
        for mode in range(4):
            payloads.append({"comparison":"original_to_N8","row":row,"mode":mode,
                "passed":old[row]["payloads"][mode]==now[row]["payloads"][mode]})
    gross=[]
    for i,item in enumerate(full.scores["exact_hard_scores"][()]):
        gross.append(item["gross_quality"]==original.score_tree["exact_hard_scores"][()][i]["gross_quality"])
    scalars=[{"name":"original_CE_to_N8","expected":original.historical_ce,
              "actual":full.objective.external_ce},
             {"name":"original_NDU_to_N8","expected":original.historical_ndu,
              "actual":full.objective.recursive_ndu}]
    if require_micro:
        if type(microbatches) is not tuple or len(microbatches)!=4:raise ValueError("Four initial N2 evaluations")
        joined={name:np.concatenate([views(x.generated.tree)[name] for x in microbatches],axis=0)
                for name in expected}
        compare("N8_to_N2",fresh_values,joined)
        emitted=tuple(row for batch in microbatches for row in batch.generated.emissions[()])
        scores=tuple(row for batch in microbatches for row in batch.scores["exact_hard_scores"][()])
        for row in range(8):
            gross.append(scores[row]["gross_quality"]==full.scores["exact_hard_scores"][()][row]["gross_quality"])
            for mode in range(4):
                payloads.append({"comparison":"N8_to_N2","row":row,"mode":mode,
                    "passed":now[row]["payloads"][mode]==emitted[row]["payloads"][mode]})
        scalars.extend({"name":"N8_to_N2_"+which,"expected":getattr(full.objective,which),
                        "actual":pooled[which]} for which in ("recursive_ndu","external_ce"))
    for row in scalars:
        row.update(absolute_error=abs(row["actual"]-row["expected"]),
                   bitwise_equal=struct.pack("<d",row["actual"])==struct.pack("<d",row["expected"]))
        row["passed"]=all(math.isfinite(row[k]) for k in ("expected","actual")) and row["absolute_error"]<=SCALAR_ATOL
    evidence={"array_comparisons":rows,"payloads":payloads,"gross_equal":gross,"scalars":scalars,
        "owner_identity":fresh.owner.identity,"input_indices":full.generated.indices,
        "initial_owner_only":True,"all_updated_parameter_batch_equivalence_claimed":False,
        "atol":ATOL,"rtol":RTOL,"scalar_atol":SCALAR_ATOL}
    m.keep(label+"_complete_before_assert",evidence)
    if not(all(r["passed"] for r in rows+payloads+scalars) and all(gross)):
        raise AssertionError("Frozen initial-owner N8/N2 or original-byte compatibility failed")
    return evidence
