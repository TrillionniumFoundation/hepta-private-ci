"""Eight independent exact labels at the one frozen shared position."""
from fractions import Fraction as Q
from hashlib import sha256
from text_replace_distance import ASCII,replacement_table
from text_replace_cohort import admit_rows

def label_rows(rows,position,*,call):
    if not callable(call):raise TypeError("Retained table-call interface required")
    masks=admit_rows(rows,position)
    if position!=1:raise ValueError("Only the pre-frozen text position")
    tables=[];predictions=[];labels=[]
    for i,row in enumerate(rows):
        table=call("shared_text_distance_table",replacement_table,
                   row.current,row.target,position)
        denominator=max(1,len(row.current),len(row.target))
        if (table["source"]!=row.current or table["target"]!=row.target
                or table["position"]!=position or table["ascii_order"]!=ASCII
                or row.text_q!=1-Q(table["incumbent_distance"],denominator)):
            raise ValueError("Returned table/raw current score binding")
        distance=min(table["distances"]);old=row.current[position]
        code=old if table["distances"][old-33]==distance else next(
            a for a,d in zip(ASCII,table["distances"]) if d==distance)
        payload=row.current[:position]+bytes((code,))+row.current[position+1:]
        quality=1-Q(distance,denominator);all_q=(quality,*row.other_q)
        gross=sum(all_q,Q())/8+min(all_q)/2
        old_q=(row.text_q,*row.other_q);old_gross=sum(old_q,Q())/8+min(old_q)/2
        if quality<row.text_q or gross<old_gross:
            raise ArithmeticError("Exact per-row label nondecrease failed")
        predictions.append({"row":i,"old_code":old,"new_code":code,
            "text_payload":payload,"text_payload_sha256":sha256(payload).hexdigest(),
            "text_distance":distance,"old_distance":table["incumbent_distance"],
            "text_q":quality,"old_text_q":row.text_q,"other_q":row.other_q,
            "joint":gross,"old_joint":old_gross,"fee":row.fee,"net":gross-row.fee,
            "old_net":old_gross-row.fee,"target_sha256":sha256(row.target).hexdigest(),
            "strict_improvement":quality>row.text_q})
        labels.append(code);tables.append(table)
    return {"schema":"natural400.shared-text.real-eight-labels.v1","position":position,
        "labels":tuple(labels),"tables":tuple(tables),"exact_rows":tuple(predictions),
        "masks":masks,"tie_rule":"incumbent if minimizing; otherwise lowest ASCII",
        "table_returns":len(tables),"ascii_label_comparisons":8*94,
        "dp_cells":sum(t["work"]["dp_cells"] for t in tables),
        "any_strict_label_improvement":any(r["strict_improvement"] for r in predictions),
        "all_exact_rows_nondecreasing":True,"no_search_over_positions":True,
        "does_not_establish_shared_head_reachability":True}
