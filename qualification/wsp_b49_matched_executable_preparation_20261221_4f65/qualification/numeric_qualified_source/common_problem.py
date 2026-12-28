"""Load immutable shared inputs and create the single permitted stored endpoint."""
from fractions import Fraction as F
import json
import math
import struct
import exact_numeric as exact
import f32_box_projection as grid
import matched_core as core
import matched_io as io


def load(protocol, np):
    common = json.loads(io.checked(protocol["common_metadata"]))
    io.need(common["training_shape"] == [2271,49] and common["eta"] == "1/2"
            and common["original_full196_R4_squared_limit"] == "16", "fixed shared B49 problem")
    def array(name, shape):
        raw = io.checked(common["arrays"][name])
        value = np.frombuffer(raw,dtype="<f8").reshape(shape)
        io.need(not value.flags.writeable and value.flags.c_contiguous, "immutable common array")
        return value
    problem = core.Problem(H=array("H.f64le",(2271,49)),lower=array("LOWER.f64le",(2271,)),
        upper=array("UPPER.f64le",(2271,)),start=array("START.f64le",(49,)),center=array("CENTER_R.f64le",(49,)),
        box_lo=array("BOX_LOWER.f64le",(49,)),box_hi=array("BOX_UPPER.f64le",(49,)),radius=common["radius"])
    core.validate(problem,np)
    io.need(struct.pack("<d",problem.radius).hex()==common["radius_f64le_hex"], "common radius word")
    return problem,common


def store_once(parent_raw, reference_raw, parameters, progress):
    """One integrated RN32/inward-box storage pass, then independent full196 R4.

    Does not search for a second rounding, move radially, or accept by quality.
    Returns checkpoint bytes even if the independent radius gate rejects them.
    """
    head,parent_words=exact.tensors(parent_raw)
    reference,_=exact.tensors(reference_raw)
    io.need(len(parameters)==49 and all(math.isfinite(float(x)) for x in parameters), "49 finite terminal F64 parameters")
    original_b_words=parent_words["network.w2"][576:]+parent_words["network.b2"][12:]
    records=[];words=[]
    for index,value in enumerate(parameters):
        progress("storage_coordinate_started",index)
        record=grid.project_coordinate(int.from_bytes(original_b_words[4*index:4*index+4],"little"),F(1,2),F.from_float(float(value)))
        io.need(record["parent"]==head[3][index], "independent parent decoder agreement")
        records.append(exact.clean({"coordinate":index,**record}))
        words.append(record["stored_word"].to_bytes(4,"little"))
        progress("storage_coordinate_completed",index)
    candidate=bytearray(parent_raw)
    candidate[17384:17576]=b"".join(words[:48]);candidate[17588:17592]=words[48]
    candidate=bytes(candidate)
    stored,_=exact.tensors(candidate)
    allowed=set(range(17384,17576))|set(range(17588,17592))
    io.need(all(a==b for index,(a,b) in enumerate(zip(parent_raw,candidate,strict=True)) if index not in allowed), "every non-B byte unchanged")
    io.need(stored[:3]==head[:3], "all 147 Q parameters fixed")
    radius2=sum(((a-b)**2 for first,second in zip(stored,reference,strict=True)
                 for a,b in zip(first,second,strict=True)),F(0))
    parent_delta2=sum(((a-b)**2 for a,b in zip(stored[3],head[3],strict=True)),F(0))
    eta=max(abs(a-b) for a,b in zip(stored[3],head[3],strict=True))
    geometry={"full196_to_independent_R_squared":str(radius2),"full196_R4_squared_limit":"16",
              "parent_B49_delta_squared":str(parent_delta2),"parent_B49_delta_Linf":str(eta),
              "R4_pass":radius2<=16,"eta_half_pass":eta<=F(1,2),"non_B_bytes_unchanged":True,
              "Q147_unchanged":True,"storage_passes":1,"RN32_queries":49,
              "clipped_coordinates":sum(x["clipped"] for x in records),
              "box_nearest_grid_rule":True,"box_ball_joint_nearest_projection_claimed":False}
    geometry["geometry_pass"]=geometry["R4_pass"] and geometry["eta_half_pass"]
    return candidate,geometry,records
