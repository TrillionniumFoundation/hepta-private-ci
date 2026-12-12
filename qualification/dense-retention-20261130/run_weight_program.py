"""Fixed native weight-row program, with a separate source of final examples.

The grid and development gate are unchanged after UCI input-only validation.
Final predictions are made only for one selected candidate and fixed controls.
"""
import argparse
import csv
import io
import json
from pathlib import Path
import sys
import time

from run_public_digits import digest, native_child, native_eval, read_source, save

NUMERATORS = [2, 3, 4, 6]
OFFSETS = [0, 1_677_722, 3_355_443, 5_033_165]
FINAL_SHA = "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd"

def run(args):
    started = time.perf_counter()
    root = args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    for name in ("commands","edits","evaluations"):
        (root/name).mkdir()
    previous = args.previous.resolve()
    parent, learned = (previous/"fits"/name/"artifact.json" for name in ("parent","weight-0"))
    final_raw = args.final_csv.read_bytes()
    if digest(final_raw) != FINAL_SHA:
        raise ValueError("official final source differs")
    protocol = dict(
        schema="hepta.digits-native-weight-program-protocol.v1",
        hypothesis="preserve old logits exactly, calibrate imported new action rows, still test full ten-way argmax retention",
        preserved_parent_rows=[0,1,2,3,4,10,11],imported_child_rows=[5,6,7,8,9],
        scale_numerators=NUMERATORS,scale_denominator=2,subtract_offsets_q24=OFFSETS,q24_scale=1<<24,
        rounding="integer ties away from zero; offsets are fixed integers; native parameter/output bounds reject, never clip",
        selection="eligible iff zero parent-correct old-development regressions AND new-development accuracy >=0.8; maximize new correct, then minimize L1 parameter delta from parent, then numerator, then offset",
        development="reuse V1 development; hypothesis proposed after observing V1 failure; no fresh-dev claim",
        final_source_sha256=FINAL_SHA,
        final_split="all UCI optdigits.tra, excluding any pixels in all 1797 prior source rows; internal identical-label duplicate pixels keep first; conflicting labels refuse",
        final_gate="zero parent-correct old-final regressions AND new-final accuracy >=0.8; never reselect",
        final_policy="if no eligible candidate, do not score final; else score only parent, original learned child control, and selected output",
        source_artifacts={name:digest(path.read_bytes()) for name,path in (("parent",parent),("auxiliary_child",learned))},
        previous_records={name:digest((previous/name).read_bytes()) for name in ("PROTOCOL.json","SPLIT_INDICES.json","RESULT.json")},
        binaries={str(p.resolve()):digest(p.read_bytes()) for p in (args.compare,args.editor)},
        runner_sha256=digest(Path(__file__).read_bytes()),
        runtime=dict(python=sys.version),
        cost_scope="editor uses an already fitted source; original parent/child fit, unsuccessful V1 candidates, grid attempts and evaluations are additional costs",
        scope="fixed public benchmark, official separate writer groups but no row-level authenticated writer identity; no authentic agent users, adoption or reward")
    save(root/"PROTOCOL.json",protocol)
    development=previous/"development.json"
    save(root/"FROZEN_INPUTS.json",dict(previous_development_sha256=digest(development.read_bytes()),
                                     final_source_sha256=FINAL_SHA,
                                     source_references="https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7705"))
    old_dev=native_eval(root,args.compare,"parent-development",parent,development)
    if old_dev.get("refused"):
        raise RuntimeError("parent evaluation refused")
    original={p["index"]:p for p in old_dev["retention"]["predictions"]}
    control=native_eval(root,args.compare,"full-child-development",learned,development)
    attempts=[]
    for numerator in NUMERATORS:
        for offset in OFFSETS:
            name=f"scale-{numerator}-offset-{offset}"
            directory=root/"edits"/name
            code=native_child(root,name,[args.editor,parent,learned,numerator,offset,directory])
            attempt=dict(name=name,numerator=numerator,offset_q24=offset,edit_exit=code,eligible=False)
            if code==0:
                receipt=json.loads((directory/"RESULT.json").read_bytes())
                score=native_eval(root,args.compare,name+"-development",directory/"artifact.json",development)
                attempt.update(editor=receipt,development=score)
                if not score.get("refused"):
                    lost=sum(original[p["index"]]["predicted"] == p["actual"] and p["predicted"] != p["actual"]
                             for p in score["retention"]["predictions"])
                    attempt.update(old_regressions=lost,eligible=lost==0 and score["heldout"]["accuracy"]>=.8)
            attempts.append(attempt)
            save(root/(name+"-ATTEMPT.json"),attempt)
    eligible=[a for a in attempts if a["eligible"]]
    chosen=min(eligible,key=lambda a:(-a["development"]["heldout"]["correct"],
        int(a["editor"]["l1_parameter_delta_q24"]),a["numerator"],a["offset_q24"])) if eligible else None
    selection=dict(selected=chosen["name"] if chosen else None,
        eligible_names=[a["name"] for a in eligible],
        status="selected_by_development" if chosen else "no_eligible_candidate",
        attempts_sha256={a["name"]:digest((root/(a["name"]+"-ATTEMPT.json")).read_bytes()) for a in attempts})
    save(root/"SELECTION.json",selection)
    final={}
    gate=dict(passed=False,reason="no eligible candidate; new final unscored")
    if chosen:
        previous_pixels={tuple(row[:64]) for row in read_source(args.source_gzip)}
        values=[[int(value) for value in row] for row in csv.reader(io.StringIO(final_raw.decode()))]
        if len(values)!=3823 or any(len(row)!=65 or any(p<0 or p>16 for p in row[:64]) or row[-1] not in range(10) for row in values):
            raise ValueError("invalid UCI final dimensions or values")
        seen={}
        accepted=[]
        excluded=[]
        for index,row in enumerate(values):
            pixels=tuple(row[:64])
            if pixels in seen and seen[pixels]!=row[-1]:
                raise ValueError("contradictory labels for identical final pixels")
            if pixels in previous_pixels or pixels in seen:
                excluded.append(index)
            else:
                accepted.append(dict(index=index,pixels=list(pixels),label=row[-1]))
            seen[pixels]=row[-1]
        if not accepted:
            raise ValueError("empty independent final")
        save(root/"FINAL_SOURCE_OVERLAP.json",dict(excluded_row_indices=excluded,accepted_rows=len(accepted),
            final_namespace="UCI optdigits.tra zero-based rows, distinct from sklearn row IDs"))
        data=root/"fresh-final.json"
        save(data,dict(heldout=[row for row in accepted if row["label"]>=5],
                       retention=[row for row in accepted if row["label"]<5]))
        for name,artifact in (("parent",parent),("full-child",learned),
                              ("selected",root/"edits"/chosen["name"]/"artifact.json")):
            final[name]=native_eval(root,args.compare,name+"-fresh-final",artifact,data)
        if any(result.get("refused") for result in final.values()):
            gate=dict(passed=False,reason="native final evaluation refused",selection_changed_after_final=False)
        else:
            old={p["index"]:p for p in final["parent"]["retention"]["predictions"]}
            lost=sum(old[p["index"]]["predicted"] == p["actual"] and p["predicted"] != p["actual"]
                     for p in final["selected"]["retention"]["predictions"])
            new=final["selected"]["heldout"]
            gate=dict(passed=lost==0 and new["accuracy"]>=.8,old_final_regressions=lost,
                old_final_rows=final["selected"]["retention"]["rows"],new_final_correct=new["correct"],
                new_final_rows=new["rows"],selection_changed_after_final=False)
    result=dict(schema="hepta.digits-native-weight-program-result.v1",protocol=protocol,
        selection=selection,final_gate=gate,attempts=attempts,final=final,
        original_dev=old_dev,full_child_dev_control=control,complete_wall_seconds=time.perf_counter()-started)
    save(root/"RESULT.json",result)
    print(json.dumps(dict(selection=selection,final_gate=gate,
        development=[dict(name=a["name"],eligible=a["eligible"],old_regressions=a.get("old_regressions"),
            new_correct=a.get("development",{}).get("heldout",{}).get("correct")) for a in attempts]),indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("compare","editor","previous","source-gzip","final-csv","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
