"""Nine finite refusals and five wrong-caller SAT models; no changed image is executed."""
import copy
import time


def remaining(modules,payload,f12_bundle,f12_metadata_pins,proof,read_query,directory,cases,checkpoint):
    binding,decoder,reference,machines,evidence,checker,receipts = (
        modules["hia_affine_f13_"+name]
        for name in ("binding","decode","reference","machine","evidence","proof","receipt"))
    require = checker.require
    _checked,item,_pins = binding.bind_f13(payload,checkpoint)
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
            require(fragment in str(exc),"f13 finite wrong refusal:"+name)
            row.update(passed=True,status="passed",detail={"type":type(exc).__name__,"message":str(exc)})
        else:
            raise ValueError("f13 finite invalid acceptance:"+name)
        finally:
            row["completed_guard_calls"] = checks
            row["elapsed_seconds"] = time.monotonic()-start

    bad = dict(payload)
    raw = bad["image"]
    bad["image"] = raw[:binding.START]+bytes([raw[binding.START]^1])+raw[binding.START+1:]
    refuse("F04_changed_full_image",lambda clock:binding.bind_f13(bad,clock),
           checker.SafeCoreRejected,"retained input identity: image")
    raw = bytearray(item["text"])
    delta = int.from_bytes(raw[2471:2475],"little",signed=True)
    raw[2471:2475] = (delta+1).to_bytes(4,"little",signed=True)
    refuse("F05_wrong_E8_target",lambda _clock:decoder.decode_f13(bytes(raw)),
           decoder.SafeCoreMachineRejected,"one exact f13 E8 target")
    bad = dict(f12_bundle)
    removed = next(n for n in bad if n.startswith("queries/") and n.endswith(".smt2"))
    del bad[removed]
    refuse("F06_missing_f12_member",lambda clock:evidence.verify_f12(
        bad,f12_metadata_pins,proof["solver"],clock),checker.SafeCoreRejected,"all 21 actual f12 original files")
    bad = dict(f12_bundle)
    raw = bad[removed]
    bad[removed] = bytes([raw[0]^1])+raw[1:]
    refuse("F07_changed_f12_query",lambda clock:evidence.verify_f12(
        bad,f12_metadata_pins,proof["solver"],clock),checker.SafeCoreRejected,"f12 retained member:")
    bad = copy.deepcopy(proof)
    bad["obligations"].pop()
    refuse("F08_missing_new_query",lambda _clock:receipts.check_f13_receipt(bad,read_query),
           checker.SafeCoreRejected,"f13 complete five-query evidence")
    bad = copy.deepcopy(proof)
    bad["assumptions"] = []
    refuse("F09_missing_text_premise",lambda _clock:receipts.check_f13_receipt(bad,read_query),
           checker.SafeCoreRejected,"f13 explicit immutable/separated code premise")
    bad = copy.deepcopy(proof)
    bad["whole_affine_lowering_refinement"] = True
    refuse("F10_no_whole_promotion",lambda _clock:receipts.check_f13_receipt(bad,read_query),
           checker.SafeCoreRejected,"f13 receipt must not promote")
    raw = bytearray(item["text"])
    require(raw[1832:1836] == bytes.fromhex("48 0f af c1"),"f13 fixed first IMUL bytes")
    raw[1835] = 0xc2
    refuse("F11_wrong_IMUL_operand",lambda _clock:decoder.decode_f13(bytes(raw)),
           decoder.SafeCoreMachineRejected,"four exact f13 IMUL sites")
    refuse("F12_missing_actual_callee_pins",lambda clock:evidence.verify_f12(
        f12_bundle,{},proof["solver"],clock),checker.SafeCoreRejected,"three actual f12 metadata pins required")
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

    for name,kind in (("F13_argument_slot_mutant","argument"),("F14_return_word_mutant","return"),
                      ("F15_abort_external_write_mutant","abort"),("F16_preserved_register_mutant","register"),
                      ("F17_IMUL_replaced_by_ADD","multiply")):
        row,start = begin(name),time.monotonic()
        t,machine = None,None
        record = {"function":"f13","name":name,"expected":"sat","query_file":name+".smt2"}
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
                old = machine.code[2400]
                require(old.op == "load" and old.args == (0,5,-784) and old.size == 7,
                        "f13 fixed first argument mutant")
                machine.code[2400] = type(old)("load",(0,5,-1264),7)
                machine.fixture_changes += 1
            elif kind == "multiply":
                old = machine.code[1832]
                require(old.op == "imul" and old.args == (0,1) and old.size == 4,
                        "f13 fixed first multiply mutant")
                machine.code[1832] = type(old)("add",(0,1),4)
                machine.fixture_changes += 1
            elif kind == "abort":
                machine.outcomes = AbortWrites()
            observed = machine.run()
            rc,ra,rv,rm = t.merge(original)
            mc,ma,mv,mm = t.merge(observed)
            violation = (z.Or(*machine.abi_faults,z.BoolVal(False,ctx=t.ctx))
                         if kind in ("return","register") else
                         z.Or(z.Not(rc),z.Not(mc),ra != ma,z.And(z.Not(ra),rv != mv),rm != mm))
            require(machine.fixture_changes > 0,"actual f13 fixture mutation reached")
            assumptions = machine.assumptions()
            if kind == "multiply":
                record["fixed_input_words"] = ["3ff0000000000001"]*2
                assumptions += [w == t.bv(0x3ff0000000000001) for w in t.words]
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
                    "fixture_changes":machine.fixture_changes,"imul_steps":machine.imul_steps,
                    "imul_events":list(machine.imul_events)}
            row["query_io"] = files.state()
        checkpoint()
    require(checker.solver_identity(z) == proof["solver"],"f13 solver after finite mutants")
    return files.state()
