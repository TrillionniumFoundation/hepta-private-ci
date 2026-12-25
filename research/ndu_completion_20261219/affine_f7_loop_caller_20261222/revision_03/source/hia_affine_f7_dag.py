"""Bounded lossless SMT-LIB DAG macros; no rewrite, fresh free variable, or solver call."""
from hashlib import sha256
import json
import time
from .hia_safe_core import require

SERIALIZATION_PROFILE = "ndu.f7.smtlib-shared-dag-exact-roundtrip.v3"
DAG_LIMITS = {
    "assertions":64, "nodes":65536, "edges":262144, "arity":8192,
    "free_constants":256, "depth":4096, "sort_bytes":96, "atom_bytes":256,
    "query_bytes":1048576, "identity_bytes":33554432,
    "parser_calls":1, "extra_solver_checks":0,
}
PREFIX = "__f7d"
# Fixed Z3 4.15.4 declaration kinds; internal display names are not SMT-LIB heads.
# Values were read from the retained z3consts.py, SHA256 59737a55612e9bddb33f7ec4a27db9fbc880a92053fa8a88919fcc934e1f7573.
SIMPLE = {
    258:"=", 259:"distinct", 265:"not", 261:"and", 262:"or",
    264:"xor", 266:"=>", 260:"ite",
    1028:"bvadd", 1029:"bvsub", 1030:"bvmul", 1027:"bvneg",
    1049:"bvand", 1050:"bvor", 1052:"bvxor", 1051:"bvnot",
    1064:"bvshl", 1065:"bvlshr", 1066:"bvashr",
    1045:"bvult", 1041:"bvule", 1047:"bvugt", 1043:"bvuge",
    1046:"bvslt", 1042:"bvsle", 1048:"bvsgt", 1044:"bvsge",
    1056:"concat", 769:"select", 768:"store",
}
PARAMETERIZED = {1059:"extract",1058:"zero_extend",1057:"sign_extend",770:"const"}


def serialize_exact(z, theory, assertions, state):
    """Return a self-contained script and the same ordered assertion ASTs."""
    checkpoint,ctx = theory.check_time,theory.ctx
    state.update(profile=SERIALIZATION_PROFILE,limits=dict(DAG_LIMITS),complete=False,
                 phase="inventory",nodes=0,edges=0,walk_pops=0,maximum_depth=0,
                 free_constants=0,macro_definitions=0,emitted_bytes=0,
                 emitted_terms=0,identity_bytes=0,parser_calls=0,parser_returned=False,
                 roundtrip_equal_assertions=0,
                 solver_assertions_equal=False,extra_solver_checks=0)
    roots = list(assertions)
    require(1 <= len(roots) <= DAG_LIMITS["assertions"],"f7 DAG assertion count")
    require(all(z.is_bool(n) and n.ctx == ctx for n in roots),"f7 DAG Boolean roots/context")
    state["assertions"] = len(roots)
    nodes,children,colors,uses,order,atoms,heads,sorts,free = {},{},{},{},[],{},{},{},{}

    def sort_text(s):
        key = s.get_id()
        if key not in sorts:
            kind = s.kind()
            allowed = (kind == z.Z3_BOOL_SORT or
                       kind == z.Z3_BV_SORT and 1 <= s.size() <= 64 or
                       kind == z.Z3_ARRAY_SORT and s.domain().kind() == z.Z3_BV_SORT
                       and s.domain().size() == 64 and s.range().kind() == z.Z3_BV_SORT
                       and s.range().size() == 8)
            require(allowed,"f7 DAG bounded Bool/BV/byte-array sort")
            text = s.sexpr()
            require(len(text.encode()) <= DAG_LIMITS["sort_bytes"],"f7 DAG sort text cap")
            sorts[key] = text
        return sorts[key]

    for node in roots:
        uses[node.get_id()] = uses.get(node.get_id(),0)+1
    pending = [(n,False,1) for n in reversed(roots)]
    while pending:
        checkpoint()
        node,closing,depth = pending.pop()
        state["walk_pops"] += 1
        require(state["walk_pops"] <= 2*DAG_LIMITS["nodes"]+DAG_LIMITS["edges"]
                +DAG_LIMITS["assertions"],"f7 DAG traversal work cap")
        key = node.get_id()
        if closing:
            require(colors.get(key) == 1,"f7 DAG topological completion")
            colors[key] = 2
            order.append(key)
            continue
        if colors.get(key) == 2:
            continue
        require(colors.get(key) != 1,"f7 DAG cycle")
        require(z.is_app(node) and node.ctx == ctx and depth <= DAG_LIMITS["depth"],
                "f7 DAG quantifier-free application/depth/context")
        state["maximum_depth"] = max(state["maximum_depth"],depth)
        state["nodes"] += 1
        require(state["nodes"] <= DAG_LIMITS["nodes"],"f7 DAG node cap")
        nodes[key],colors[key] = node,1
        sort_text(node.sort())
        count = node.num_args()
        require(count <= DAG_LIMITS["arity"],"f7 DAG single-node arity cap")
        state["edges"] += count
        require(state["edges"] <= DAG_LIMITS["edges"],"f7 DAG edge cap")
        args = [node.arg(i) for i in range(count)]
        children[key] = tuple(n.get_id() for n in args)
        declaration = node.decl()
        name,kind = str(declaration.name()),declaration.kind()
        if count == 0:
            require(kind == z.Z3_OP_UNINTERPRETED or z.is_bv_value(node)
                    or z.is_true(node) or z.is_false(node),"f7 DAG supported atom")
            token = node.sexpr()
            require(len(token.encode()) <= DAG_LIMITS["atom_bytes"],"f7 DAG atom text cap")
            atoms[key] = token
            if kind == z.Z3_OP_UNINTERPRETED:
                require(not name.startswith(PREFIX),"f7 DAG fresh macro namespace")
                require(name not in free or free[name] == key,"f7 DAG unambiguous constant name")
                free[name] = key
                state["free_constants"] = len(free)
                require(len(free) <= DAG_LIMITS["free_constants"],"f7 DAG free constant cap")
        else:
            require(kind != z.Z3_OP_UNINTERPRETED,"f7 DAG no unregistered function symbol")
            params = declaration.params()
            if kind in SIMPLE:
                require(params == [],"f7 DAG plain operator parameters")
                heads[key] = SIMPLE[kind]
            elif kind == 1059:
                require(len(params) == 2 and all(type(p) is int for p in params)
                        and 0 <= params[1] <= params[0] < 64 and count == 1,
                        "f7 DAG extract parameters")
                heads[key] = "(_ extract "+str(params[0])+" "+str(params[1])+")"
            elif kind in (1058,1057):
                require(len(params) == 1 and type(params[0]) is int and 0 <= params[0] < 64
                        and count == 1,"f7 DAG extension parameters")
                heads[key] = "(_ "+PARAMETERIZED[kind]+" "+str(params[0])+")"
            elif kind == 770 and node.sort().kind() == z.Z3_ARRAY_SORT:
                require(count == 1,"f7 DAG constant-array arity")
                heads[key] = "(as const "+sort_text(node.sort())+")"
            else:
                raise ValueError("f7 DAG unsupported operator:"+name+" kind="+str(kind))
        pending.append((node,True,depth))
        for arg in reversed(args):
            uses[arg.get_id()] = uses.get(arg.get_id(),0)+1
            pending.append((arg,False,depth+1))
    checkpoint()
    fingerprints = {}
    for key in order:
        checkpoint()
        descriptor = {"sort":sort_text(nodes[key].sort()),"kind":nodes[key].decl().kind(),
                      "atom":atoms.get(key),"head":heads.get(key),
                      "children":[fingerprints[k] for k in children[key]]}
        data = (json.dumps(descriptor,sort_keys=True,separators=(",",":"))+"\n").encode()
        state["identity_bytes"] += len(data)
        require(state["identity_bytes"] <= DAG_LIMITS["identity_bytes"],"f7 DAG identity byte cap")
        fingerprints[key] = sha256(data).hexdigest()
    state["original_assertion_sha256"] = [fingerprints[n.get_id()] for n in roots]
    aliases = {key:PREFIX+str(i) for i,key in enumerate(
        k for k in order if k not in atoms and uses[k] > 1)}
    state["macro_definitions"] = len(aliases)
    state["phase"] = "emit"
    output = bytearray()
    suffix = b"(check-sat)\n"

    def put(text):
        checkpoint()
        raw = text.encode("utf-8")
        attempted = len(output)+len(raw)+len(suffix)
        state["attempted_query_bytes"] = attempted
        require(attempted <= DAG_LIMITS["query_bytes"],"f7 DAG query byte cap")
        output.extend(raw)
        state["emitted_bytes"] = len(output)

    def term(key,expand=False):
        work = [(key,expand)]
        while work:
            checkpoint()
            token = work.pop()
            if isinstance(token,str):
                put(token)
                continue
            ident,force = token
            state["emitted_terms"] += 1
            require(state["emitted_terms"] <= state["edges"]+state["nodes"]+len(roots),
                    "f7 DAG linear term emission cap")
            if ident in aliases and not force:
                put(aliases[ident])
            elif ident in atoms:
                put(atoms[ident])
            else:
                put("("+heads[ident])
                work.append(")")
                for child in reversed(children[ident]):
                    work.append((child,False))
                    work.append(" ")

    for key in free.values():
        put("(declare-fun "+atoms[key]+" () "+sort_text(nodes[key].sort())+")\n")
    for key in order:
        if key in aliases:
            put("(define-fun "+aliases[key]+" () "+sort_text(nodes[key].sort())+" ")
            term(key,True)
            put(")\n")
    for node in roots:
        put("(assert ")
        term(node.get_id())
        put(")\n")
    checkpoint()
    state["phase"] = "exact_roundtrip"
    body = bytes(output)
    state["parser_calls"] += 1
    before = time.monotonic()
    try:
        parsed = z.parse_smt2_string(body.decode("utf-8"),ctx=ctx)
        state["parser_returned"] = True
    finally:
        state["parser_elapsed_seconds"] = time.monotonic()-before
    checkpoint()
    require(len(parsed) == len(roots),"f7 DAG exact assertion count")
    for original,reconstructed in zip(roots,parsed):
        checkpoint()
        require(reconstructed.eq(original),"f7 DAG exact structural roundtrip")
        state["roundtrip_equal_assertions"] += 1
    state.update(complete=True,phase="complete",query_bytes=len(body)+len(suffix),
                 original_free_constants_preserved=True,additional_free_constants=0,
                 rewritten_or_simplified_assertions=0)
    return body+suffix,list(parsed)
