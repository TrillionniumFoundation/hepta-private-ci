"""Finite f10 refusals and explicit wrong-model SAT cases; no new Native image."""
import copy
import time


def remaining(modules, payload, proof, read_query, directory, cases, checkpoint):
    binding,decoder,reference,machines,checker,receipts = (modules["hia_affine_f10_"+name]
        for name in ("binding","decode","reference","machine","proof","receipt"))
    require = checker.require
    _checked,item,_pins = binding.bind_f10(payload,checkpoint)
    z = checker.importlib.import_module("z3")

    def begin(name):
        row = {"name":name,"attempted":True,"passed":False,"status":"incomplete"}
        cases.append(row)
        return row

    def refusal(name, operation, kind, fragment):
        row,start = begin(name),time.monotonic()
        try:
            checkpoint()
            operation()
        except kind as exc:
            require(fragment in str(exc), "f10 finite wrong refusal:"+name)
            row.update(passed=True,status="passed",detail={"type":type(exc).__name__,"message":str(exc)})
        else:
            raise ValueError("f10 finite invalid acceptance:"+name)
        finally:
            row["elapsed_seconds"] = time.monotonic()-start

    bad = dict(payload)
    raw = bad["image"]
    bad["image"] = raw[:19648]+bytes([raw[19648]^1])+raw[19649:]
    refusal("L04_changed_complete_image",lambda:binding.bind_f10(bad,checkpoint),
            checker.SafeCoreRejected,"retained input identity: image")
    raw = bytearray(item["text"])
    raw[401:405] = (-290).to_bytes(4,"little",signed=True)
    refusal("L05_mid_instruction_backedge",lambda:decoder.decode_f10(bytes(raw)),
            decoder.SafeCoreMachineRejected,"leaf branch boundary")
    bad = copy.deepcopy(proof)
    bad["obligations"].pop()
    refusal("L06_missing_query",lambda:receipts.check_f10_receipt(bad,read_query),
            checker.SafeCoreRejected,"f10 complete seven-query evidence")
    bad = copy.deepcopy(proof)
    bad["whole_affine_lowering_refinement"] = True
    refusal("L07_no_whole_promotion",lambda:receipts.check_f10_receipt(bad,read_query),
            checker.SafeCoreRejected,"f10 receipt must not promote")
    files,deadline = checker.QueryFiles(directory),time.monotonic()+20
    for name,kind in (("L08_wrong_Core_shift_increment","core"),
                      ("L09_wrong_machine_counter","counter"),
                      ("L10_insufficient_unroll","cutoff")):
        row = begin(name)
        before = time.monotonic()
        checkpoint()
        t = reference.LoopTheory(z,max(1,int((deadline-time.monotonic())*1000)))
        t.deadline = deadline
        t.arguments(item["function"])
        machine = None
        record = {"function":"f10","name":name,"expected":"sat","query_file":name+".smt2"}
        row["query"] = record
        try:
            if kind == "core":
                fn = copy.deepcopy(item["function"])
                block = next(b for b in fn["blocks"] if b["id"] == "b2")
                require(block["ops"][0]["op"] == "const"
                        and block["ops"][0]["out"][0]["name"] == "v10", "fixed Core mutant position")
                block["ops"][0]["attrs"]["value"] = 2
                out = t.reference(fn,{b["id"]:b for b in fn["blocks"]})
                coverage,abort,value,_memory = t.merge(out)
                violation = z.Or(z.Not(coverage),abort,value != t.bit_length_spec(t.words[0]))
                machine = machines.LoopExecutor(t,item["text"],t.words)
                assumptions = machine.assumptions()
            elif kind == "counter":
                machine = machines.LoopExecutor(t,item["text"],t.words)
                old = machine.code[334]
                require(old.op == "add" and old.args == (0,1) and old.size == 3,
                        "fixed counter mutant position")
                machine.code[334] = type(old)("sub",old.args,old.size)
                out = machine.run()
                coverage,abort,value,_memory = t.merge(out)
                violation = z.Or(z.Not(coverage),abort,value != t.bit_length_spec(t.words[0]))
                assumptions = machine.assumptions()
            else:
                saved_limits = dict(binding.LIMITS)
                try:
                    require(saved_limits["backedge_traversals"] == 64, "original loop bound")
                    binding.LIMITS["backedge_traversals"] = 63
                    machine = machines.LoopExecutor(t,item["text"],t.words)
                    machine.run()
                finally:
                    binding.LIMITS["backedge_traversals"] = saved_limits["backedge_traversals"]
                    row["fixed_limits_restored"] = binding.LIMITS == saved_limits
                require(row["fixed_limits_restored"], "fixture loop limit restoration")
                violation = z.Or(*machine.cutoff_paths,z.BoolVal(False,ctx=t.ctx))
                assumptions = machine.assumptions()
                row["fixture_backedge_limit"] = 63
            checker.query_once(z,t,files,record,violation,assumptions,deadline)
            require(record["returned"] is True and record["result"] == "sat", "actual f10 countermodel")
            row.update(passed=True,status="passed",
                       scope="Explicit altered abstract model only; original files/image not changed or executed")
        finally:
            row["elapsed_seconds"] = time.monotonic()-before
            row["core_counts"] = getattr(t,"core_counts",None)
            if machine is not None:
                row["machine_counts"] = {"steps":machine.steps,"states":machine.states,
                    "header_observations":machine.header_observations,
                    "maximum_backedges":machine.maximum_backedges,"cutoff_paths":len(machine.cutoff_paths)}
            row["query_io"] = files.state()
        checkpoint()
    require(checker.solver_identity(z) == proof["solver"], "f10 solver identity after finite mutants")
    return files.state()
