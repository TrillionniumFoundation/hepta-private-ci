"""Only the original and repaired pure selection/logging interface is executed."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS


class Collector:
    def __init__(self):
        self.rows=[]
    def event(self, phase, **fields):
        self.rows.append({"phase":phase,**fields})


class Sink:
    def __init__(self, collector):
        self.collector=collector
    def event(self, phase, **fields):
        self.collector.event(phase,scope="menu",**fields)


def selection(source):
    module=ast.parse(source)
    node=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=="select")
    menu=next(n.value for n in module.body if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Name) and t.id=="MENU" for t in n.targets))
    namespace={"MENU":ast.literal_eval(menu)}
    exec(compile(ast.Module(body=[node],type_ignores=[]),"<retained_select_only>","exec"),namespace)
    return namespace["select"]


def qualify(root,log):
    old=(root/"maintenance/hq_training.original.py").read_text()
    new=(root/"maintenance/hq_training.patched.py").read_text()
    site='scope="two reused development contexts; no generalization claim"'
    if old.count(site)!=1 or new!=old.replace(site,'evaluation_scope="two reused development contexts; no generalization claim"'):
        raise ValueError("Maintenance is not the single authorized metadata rename")
    def value(index,ce,ndu,mode):
        return NS(external_value=ce,ndu_value=ndu,generation=NS(head=NS(seal="fixture"+str(index)),cache=NS(mode=mode)))
    items=[value(0,.5,.5,"static"),value(1,.4,.4,"query"),value(2,.6,.7,"query"),
           value(3,.5,.5,"static"),value(4,.59,.59,"static")]
    args=(items[0],{"initial":items[1],"final":items[2]},{"initial":items[3],"final":items[4]})
    records=[]
    for name,source,hard in (("original_collision",old,.5),("repaired_selection",new,.5),("repaired_empty",new,.9)):
        collector=Collector();log.event("before_logger_fixture",name=name)
        returned=error=None
        try:
            returned=selection(source)(*args,hard,Sink(collector))
        except TypeError as exc:
            error={"type":type(exc).__name__,"message":str(exc)}
        record={"name":name,"store_calls":collector.rows,"returned":returned,"error":error}
        log.save(name+".json",record);log.event("logger_fixture_returned",record=record)
        if name=="original_collision":
            if error is None or len(collector.rows)!=1 or "scope" not in error["message"]:
                raise AssertionError("The original metadata collision was not reproduced")
        else:
            if error is not None or len(collector.rows)!=2 or collector.rows[-1]["scope"]!="menu":
                raise AssertionError("The repaired metadata interface failed")
            if "evaluation_scope" not in collector.rows[-1]:
                raise AssertionError("Scientific scope metadata was lost")
            expected=2 if name=="repaired_selection" else None
            actual=None if returned["selected"] is None else returned["selected"]["index"]
            if actual!=expected:
                raise AssertionError("The metadata fix changed the fixed selection rule")
        records.append(record)
    return {"passed":True,"role":"logger","fixtures":records,"cases":3,
        "physical_model_imports":0,"model_calls":0,"gradients":0,"original_144_or_517_reads":0,
        "scope":"Pure fake records and the extracted exact select function only; not a training rerun."}
