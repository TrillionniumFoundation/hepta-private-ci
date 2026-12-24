"""Seven finite refusals and four wrong-caller SAT models; no changed image is executed."""
import copy
import time


def remaining(modules,payload,leaf_bundle,f10_bundle,proof,read_query,directory,cases,checkpoint):
    binding,decoder,reference,machines,evidence,checker,receipts = (
        modules["hia_affine_f12_"+name]
        for name in ("binding","decode","reference","machine","evidence","proof","receipt"))
    require = checker.require
    _checked,item,_pins = binding.bind_f12(payload,checkpoint)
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
            require(fragment in str(exc),"f12 finite wrong refusal:"+name)
            row.update(passed=True,status="passed",detail={"type":type(exc).__name__,"message":str(exc)})
        else:
            raise ValueError("f12 finite invalid acceptance:"+name)
        finally:
            row["completed_guard_calls"] = checks
            row["elapsed_seconds"] = time.monotonic()-start

    bad = dict(payload)
    raw = bad["image"]
    bad["image"] = raw[:binding.START]+bytes([raw[binding.START]^1])+raw[binding.START+1:]
    refuse("F04_changed_full_image",lambda clock:binding.bind_f12(bad,clock),
           checker.SafeCoreRejected,"retained input identity: image")
    raw = bytearray(item["text"])
    delta = int.from_bytes(raw[107:111],"little",signed=True)
    raw[107:111] = (delta+1).to_bytes(4,"little",signed=True)
    refuse("F05_wrong_E8_target",lambda _clock:decoder.decode_f12(bytes(raw)),
           decoder.SafeCoreMachineRejected,"all four exact f12 E8 targets")
    bad = dict(f10_bundle)
    removed = next(n for n in bad if n.startswith("queries/") and n.endswith(".smt2"))
    del bad[removed]
    refuse("F06_missing_f10_member",lambda clock:evidence.verify_callees(
        leaf_bundle,bad,proof["solver"],clock),checker.SafeCoreRejected,"all 23 f10 original files")
    bad = dict(f10_bundle)
    raw = bad[removed]
    bad[removed] = bytes([raw[0]^1])+raw[1:]
    refuse("F07_changed_f10_query",lambda clock:evidence.verify_callees(
        leaf_bundle,bad,proof["solver"],clock),checker.SafeCoreRejected,"f10 retained member:")
    bad = copy.deepcopy(proof)
    bad["obligations"].pop()
    refuse("F08_missing_new_query",lambda _clock:receipts.check_f12_receipt(bad,read_query),
           checker.SafeCoreRejected,"f12 complete five-query evidence")
    bad = copy.deepcopy(proof)
    bad["assumptions"] = []
    refuse("F09_missing_text_premise",lambda _clock:receipts.check_f12_receipt(bad,read_query),
           checker.SafeCoreRejected,"f12 explicit immutable/separated code premise")
    bad = copy.deepcopy(proof)
    bad["whole_affine_lowering_refinement"] = True
    refuse("F10_no_whole_promotion",lambda _clock:receipts.check_f12_receipt(bad,read_query),
           checker.SafeCoreRejected,"f12 receipt must not promote")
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

    for name,kind in (("F11_argument_slot_mutant","argument"),("F12_return_word_mutant","return"),
                      ("F13_abort_external_write_mutant","abort"),("F14_preserved_register_mutant","register")):
        row,start = begin(name),time.monotonic()
        t,machine = None,None
        record = {"function":"f12","name":name,"expected":"sat","query_file":name+".smt2"}
        row["query"] = record
        try:
            checkpoint()
            t = reference.CallerTheory(z,max(1,int((deadline-time.monotonic())*1000)))
            t.deadline = deadline
            t.arguments(item["function"])
            original = t.reference(item["function"],item["blocks"])
            machine = WrongMemory(t,item,t.words)
            machine.fixture_kind,machine.fixture_changes = kind,0
            if kind == "argument":
                old = machine.code[78]
                require(old.op == "load" and old.args == (0,5,-64) and old.size == 7,
                        "f12 fixed first argument mutant")
                machine.code[78] = type(old)("load",(0,5,-48),7)
                machine.fixture_changes += 1
            elif kind == "abort":
                machine.outcomes = AbortWrites()
            observed = machine.run()
            rc,ra,rv,rm = t.merge(original)
            mc,ma,mv,mm = t.merge(observed)
            violation = (z.Or(*machine.abi_faults,z.BoolVal(False,ctx=t.ctx))
                         if kind in ("return","register") else
                         z.Or(z.Not(rc),z.Not(mc),ra != ma,z.And(z.Not(ra),rv != mv),rm != mm))
            checker.query_once(z,t,files,record,violation,machine.assumptions(),deadline)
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
    require(checker.solver_identity(z) == proof["solver"],"f12 solver after finite mutants")
    return files.state()
