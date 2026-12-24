"""Three custody refusals and four explicit wrong-model SAT controls; no Native."""
import copy
import time


def remaining(modules, payload, proof, read_query, directory, cases, checkpoint):
    binding,reference,machines,checker,receipts = (
        modules["hia_affine_buffer_"+name]
        for name in ("binding","reference","machine","proof","receipt"))
    require = checker.require
    _checked,selected,_pins = binding.bind_buffer_words(payload,checkpoint)

    def begin(name):
        row = {"name":name, "attempted":True, "passed":False, "status":"incomplete"}
        cases.append(row)
        return row

    def refuse(name, operation, fragment):
        row,started = begin(name),time.monotonic()
        try:
            checkpoint()
            operation()
        except checker.SafeCoreRejected as exc:
            require(fragment in str(exc), "buffer wrong finite refusal:"+name)
            row.update(passed=True,status="passed",
                       detail={"type":type(exc).__name__,"message":str(exc)})
        else:
            raise ValueError("buffer finite invalid acceptance:"+name)
        finally:
            row["elapsed_seconds"] = time.monotonic()-started

    bad = dict(payload)
    image = bad["image"]
    at = binding.SUBJECTS["f1"]["range"][0]
    bad["image"] = image[:at]+bytes([image[at]^1])+image[at+1:]
    refuse("B04_changed_retained_image",
           lambda:binding.bind_buffer_words(bad,checkpoint), "retained input identity: image")
    bad = copy.deepcopy(proof)
    bad["assumptions"] = []
    refuse("B05_missing_loader_premise",lambda:receipts.check_buffer_receipt(bad,read_query),
           "buffer exact bounds and conditional scope")
    bad = copy.deepcopy(proof)
    bad["whole_affine_lowering_refinement"] = True
    refuse("B06_no_whole_affine_promotion",lambda:receipts.check_buffer_receipt(bad,read_query),
           "buffer receipt does not authorize:")
    z = checker.importlib.import_module("z3")
    files,deadline = checker.QueryFiles(directory),time.monotonic()+20

    class WrongByteOrder(machines.BufferExecutor):
        def memory(self,state,address,size,value=None):
            if self.fixture_kind == "endian" and size == 1 and value is None:
                self.fixture_changes += 1
                pointer = self.loan[0]
                address = z.simplify(pointer+self.value(7)-(address-pointer))
            return super().memory(state,address,size,value)

    class AbortWrites(list):
        def append(self,row):
            if row["kind"] == "abort":
                row = dict(row)
                if machine.fixture_kind == "rollback":
                    row["memory"] = t.memory
                    machine.fixture_changes += 1
                elif machine.fixture_kind == "abort_result":
                    address = t.result_base
                    row["memory"] = z.Store(row["memory"],address,
                        z.Select(row["memory"],address) ^ z.BitVecVal(1,8,ctx=t.ctx))
                    machine.fixture_changes += 1
            super().append(row)

    fixtures = (
        ("B07_reversed_read_byte_order","f1","endian",8),
        ("B08_abort_rollback_loses_written_prefix","f3","rollback",3),
        ("B09_seven_byte_Core_loop","f1","seven",8),
        ("B10_abort_mutates_result_byte","f3","abort_result",0),
    )
    for case,name,kind,length in fixtures:
        row,started = begin(case),time.monotonic()
        t = machine = None
        record = {"function":name,"name":case,"expected":"sat","query_file":case+".smt2"}
        row["query"] = record
        try:
            checkpoint()
            item = selected[name]
            t = reference.BufferTheory(z,max(1,int((deadline-time.monotonic())*1000)))
            t.deadline = deadline
            t.arguments(item["function"])
            blocks = item["blocks"]
            if kind == "seven":
                blocks = copy.deepcopy(blocks)
                matches = [op for op in blocks["b1"]["ops"]
                           if op["op"] == "const" and op["out"] == [{"name":"v7","type":"u64"}]]
                require(len(matches) == 1 and int(matches[0]["attrs"]["value"]) == 8,
                        "fixed f1 eight-byte loop mutant site")
                matches[0]["attrs"]["value"] = 7
            original = t.reference(item["function"],blocks)
            machine = WrongByteOrder(t,item["text"],name)
            machine.fixture_kind,machine.fixture_changes = kind,int(kind == "seven")
            if kind in ("rollback","abort_result"):
                machine.outcomes = AbortWrites()
            observed = machine.run()
            left,right = t.merge(original),t.merge(observed)
            violation = z.Or(z.Not(left[0]),z.Not(right[0]),checker.differences(z,left,right))
            require(machine.fixture_changes > 0, "buffer explicit fixture mutation reached")
            words = [0x100000,length,0]
            if name == "f3":
                words.append(0x0807060504030201)
            record["fixed_input_words"] = [format(w,"016x") for w in words]
            record["fixed_ranges"] = {"buffer":0x100000,"result":0x200000,
                "argument":0x300000,"initial_rsp":0x400008,"code":0x500000}
            assumptions = machine.assumptions()+[
                w == t.bv(value) for w,value in zip(t.words,words)]
            assumptions += [machine.result_base == t.bv(0x200000),
                machine.argument_base == t.bv(0x300000),machine.sp == t.bv(0x400008),
                machine.codebase == t.bv(0x500000)]
            for i in range(8):
                value = i+1 if name == "f1" else 0
                assumptions.append(z.Select(t.memory,t.bv(0x100000+i)) ==
                                   z.BitVecVal(value,8,ctx=t.ctx))
            checker.query_once(z,t,files,record,violation,assumptions,deadline)
            require(record["returned"] is True and record["result"] == "sat",
                    "actual explicit wrong-buffer-model counterexample")
            row.update(passed=True,status="passed",
                scope="Only the named Python model/specification is changed; original Core/image remain fixed")
        finally:
            row["elapsed_seconds"] = time.monotonic()-started
            row["core_counts"] = None if t is None else getattr(t,"core_counts",None)
            row["machine_counts"] = checker.machine_counts(machine)
            row["fixture_changes"] = None if machine is None else machine.fixture_changes
            row["query_io"] = files.state()
        checkpoint()
    require(checker.solver_identity(z) == proof["solver"], "buffer solver after finite controls")
    return files.state()
