"""Four explicit symbolic mutants and finite custody/shape refusals; no Native."""
import copy
import json
import time


def run_remaining(modules, payload, bundle, proof, read_query, directory, cases, clock):
    binding,modelmod,checker,evidence,receipts = (modules[k] for k in (
        "hia_affine_call_binding","hia_affine_call_model","hia_affine_call_proof",
        "hia_affine_call_evidence","hia_affine_call_receipt"))
    require = checker.require
    _checked,bound,_pins = binding.bind_call_capsules(payload,clock)
    z = checker.importlib.import_module("z3")
    expected = proof["solver"]

    def start(name):
        row = {"name":name,"attempted":True,"passed":False,"status":"incomplete"}
        cases.append(row)
        return row

    def refuse(name, operation, fragment, extra=None):
        row = start(name)
        clock()
        begin = time.monotonic()
        try:
            operation()
        except checker.SafeCoreRejected as exc:
            require(fragment in str(exc), "wrong finite refusal:"+name)
            row.update(passed=True,status="passed",detail={"error":str(exc)})
        else:
            raise ValueError("finite mutant accepted:"+name)
        finally:
            row["elapsed_seconds"] = time.monotonic()-begin
            if extra is not None:
                row["operation_counts"] = dict(extra)

    bad = dict(bundle)
    raw = bad["LOCAL_PROOF.json"]
    bad["LOCAL_PROOF.json"] = bytes([raw[0]^1])+raw[1:]
    refuse("Q06_changed_saved_leaf",lambda:evidence.verify_leaf_evidence(bad,expected,clock),
           "saved leaf member identity:LOCAL_PROOF.json")
    item = copy.deepcopy(bound[1])
    instruction = item["decoded"][item["call"]]
    item["decoded"][item["call"]] = type(instruction)("call",(instruction.args[0]+1,),5)

    target_counts = {}
    def wrong_target():
        t = checker._Theory(z,1000)
        machine = modelmod.CallCapsule(t,item)
        try:
            machine.run()
        finally:
            target_counts.update(machine.counts)
    refuse("Q07_wrong_relative_target",wrong_target,"exact one summary target",target_counts)
    refuse("Q08_truncated_E8",lambda:binding.decode_call_window(b"\xe8\0\0\0",0),
           "truncated call capsule E8")
    refuse("Q09_unreviewed_memory",lambda:binding.decode_call_window(b"\x48\x89\x04\x24\0\0\0",0),
           "unreviewed call capsule instruction")
    bad_item = dict(bound[0])
    bad_item["destination_offset"] = bad_item["argument_offsets"][0]
    refuse("Q10_aliased_live_slot",lambda:binding.validate_layout(bad_item),"live slot alias")
    files = checker.QueryFiles(directory)
    deadline = time.monotonic()+20

    class AbortWrite(modelmod.CallCapsule):
        def write8(self,address,word,guard=None):
            return super().write8(address,word,None)

    class WrongReturn(modelmod.CallCapsule):
        def write8(self,address,word,guard=None):
            if self.offset(address) == -self.item["frame"]-8:
                word = word ^ self.bv(1)
            return super().write8(address,word,guard)

    for name,kind in (("Q11_argument_mutant","argument"),("Q12_result_slot_mutant","result"),
                      ("Q13_abort_write_mutant","abort"),("Q14_return_address_mutant","return")):
        row = start(name)
        clock()
        mutant = copy.deepcopy(bound[1])
        if kind == "argument":
            pc = mutant["range"][0]
            old = mutant["decoded"][pc]
            mutant["decoded"][pc] = type(old)("load",(0,5,mutant["argument_offsets"][1]),7)
        elif kind == "result":
            pc = mutant["call"]+5
            old = mutant["decoded"][pc]
            mutant["decoded"][pc] = type(old)("load",(0,5,mutant["result_table_offset"]+16),7)
        t = checker._Theory(z,max(1,int((deadline-time.monotonic())*1000)))
        t.deadline = deadline
        cls = AbortWrite if kind == "abort" else WrongReturn if kind == "return" else modelmod.CallCapsule
        machine = cls(t,mutant)
        record = {"site":mutant["id"],"name":name,"expected":"sat","query_file":name+".smt2"}
        row["query"] = record
        before = time.monotonic()
        try:
            observation = machine.run()
            violation = observation["abi_fault"] if kind == "return" else observation["mismatch"]
            checker.query_once(z,t,files,record,violation,machine.assumptions(),deadline,cap=262144)
            require(record["returned"] is True and record["result"] == "sat",
                    "independent countermodel required")
            row.update(passed=True,status="passed",mutation_kind=kind,
                       scope="abstract caller wiring mutant; no changed Native image executed")
        finally:
            row["counts"] = dict(machine.counts)
            row["elapsed_seconds"] = time.monotonic()-before
            row["negative_query_io"] = files.state()
        clock()
    bad_report = copy.deepcopy(proof)
    bad_report["assumptions"] = []
    refuse("Q15_missing_text_premise",lambda:receipts.check_call_receipt(bad_report,read_query),
           "immutable/disjoint text premise")
    bad_report = copy.deepcopy(proof)
    bad_report["whole_affine_lowering_refinement"] = True
    refuse("Q16_no_whole_promotion",lambda:receipts.check_call_receipt(bad_report,read_query),
           "must not promote")
    refuse("Q17_changed_query",lambda:receipts.check_call_receipt(proof,lambda n:read_query(n)+b" "),
           "conditional retained query bytes")
    bad_report = copy.deepcopy(proof)
    bad_report["obligations"].pop()
    refuse("Q18_missing_query",lambda:receipts.check_call_receipt(bad_report,read_query),
           "complete conditional evidence")
    require(checker.solver_identity(z) == expected, "solver changed across finite mutants")
    return files.state()
