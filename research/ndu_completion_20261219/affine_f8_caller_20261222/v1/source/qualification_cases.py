"""Eighteen finite cases: exact custody refusals and five wrong-model SAT witnesses."""
import copy
import time


def remaining(modules,payload,leaf_bundle,f7_bundle,f7_metadata_pins,proof,read_query,directory,cases,checkpoint):
    binding,decoder,reference,machines,evidence,checker,receipts = (
        modules["hia_affine_f8_"+name]
        for name in ("binding","decode","reference","machine","evidence","proof","receipt"))
    old = modules["hia_affine_call_evidence"]
    require = checker.require
    _checked,item,_pins = binding.bind_f8(payload,checkpoint)
    leaf = proof["retained_callee_contracts"]["f6"]
    z = checker.importlib.import_module("z3")

    def begin(name):
        row = {"name":name,"attempted":True,"passed":False,"status":"incomplete"}
        cases.append(row)
        return row

    def refuse(name,operation,kind,fragment):
        row,start = begin(name),time.monotonic()
        checks = 0
        def guard():
            nonlocal checks
            checks += 1
            checkpoint()
        try:
            guard()
            operation(guard)
        except kind as exc:
            require(fragment in str(exc),"f8 finite wrong refusal:"+name)
            row.update(passed=True,status="passed",detail={"type":type(exc).__name__,"message":str(exc)})
        else:
            raise ValueError("f8 finite invalid acceptance:"+name)
        finally:
            row["completed_guard_calls"] = checks
            row["elapsed_seconds"] = time.monotonic()-start

    bad = dict(payload)
    raw = bad["image"]
    bad["image"] = raw[:binding.START]+bytes([raw[binding.START]^1])+raw[binding.START+1:]
    refuse("A04_changed_full_image",lambda clock:binding.bind_f8(bad,clock),
           checker.SafeCoreRejected,"retained input identity: image")
    raw = bytearray(item["text"])
    delta = int.from_bytes(raw[2655:2659],"little",signed=True)
    raw[2655:2659] = (delta+1).to_bytes(4,"little",signed=True)
    refuse("A05_wrong_E8_target",lambda _clock:decoder.decode_f8(bytes(raw)),
           decoder.SafeCoreMachineRejected,"three exact f8 E8 targets")
    bad = dict(f7_bundle)
    removed = next(n for n in bad if n.startswith("queries/") and n.endswith(".smt2"))
    del bad[removed]
    refuse("A06_missing_f7_member",lambda clock:evidence.verify_f7(
        bad,f7_metadata_pins,proof["solver"],leaf,clock),checker.SafeCoreRejected,"all 25 actual f7 original files")
    bad = dict(f7_bundle)
    raw = bad[removed]
    bad[removed] = bytes([raw[0]^1])+raw[1:]
    refuse("A07_changed_f7_query",lambda clock:evidence.verify_f7(
        bad,f7_metadata_pins,proof["solver"],leaf,clock),checker.SafeCoreRejected,"f7 retained member:")
    bad = copy.deepcopy(proof)
    bad["obligations"].pop()
    refuse("A08_missing_new_query",lambda _clock:receipts.check_f8_receipt(bad,read_query),
           checker.SafeCoreRejected,"f8 complete five-query evidence")
    bad = copy.deepcopy(proof)
    bad["assumptions"] = []
    refuse("A09_missing_text_premise",lambda _clock:receipts.check_f8_receipt(bad,read_query),
           checker.SafeCoreRejected,"f8 explicit immutable/separated code premise")
    bad = copy.deepcopy(proof)
    bad["whole_affine_lowering_refinement"] = True
    refuse("A10_no_whole_promotion",lambda _clock:receipts.check_f8_receipt(bad,read_query),
           checker.SafeCoreRejected,"f8 receipt must not promote")
    refuse("A11_missing_actual_f7_pins",lambda clock:evidence.verify_f7(
        f7_bundle,{},proof["solver"],leaf,clock),checker.SafeCoreRejected,"three actual f7 metadata pins required")
    bad = dict(leaf_bundle)
    del bad[next(n for n in bad if n.startswith("queries/") and n.endswith(".smt2"))]
    refuse("A12_missing_direct_f6_evidence",lambda clock:old.verify_leaf_evidence(
        bad,proof["solver"],clock),checker.SafeCoreRejected,"exact 33 saved leaf files")
    bad = copy.deepcopy(proof)
    bad["retained_callee_contracts"]["f7"]["combined_child_stack_bytes"] = 4096
    refuse("A13_wrong_f7_nested_frame",lambda _clock:receipts.check_f8_receipt(bad,read_query),
           checker.SafeCoreRejected,"f8 retained exact full-f7 facts")
    files,deadline = checker.QueryFiles(directory),time.monotonic()+20

    class WrongMemory(machines.CallerExecutor):
        def memory(self,state,address,size,value=None):
            offset = self.offset(address)
            if value is not None and self.fixture_kind == "return" and offset == -binding.FRAME-16:
                self.fixture_changes += 1
                value = value ^ self.value(1)
            result = super().memory(state,address,size,value)
            if value is not None and self.fixture_kind == "register" and offset == -binding.FRAME+504:
                self.fixture_changes += 1
                state.registers[3] = state.registers[3] ^ self.value(1)
            return result

    class AbortWrites(list):
        def append(self,row):
            if row["kind"] == "abort":
                machine.fixture_changes += 1
                row = dict(row)
                row["memory"] = z.Store(row["memory"],t.bv(0),
                    z.Select(row["memory"],t.bv(0)) ^ z.BitVecVal(1,8,ctx=t.ctx))
            super().append(row)

    for name,kind in (("A14_argument_slot_mutant","argument"),("A15_return_word_mutant","return"),
                      ("A16_abort_external_write_mutant","abort"),("A17_preserved_register_mutant","register"),
                      ("A18_bool_and_replaced_by_or","boolean")):
        row,start = begin(name),time.monotonic()
        t,machine = None,None
        record = {"function":"f8","name":name,"expected":"sat","query_file":name+".smt2"}
        row["query"] = record
        try:
            checkpoint()
            t = reference.CallerTheory(z,max(1,int((deadline-time.monotonic())*1000)))
            t.deadline = deadline
            t.arguments(item["function"])
            blocks = item["blocks"]
            if kind == "boolean":
                blocks = copy.deepcopy(blocks)
                matches = [op for op in blocks["b3"]["ops"] if op["op"] == "bool.and"]
                require(len(matches) == 1 and matches[0]["args"] == ["v21","v22"]
                        and matches[0]["out"] == [{"name":"v23","type":"bool"}],
                        "f8 fixed boolean mutant site")
                matches[0]["op"] = "bit.or"
            original = t.reference(item["function"],blocks)
            machine = WrongMemory(t,item,t.words)
            machine.fixture_kind,machine.fixture_changes = kind,int(kind == "boolean")
            if kind == "argument":
                ins = machine.code[2612]
                require(ins.op == "load" and ins.args == (0,5,-1248) and ins.size == 7,
                        "f8 fixed first argument mutant")
                machine.code[2612] = type(ins)("load",(0,5,-1264),7)
                machine.fixture_changes += 1
            elif kind == "abort":
                machine.outcomes = AbortWrites()
            observed = machine.run()
            rc,ra,rv,rm = t.merge(original)
            mc,ma,mv,mm = t.merge(observed)
            violation = (z.Or(*machine.abi_faults,z.BoolVal(False,ctx=t.ctx))
                         if kind in ("return","register") else
                         z.Or(z.Not(rc),z.Not(mc),ra != ma,z.And(z.Not(ra),rv != mv),rm != mm))
            require(machine.fixture_changes > 0,"actual f8 fixture mutation reached")
            assumptions = machine.assumptions()
            if kind == "boolean":
                record["fixed_input_words"] = ["3ff0000000000000"]*2
                assumptions += [w == t.bv(0x3ff0000000000000) for w in t.words]
            checker.query_once(z,t,files,record,violation,assumptions,deadline)
            require(record["returned"] is True and record["result"] == "sat","actual wrong-caller countermodel")
            row.update(passed=True,status="passed",
                       scope="Explicit altered Python model only; retained image and production modules unchanged")
        finally:
            row["elapsed_seconds"] = time.monotonic()-start
            row["core_counts"] = getattr(t,"core_counts",None)
            row["summary_applications"] = 0 if t is None else t.summary_applications
            if machine is not None:
                row["machine_counts"] = {"steps":machine.steps,"states":machine.states,
                    "outcomes":len(machine.outcomes),"summaries":dict(machine.summary_counts),
                    "fixture_changes":machine.fixture_changes}
            row["query_io"] = files.state()
        checkpoint()
    require(checker.solver_identity(z) == proof["solver"],"f8 solver after finite mutants")
    return files.state()
