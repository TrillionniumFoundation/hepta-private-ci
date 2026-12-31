"""Bounded adaptive full-domain reference; no run on import."""
from fractions import Fraction as F
import physical_model as Physical
import gplus_kernel as G
import q4_boxes as B
import dc_control as Control
import cell_contract as K
import cell_bounds as Bounds


def produce(input_raw,emit,guard,phase=lambda value:None):
    K.input_original(input_raw)
    files=[];points={};events=[];event_files=[]
    def save(name,obj):
        guard();raw=B.canonical_bytes(obj,K.FILE_CAP)
        emit(name,raw);p=K.pin(raw);files.append({"file":name,"pin":p});return p
    emit("INPUT.original.json",input_raw)
    files.append({"file":"INPUT.original.json","pin":K.pin(input_raw)})
    root=Bounds.geometry(0,None,K.THETA,0)
    cover={root["id"]:{"geometry":root,"upper":F(0)}}
    incumbent=Bounds.initial_incumbent();pending=None;splits=0
    def state():return Bounds.snapshot(cover,incumbent,pending,splits,len(points))
    def log(kind,details):
        item={"sequence":len(events),"type":kind,"details":details,
              "previous":None if not event_files else event_files[-1]["pin"],"snapshot":state()}
        name="events/E%03d.json"%len(events)
        p=save(name,item);events.append(item);event_files.append({"file":name,"pin":p})
    log("INIT",{"theta_domain":K.THETA,"analytic_upper":F(0),
        "all_stop_request_values":(F(-3,4)-F(1,2000),F(-5,8)-F(1,2000)),
        "fixed_mu":(F(1,2),F(1,2)),"analytic_lower":K.INITIAL_LOWER})

    def center(cell,parent_upper):
        guard();phase("center/"+cell["id"])
        graph=Physical.build_graph(cell["center"])
        budget=G.KernelBudget(416)
        index=cell["index"];tag=cell["id"]
        pf={}
        pf["GRAPH"]=save(K.point_file(index,"GRAPH"),graph)
        pf["CHARGES"]=save(K.point_file(index,"CHARGES"),Control.ledger(graph))
        optimal=Control.evaluate(graph,F(1,2),budget,tag+"_opt",guard=guard)
        pf["OPTIMAL"]=save(K.point_file(index,"OPTIMAL"),optimal)
        own=Control.evaluate(graph,F(1,2),budget,tag+"_own",choices=optimal["choices"],guard=guard)
        pf["SELECTED_OWN"]=save(K.point_file(index,"SELECTED_OWN"),own)
        pf["DECOMPOSITION"]=save(K.point_file(index,"DECOMPOSITION"),Control.decomposition(graph,own,guard))
        counts=budget.record()
        B.need(counts["counts"]["cases_started"]==counts["counts"]["cases_completed"]==416
               and counts["counts"]["root_constructions"]==416,"All two complete value tables")
        result=Bounds.bound(cell,parent_upper,optimal,own,pf,counts)
        p=save("cells/"+cell["id"]+".json",result)
        points[cell["id"]]={"bound":result,"bound_pin":p}
        return result,p

    record,p=center(root,F(0))
    cover[root["id"]]=record;incumbent=Bounds.update_incumbent(incumbent,record)
    log("ROOT_COMPLETE",{"cell_id":root["id"],"bound_pin":p})
    while splits<4 and state()["remaining_gap"]>K.EPS:
        guard()
        parent_id=min(cover,key=lambda name:(-cover[name]["upper"],name))
        parent=cover[parent_id]
        axis,cut,children=Bounds.split(parent,len(points))
        pending={"parent":parent_id,"axis":axis,"cut":cut,
                 "children":tuple(c["id"] for c in children),"completed":()}
        log("PENDING_SPLIT",dict(pending))
        completed=[]
        for child in children:
            record,p=center(child,parent["upper"])
            incumbent=Bounds.update_incumbent(incumbent,record)
            completed.append(child["id"])
            pending={**pending,"completed":tuple(completed)}
            # The parent remains the cover leaf after either complete child.
            log("CHILD_COMPLETE",{"cell_id":child["id"],"bound_pin":p})
        guard()
        del cover[parent_id]
        for child in children:cover[child["id"]]=points[child["id"]]["bound"]
        splits+=1;pending=None
        log("COMMIT_SPLIT",{"parent":parent_id,"children":tuple(c["id"] for c in children)})
    guard();phase("search_final")
    final_state=state()
    B.need(pending is None and (splits==4 or final_state["remaining_gap"]<=K.EPS),"Honest finite stop")
    log("FINAL",{"reason":"GLOBAL_GAP" if final_state["remaining_gap"]<=K.EPS else "FOUR_SPLIT_CAP"})
    save("JOURNAL.json",{"schema":"ndu.q4.cell-journal.v1","events":tuple(events),"event_files":tuple(event_files)})
    summary=Bounds.summary(state(),tuple(points),len(events))
    save("SUMMARY.json",summary)
    index={"schema":"ndu.q4.cell-math-index.v1","files":tuple(files),
           "points":len(points),"tables":2*len(points),"events":len(events),
           "full_domain":K.THETA,"actual":None}
    emit("MATH_INDEX.json",B.canonical_bytes(index,K.FILE_CAP))
    return summary
