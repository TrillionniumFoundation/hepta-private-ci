"""Input-only single position and authenticated actual8 row adapter."""
from fractions import Fraction as Q
from hashlib import sha256
import natural400_core as core
from natural400_bank import Observations
from nhp_contract import INDICES
from text_replace_cohort import Row, observed_missing, admit_rows

def select_position(batch, baseline):
    if type(batch) is not Observations:
        raise TypeError("Original complete Observations")
    baseline.validate();batch.validate()
    if (batch.split!="train" or batch.indices!=INDICES
            or batch.identity!=baseline.observations_identity
            or tuple(p.identity for p in batch.packets)!=baseline.packet_identities):
        raise ValueError("Original ordered C training observations only")
    rows=[];common=None
    for i,packet in enumerate(batch.packets):
        memory=packet.memories[0]
        missing=observed_missing(memory.raw)
        if memory.mode!=0 or tuple(memory.values)!=tuple(memory.raw) or missing!=memory.missing:
            raise ValueError("Original input-only byte mask differs")
        chars=[];offset=0
        for index,ch in enumerate(memory.raw.decode("utf-8","strict")):
            raw=ch.encode("utf-8")
            if offset in missing:
                if len(raw)!=1 or raw!=b"_":raise ValueError("Editable observed span is not one ASCII byte")
                chars.append({"character_index":index,"byte_offset":offset,"byte_length":len(raw)})
            offset+=len(raw)
        common=set(missing) if common is None else common.intersection(missing)
        rows.append({"row":i,"bank_index":INDICES[i],"packet":packet.identity,
                     "observed":memory.raw,"missing_bytes":missing,"character_geometry":tuple(chars)})
    legal=tuple(sorted(common))
    if not legal:raise ValueError("No common missing byte position; no alternative target search")
    position=legal[0]
    return {"schema":"natural400.text-single-position.input-geometry.v1",
      "position":position,"rule":"smallest common missing BYTE offset, selected before generation/targets",
      "common_missing_bytes":legal,"rows":tuple(rows),"batch_identity":batch.identity,
      "position_search_using_targets":False,"eval_reads":0,
      "geometry_sha256":sha256(repr((batch.identity,tuple(rows),position)).encode()).hexdigest()}

def bind_rows(original,initial,batch,targets,geometry):
    tree=initial["tree"]
    if type(tree) is not core.Tree:raise TypeError("Actual live original Tree")
    original.validate();tree.validate();batch.validate()
    if (tree.owner.identity!=original.identity or not tree.static or set(tree.nodes)!={()}
            or len(tree.packets)!=8 or geometry["batch_identity"]!=batch.identity
            or tree.input_tape.embedding.tobytes()!=batch.embedding.tobytes()
            or tuple(p.identity for p in tree.packets)!=tuple(p.identity for p in batch.packets)):
        raise ValueError("Actual complete original static8 and prior geometry binding")
    if type(targets) is not tuple or len(targets)!=8:
        raise ValueError("Eight post-generation targets")
    scores=initial["scores"]
    if scores["tree_binding"]["core_tree_identity"]!=tree.identity:
        raise ValueError("Scoring belongs to another actual tree")
    rows=[];sources=[]
    for i,(packet,emitted,scored,target) in enumerate(zip(tree.packets,initial["emissions"][()],
                                                       scores["exact_hard_scores"][()],targets)):
        if (scored["observation_identity"]!=packet.identity
                or emitted["observation_identity"]!=packet.identity
                or scored["target_identity"]!=sha256(repr(target).encode("utf-8")).hexdigest()
                or geometry["rows"][i]["packet"]!=packet.identity):
            raise ValueError("Actual row packet/emission/target identities")
        quality=scored["quality"]["per_modality"]
        if (type(quality) is not tuple or len(quality)!=4 or any(type(q) is not Q for q in quality)
                or sum(quality,Q())/8+min(quality)/2!=scored["gross_quality"]):
            raise ValueError("All original exact modality qualities")
        fee=scored["fees"]
        if fee["mode"]!="static" or fee["depth"]!=0 or fee["abstract_path_units"]!=15:
            raise ValueError("Complete original static15 tariff")
        current=bytes(emitted["decoded"][0][1])
        if current!=emitted["payloads"][0]:raise ValueError("Original canonical text payload")
        row=Row(packet.memories[0].raw,current,bytes(target[0][1]),
                quality[0],quality[1:],fee["external_total_fee"])
        rows.append(row)
        sources.append({"row":i,"bank_index":INDICES[i],"packet":packet.identity,
          "emission":scored["emission_identity"],"target":scored["target_identity"],"fee":fee})
    rows=tuple(rows);masks=admit_rows(rows,geometry["position"])
    if masks!=tuple(row["missing_bytes"] for row in geometry["rows"]):
        raise ValueError("Post-generation rows differ from prior input-only geometry")
    return {"rows":rows,"source_rows":tuple(sources),"geometry":geometry,
            "owner_identity":original.identity,"tree_identity":tree.identity,
            "all_complete_features":tree.nodes[()].readout_tape.output,
            "actual_target_reads_here":0,"table_preparation_not_yet_called":True}
