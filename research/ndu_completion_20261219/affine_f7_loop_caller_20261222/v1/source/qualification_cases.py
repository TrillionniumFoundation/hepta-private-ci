"""Sixteen finite cases: source/refusal custody and four explicit bounded wrong-model SAT witnesses."""
import copy
import time


def remaining(modules,payload,leaf_bundle,proof,read_query,directory,cases,checkpoint):
    binding,decoder,reference,machines,checker,receipts = (
        modules["hia_affine_f7_"+name] for name in ("binding","decode","reference","machine","proof","receipt"))
    evidence = modules["hia_affine_call_evidence"]
    require = checker.require
    _checked,item,_pins = binding.bind_f7(payload,checkpoint)
    z = checker.importlib.import_module("z3")

    def begin(name):
        row = {"name":name,"attempted":True,"passed":False,"status":"incomplete"}
        cases.append(row)
        return row

    def refusal(name,operation,kind,fragment):
        row,before = begin(name),time.monotonic()
        try:
            checkpoint()
            operation()
        except kind as exc:
            require(fragment in str(exc),"f7 wrong finite refusal:"+name)
            row.update(passed=True,status="passed",detail={"type":type(exc).__name__,"message":str(exc)})
        else:
            raise ValueError("f7 finite invalid acceptance:"+name)
        finally:
            row["elapsed_seconds"] = time.monotonic()-before

    bad = dict(payload)
    raw = bad["image"]
    bad["image"] = raw[:binding.START]+bytes([raw[binding.START]^1])+raw[binding.START+1:]
    refusal("N04_changed_full_image",lambda:binding.bind_f7(bad,checkpoint),
            checker.SafeCoreRejected,"retained input identity: image")
    raw = bytearray(item["text"])
    raw[700:704] = (-431).to_bytes(4,"little",signed=True)
    refusal("N05_middle_instruction_backedge",lambda:decoder.decode_f7(bytes(raw)),
            decoder.SafeCoreMachineRejected,"leaf branch boundary")
    raw = bytearray(item["text"])
    delta = int.from_bytes(raw[573:577],"little",signed=True)
    raw[573:577] = (delta+1).to_bytes(4,"little",signed=True)
    refusal("N06_wrong_E8_target",lambda:decoder.decode_f7(bytes(raw)),
            decoder.SafeCoreMachineRejected,"exact repeated f7 call site")
    bad = dict(leaf_bundle)
    removed = next(n for n in bad if n.startswith("queries/") and n.endswith(".smt2"))
    del bad[removed]
    refusal("N07_missing_leaf_member",lambda:evidence.verify_leaf_evidence(bad,proof["solver"],checkpoint),
            checker.SafeCoreRejected,"exact 33 saved leaf files")
    bad = dict(leaf_bundle)
    raw = bad[removed]
    bad[removed] = bytes([raw[0]^1])+raw[1:]
    refusal("N08_changed_leaf_query",lambda:evidence.verify_leaf_evidence(bad,proof["solver"],checkpoint),
            checker.SafeCoreRejected,"saved leaf member identity:")
    bad = copy.deepcopy(proof)
    bad["obligations"].pop()
    refusal("N09_missing_new_query",lambda:receipts.check_f7_receipt(bad,read_query),
            checker.SafeCoreRejected,"f7 complete seven-query evidence")
    bad = copy.deepcopy(proof)
    bad["assumptions"] = []
    refusal("N10_missing_text_premise",lambda:receipts.check_f7_receipt(bad,read_query),
            checker.SafeCoreRejected,"f7 explicit immutable/separated code premise")
    bad = copy.deepcopy(proof)
    bad["whole_affine_lowering_refinement"] = True
    refusal("N11_no_whole_promotion",lambda:receipts.check_f7_receipt(bad,read_query),
            checker.SafeCoreRejected,"f7 receipt must not promote")
    bad = copy.deepcopy(proof)
    bad["counts"]["new_f6_core_lemma_queries"] = 0
    refusal("N12_missing_jam_lemma_count",lambda:receipts.check_f7_receipt(bad,read_query),
            checker.SafeCoreRejected,"f7 full models and honest summary work")
    files,deadline = checker.QueryFiles(directory),time.monotonic()+40

    class WrongReturn(machines.LoopCallerExecutor):
        def memory(self,state,address,size,value=None):
            if value is not None and self.offset(address) == -binding.FRAME-16:
                self.fixture_changes += 1
                value = value ^ self.value(1)
            return super().memory(state,address,size,value)

    for name,kind,words in (
        ("N13_high_bound_seven","high",(0,0,(1<<64)-1)),
        ("N14_low_bound_fiftyfour","low",(0,56,1)),
        ("N15_f6_without_sticky","sticky",(1,1)),
        ("N16_wrong_E8_return_word","return",(0,1,1<<56))):
        row,before = begin(name),time.monotonic()
        t,machine = None,None
        record = {"function":"f7","name":name,"expected":"sat","query_file":name+".smt2",
                  "fixed_input_words":[format(x,"016x") for x in words]}
        row["query"] = record
        try:
            checkpoint()
            if kind == "sticky":
                t = checker.LeafTheory(z,max(1,int((deadline-time.monotonic())*1000)))
                t.deadline = deadline
                t.arguments(item["callee_function"])
                outputs = t.reference(item["callee_function"],item["callee_blocks"])
                coverage,abort,value,_memory = t.merge(outputs)
                violation = z.And(coverage,z.Not(abort),value != z.LShR(*t.words))
                assumptions = [w == t.bv(x) for w,x in zip(t.words,words)]
            else:
                t = reference.LoopCallerTheory(z,max(1,int((deadline-time.monotonic())*1000)))
                t.deadline = deadline
                t.arguments(item["function"])
                t.words = [t.bv(x) for x in words]
                if kind == "return":
                    machine = WrongReturn(t,item,t.words)
                    machine.fixture_changes = 0
                    machine.run()
                    require(machine.fixture_changes > 0,"f7 concrete return-word mutant reached")
                    violation = z.Or(*machine.abi_faults,z.BoolVal(False,ctx=t.ctx))
                else:
                    field,new_bound = ("high_backedges",7) if kind == "high" else ("low_backedges",54)
                    original = dict(binding.LIMITS)
                    try:
                        require(original[field] == (8 if kind == "high" else 55),"f7 original loop cap")
                        binding.LIMITS[field] = new_bound
                        machine = machines.LoopCallerExecutor(t,item,t.words)
                        machine.run()
                    finally:
                        binding.LIMITS[field] = original[field]
                        row["fixed_limits_restored"] = binding.LIMITS == original
                    require(row["fixed_limits_restored"],"f7 fixture limit restoration")
                    violation = z.Or(*machine.cutoff_paths,z.BoolVal(False,ctx=t.ctx))
                    row["fixture_limit"] = {field:new_bound}
                assumptions = machine.assumptions()
            checker.query_once(z,t,files,record,violation,assumptions,deadline)
            require(record["returned"] is True and record["result"] == "sat","actual f7 wrong-model witness")
            row.update(passed=True,status="passed",
                       scope="Changed Python model only; original image/source not changed or executed")
        finally:
            row["elapsed_seconds"] = time.monotonic()-before
            row["core_counts"] = getattr(t,"core_counts",None)
            row["summary_applications"] = 0 if t is None else getattr(t,"summary_applications",0)
            if machine is not None:
                row["machine_counts"] = {"steps":machine.steps,"states":machine.states,
                    "header_observations":machine.header_observations,
                    "maximum_high_backedges":machine.maximum_high_backedges,
                    "maximum_low_backedges":machine.maximum_low_backedges,
                    "cutoff_paths":len(machine.cutoff_paths),"summaries":dict(machine.summary_counts),
                    "fixture_changes":getattr(machine,"fixture_changes",0)}
            row["query_io"] = files.state()
        checkpoint()
    require(checker.solver_identity(z) == proof["solver"],"f7 solver after finite cases")
    return files.state()
