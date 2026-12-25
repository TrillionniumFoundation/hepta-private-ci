"""Finite word-ledger reduction of complete external-byte and return goals.

No solver is called here.  Both reduced queries check every spatial guard;
the five initial word equalities are the unchanged final five of model.h.
"""
from .hia_safe_core import require
from .hia_affine_publish_tail_binding import TEMPLATE

METHOD = "exact-word-ledger-byte-and-epilogue-projection.v2"
RETURN_COMPONENTS = ("rax","rdx","rsp","rbp","return_pc","rbx","r12","r13","r14","r15")
INITIAL_OFFSETS = (-2416, -2408, -8, 0, 8)
FRAME_OFFSETS = (-3384, -3376, -3368, -3360, -3344, -2864, -2544,
                 -2528, -2512, -2496, -2416, -2408, -8, 0, 8)
LIMITS = {"events":25, "loads":13, "stores":12, "private_stores":10,
          "external_stores":2, "rewrites":64, "structural_byte_terms":256,
          "observation_selects":2, "guards":17, "return_values":10, "display_bytes":8192}


def reduce_tail_goals(model, row, original_wrong_return):
    z, b, f = model.z, model.bv, model.frame
    counts = {name:0 for name in LIMITS}
    state = {"method":METHOD, "complete":False, "phase":"initial",
             "first_error":None, "counts":counts, "events":[], "rewrite_returns":0,
             "original_formula_submitted":False, "original_return_formula_submitted":False,
             "original_return_goal_checked":False, "return_components":[],
             "uses_original_caller_assumptions":28,
             "new_solver_checks":0,
             "whole_external_address_domain_retained":True}
    model.projection_certificate = state
    replacements, replacement_ids = [], {}
    frame = {}
    current = model.initial
    external = []

    def tick(name, amount=1):
        counts[name] += amount
        model.checkpoint()
        require(counts[name] <= LIMITS[name], "tail projection cap:"+name)

    def load_word(memory, address):
        parts = []
        for i in range(8):
            tick("structural_byte_terms")
            parts.append(z.Select(memory,address+b(i)))
        return z.Concat(*reversed(parts))

    def store_word(memory, address, value):
        for i in range(8):
            tick("structural_byte_terms")
            memory = z.Store(memory,address+b(i),z.Extract(8*i+7,8*i,value))
        return memory

    def normal(term):
        tick("rewrites")
        answer = z.simplify(z.substitute(term,*replacements)) if replacements else z.simplify(term)
        state["rewrite_returns"] += 1
        model.checkpoint()
        return answer

    def known(actual, expected):
        identity = actual.get_id()
        if identity in replacement_ids:
            require(replacement_ids[identity].eq(expected),
                    "tail projection consistent repeated load")
        else:
            replacement_ids[identity] = expected
            replacements.append((actual,expected))

    def describe(term):
        value = term.sexpr()
        tick("display_bytes",len(value.encode()))
        require(len(value.encode()) <= 256, "tail projection finite word display")
        return value

    try:
        require(row["mutant"] is None and row["trace"] == [p for p,_,_,_ in TEMPLATE],
                "tail projection original complete path only")
        require(len(model.h) == 28 and len(FRAME_OFFSETS) == len(set(FRAME_OFFSETS)) == 15
                and all(offset % 8 == 0 for offset in FRAME_OFFSETS),
                "tail projection fixed aligned frame catalogue")
        expected = (model.work,model.wlen,model.result,model.saved_rbp,model.return_pc)
        for offset,value,h in zip(INITIAL_OFFSETS,expected,model.h[-5:]):
            original_load = load_word(model.initial,f+b(offset))
            require(h.eq(original_load == value), "tail projection unchanged initial equality")
            frame[offset] = value
            known(original_load,value)
        addresses = {offset:normal(f+b(offset)) for offset in FRAME_OFFSETS}
        by_identity = {address.get_id():offset for offset,address in addresses.items()}
        require(len(by_identity) == 15, "tail projection distinct canonical frame words")
        guards = []
        for address in addresses.values():
            tick("guards")
            guards.append(model.inside(address,8,model.stack_lo,model.stack_hi))
        expected_external = ((model.work+b(24),b(1)), (model.result,b(256)))
        normalized_external = tuple(normal(address) for address,_ in expected_external)
        events = row["memory_events"]
        require(type(events) is list and len(events) == 25, "tail projection complete memory ledger")
        state["phase"] = "word_event_induction"
        for index,event in enumerate(events):
            tick("events")
            require(type(event) is tuple and len(event) == 5, "tail projection event shape")
            kind,before,address,value,after = event
            require(before.eq(current), "tail projection consecutive original memory")
            canonical = normal(address)
            offset = by_identity.get(canonical.get_id())
            if offset is not None:
                require(canonical.eq(addresses[offset]), "tail projection exact frame address")
            if kind == "load":
                tick("loads")
                require(after.eq(before) and value.eq(load_word(current,address))
                        and offset in frame, "tail projection original complete word load")
                expected_value = frame[offset]
                known(value,expected_value)
                state["events"].append({"index":index,"kind":"load","frame_offset":offset,
                                        "value":describe(expected_value)})
            elif kind == "store":
                tick("stores")
                require(after.eq(store_word(current,address,value)),
                        "tail projection original complete word store")
                canonical_value = normal(value)
                if offset is not None:
                    tick("private_stores")
                    frame[offset] = canonical_value
                    location = {"frame_offset":offset}
                else:
                    tick("external_stores")
                    order = len(external)
                    require(order < 2 and canonical.eq(normalized_external[order])
                            and canonical_value.eq(expected_external[order][1]),
                            "tail projection exact ordered external writes")
                    external.append(expected_external[order])
                    location = {"external_order":order}
                state["events"].append({"index":index,"kind":"store",**location,
                                        "value":describe(canonical_value)})
                current = after
            else:
                raise ValueError("tail projection unsupported memory event")
        require(current.eq(row["memory"]) and len(external) == 2,
                "tail projection full final Array linked")
        state["phase"] = "external_projection"
        projected = model.initial
        for address,value in external:
            tick("guards")
            guards.append(z.And(z.ULE(address,b((1 << 64)-9)),
                model.separate(address,address+b(8),model.stack_lo,model.stack_hi)))
            projected = store_word(projected,address,value)
        tick("observation_selects",2)
        outside = z.Not(model.inside(model.address,1,model.stack_lo,model.stack_hi))
        mismatch = z.And(outside,z.Select(projected,model.address) !=
                                 z.Select(model.spec,model.address))
        state["phase"] = "complete_return_projection"
        r = row["registers"]
        require(tuple(model.initial_saved) == RETURN_COMPONENTS[5:],
                "tail projection unchanged five preserved registers")
        actual = (r["rax"],r["rdx"],r["rsp"],r["rbp"],row["return_pc"],
                  *(r[name] for name in RETURN_COMPONENTS[5:]))
        expected = (b(256),model.result,f+b(16),model.saved_rbp,model.return_pc,
                    *(model.initial_saved[name] for name in RETURN_COMPONENTS[5:]))
        require(type(original_wrong_return) is list and len(original_wrong_return) == 10
                and z.Or(*(a != e for a,e in zip(actual,expected))).eq(
                    z.Or(*original_wrong_return)),
                "tail projection complete original return goal identity")
        state["original_return_goal_checked"] = True
        return_mismatch = []
        for name,a,e in zip(RETURN_COMPONENTS,actual,expected):
            tick("return_values")
            return_mismatch.append(normal(a) != e)
            state["return_components"].append(name)
        require(state["rewrite_returns"] == 64 and counts == {"events":25,"loads":13,"stores":12,"private_stores":10,
                "external_stores":2,"rewrites":64,"structural_byte_terms":256,
                "observation_selects":2,"guards":17,"return_values":10,
                "display_bytes":counts["display_bytes"]},
                "tail projection complete finite work")
        guard_failure = z.Not(z.And(*guards))
        goals = (z.Or(guard_failure,mismatch), z.Or(guard_failure,z.Or(*return_mismatch)))
        state.update(complete=True,phase="complete",guards_are_query_goals_not_assumptions=True,
                     initial_word_equalities=5,canonical_frame_words=15,
                     full_original_memory_chain_checked=True,ordered_external_writes=2,
                     private_callee_projection_requires_original_query_3=True,
                     complete_return_ABI_retained=True,
                     semantic_rule="each original mismatch implies guard failure or its projected mismatch")
        model.checkpoint()
        return goals
    except BaseException as exc:
        state["complete"] = False
        state["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
        raise
