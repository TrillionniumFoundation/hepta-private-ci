"""Conditional private-call transformer; child private bytes are an explicit projection."""
from .hia_safe_core_x64 import require
from .hia_affine_f8_binding import CALLEES,LIMITS,START,FRAME


def validate_caller_frame(code):
    """Establish that normal caller instructions cannot reopen a child frame."""
    require(code[0].op == "push" and code[0].args == (5,) and code[0].size == 1,
            "f8 only entry PUSH RBP")
    require(code[1].op == "mov" and code[1].args == (5,4) and code[1].size == 3,
            "f8 entry frame pointer")
    require(code[4].op == "immediate_alu" and code[4].args == ("sub",4,FRAME),
            "f8 one fixed allocation")
    written,exits = [],[]
    first_dest = {"imm","mov","movzx8","cmovne","load","lea","shl_cl","shr_cl",
                  "add","sub","and","or","xor"}
    for pc,ins in code.items():
        registers = ([ins.args[0]] if ins.op in first_dest else
                     [ins.args[1]] if ins.op == "setcc" else
                     [ins.args[1]] if ins.op == "immediate_alu" and ins.args[0] != "cmp" else [])
        if any(r in (4,5) for r in registers):
            require((pc == 1 and ins.op == "mov" and ins.args == (5,4)) or
                    (pc == 4 and ins.op == "immediate_alu" and ins.args == ("sub",4,FRAME)),
                    "f8 no reopening child stack or changing frame pointer")
            written.append(pc)
        if ins.op == "push":
            require(pc == 0 and ins.args == (5,),"f8 no later push except modeled E8")
        if ins.op == "leave":
            require(pc+ins.size in code and code[pc+ins.size].op == "ret",
                    "f8 LEAVE immediately terminates")
            exits.append(pc)
    require(written == [1,4] and exits,"f8 exact ordinary frame-register writes")
    return {"fixed_frame_bytes":FRAME,"ordinary_frame_writes":written,
            "leave_before_ret":exits,"child_private_reallocation":False}


def apply_call(executor,state,pc,target):
    x,z,bv = executor,executor.z,executor.value
    x.t.check_time()
    require(pc in x.call_sites,"f8 summary site")
    item = x.call_sites[pc]
    callee = CALLEES[item["callee"]]
    require(target == callee["range"][0],"f8 summary exact target")
    x.summary_counts["attempted"] += 1
    require(x.summary_counts["attempted"] <= LIMITS["summary_applications"],"f8 machine summary cap")
    event = {"ordinal":x.summary_counts["attempted"],"pc":pc,"callee":item["callee"],
             "arity":callee["arity"],"completed_model":False,
             "child_machine_instructions_executed":0,"private_bytes_preserved":False}
    x.summary_events.append(event)
    regs = state.registers
    before_sp,rbp = regs[4],regs[5]
    saved = {r:regs[r] for r in (3,5,12,13,14,15)}
    layout = z.And(rbp == x.sp-bv(8),before_sp == rbp-bv(FRAME),
                   regs[7] == rbp-bv(FRAME),regs[6] == rbp-bv(FRAME-512),
                   before_sp & bv(15) == 0)
    x.abi_faults.append(z.And(state.path,z.Not(layout)))
    state.path = z.simplify(z.And(state.path,layout))
    continuation = x.codebase+bv(START+pc+5)
    regs[4] = z.simplify(before_sp-bv(8))
    x.memory(state,regs[4],8,continuation)
    x.summary_counts["push_word_writes"] += 1
    arguments = [x.memory(state,regs[7]+bv(16*i),8) for i in range(callee["arity"])]
    x.summary_counts["argument_word_reads"] += len(arguments)
    abort,value = x.t.summarize(item["callee"],arguments)
    abort_path = z.simplify(z.And(state.path,abort))
    if not z.is_false(abort_path):
        x.outcomes.append(dict(kind="abort",path=abort_path,value=bv(0),memory=state.memory))
        x.summary_counts["abort_outcomes"] += 1
    state.path = z.simplify(z.And(state.path,z.Not(abort)))
    # This is a frame projection, not an assertion that child-private bytes stay
    # equal. All those bytes may change. The caller's actual memory model forbids
    # reading below its current RSP after return, and external storage is disjoint
    # from the complete 12288-byte combined span. Child instruction steps are not
    # simulated or charged as if they ran.
    require(callee["private_stack_bytes"] <= LIMITS["private_child_stack_bytes"],
            "f8 callee-specific private bound")
    child_low = x.offset(regs[4])-callee["private_stack_bytes"]
    child_high = x.offset(regs[4])
    require(-LIMITS["combined_stack_bytes"] <= child_low < child_high < -FRAME,
            "f8 child projected footprint")
    event["child_private_offsets_from_initial_rsp"] = [child_low,child_high]
    event["callee_private_contract_bytes"] = callee["private_stack_bytes"]
    event["private_frame_projection"] = "arbitrary child bytes outside all caller reads/observable memory"
    x.summary_counts["private_havoc_regions"] += 1
    x.memory(state,regs[6],8,value)
    x.summary_counts["result_scratch_word_writes"] += 1
    returned_address = x.memory(state,regs[4],8)
    x.summary_counts["return_word_reads"] += 1
    x.abi_faults.append(z.And(state.path,z.Or(
        returned_address != continuation,regs[4] & bv(15) != bv(8))))
    # Callee normal return obeys its separately stated frame/register contract.
    # Every allowed volatile register/flag is otherwise arbitrary and fresh.
    serial = str(event["ordinal"])
    for r in (0,1,2,6,7,8,9,10,11):
        regs[r] = z.BitVec("f8_child_"+serial+"_volatile_"+str(r),64,ctx=x.ctx)
    state.flags = {f:z.Bool("f8_child_"+serial+"_"+f,ctx=x.ctx) for f in ("cf","zf")}
    regs[4] = before_sp
    x.abi_faults.append(z.And(state.path,z.Or(*[regs[r] != v for r,v in saved.items()])))
    event.update(completed_model=True,return_continuation_offset=START+pc+5,
                 abort_continuation_reached=False)
    x.summary_counts["completed"] += 1
    x.t.check_time()
