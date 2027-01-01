"""Load only fixed SCAN data source and the unmodified test_rows function AST."""
from __future__ import annotations
import ast, sys, types
from pathlib import Path
import audit_common as C

def reconstruct(np,inputs,private,due):
    capture={"rng":[]}; permutations={}
    class GeneratorProxy:
        def __init__(self,g): self.g=g
        def permutation(self,n):
            due(); k=C.COUNTS["permutation_attempts"]
            C.need(k<2 and isinstance(n,int) and n>0,"exactly two scalar-size permutations")
            C.COUNTS["permutation_attempts"]+=1
            before=self.g.bit_generator.state
            value=self.g.permutation(n)
            C.COUNTS["permutation_returns"]+=1
            C.need(value.dtype==np.dtype("int64") and value.shape==(n,),"permutation identity")
            C.need(np.array_equal(np.sort(value),np.arange(n,dtype=np.int64)),"permutation bijection")
            name=("old","new")[k]; permutations[name]=value.copy()
            capture["rng"].append({"ordinal":k,"part":name,"n":n,"method":"Generator.permutation",
                "state_before":before,"state_after":self.g.bit_generator.state,
                "returned_array_sha256":C.sha(value.tobytes(order="C"))})
            return value
    class RandomProxy:
        def default_rng(self,seed):
            C.need(C.COUNTS["generator_attempts"]==0 and seed==[100,1301],"one original split seed")
            C.COUNTS["generator_attempts"]+=1
            g=np.random.default_rng(seed)
            C.COUNTS["generator_returns"]+=1
            C.need(type(g.bit_generator).__name__=="PCG64","fixed PCG64")
            return GeneratorProxy(g)
    class NumpyProxy:
        random=RandomProxy()
        def __getattr__(self,name): return getattr(np,name)
    source=Path(inputs["data_source"]["path"]).read_text(encoding="utf-8")
    example=Path(inputs["example_source"]["path"]).read_text(encoding="utf-8")
    module=types.ModuleType("fixed_scan_data_gold_audit_v1")
    module.__file__=inputs["data_source"]["path"]
    sys.modules[module.__name__]=module
    C.COUNTS["data_module_compile_attempts"]+=1
    exec(compile(source,module.__file__,"exec",dont_inherit=True),module.__dict__)
    C.COUNTS["data_module_exec_returns"]+=1
    C.need(module.E13_SPLIT_SEED==100 and module.SPLIT_STREAMS["addprim_jump"]==1301,
           "official seed and stream")
    C.need(module.SEQ_LEN==59 and module.OUT_SLOTS==48 and module.IGNORE==-1,"fixed sequence")
    # Exact original arrays are returned; wrapper only logs RNG and captures the built split.
    module.np=NumpyProxy()
    def build(raw,condition):
        C.need(C.COUNTS["condition_builder_attempts"]==0,"one builder")
        C.COUNTS["condition_builder_attempts"]+=1
        built=module.build_condition_splits(raw,condition)
        C.COUNTS["condition_builder_returns"]+=1
        capture["built"]=built
        return built
    facade=types.SimpleNamespace(build_condition_splits=build,
                                PART_NEW=module.PART_NEW,PART_OLD=module.PART_OLD)
    tree=ast.parse(example)
    selected=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="test_rows"]
    C.need(len(selected)==1,"one original test_rows AST")
    constants={}
    for node in tree.body:
        if isinstance(node,ast.Assign):
            for t in node.targets:
                if isinstance(t,ast.Name) and t.id in ("CONDITION","TEST_SHA256"):
                    constants[t.id]=ast.literal_eval(node.value)
            if isinstance(node.targets[0],ast.Tuple):
                names=[t.id for t in node.targets[0].elts if isinstance(t,ast.Name)]
                if names==["N_TEST_NEW","N_TEST_OLD"]:
                    constants.update(zip(names,ast.literal_eval(node.value)))
    C.need(constants=={"CONDITION":"addprim_jump",
        "TEST_SHA256":"32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a",
        "N_TEST_NEW":2568,"N_TEST_OLD":1000},"fixed official test constants")
    one=ast.Module(body=[ast.ImportFrom(module="__future__",
        names=[ast.alias(name="annotations")],level=0),selected[0]],type_ignores=[])
    ast.fix_missing_locations(one)
    env={"np":np,"S":facade,"params_sha256":lambda x:C.canonical(np,x),
         "ReplayError":RuntimeError,"Path":Path,**constants}
    C.COUNTS["test_function_compile_attempts"]+=1
    exec(compile(one,inputs["example_source"]["path"]+":test_rows_only","exec"),env)
    C.COUNTS["test_builder_attempts"]+=1
    new,old=env["test_rows"](Path(inputs["raw_root"]),private)
    C.COUNTS["test_builder_returns"]+=1
    C.need(C.COUNTS["generator_returns"]==1 and C.COUNTS["permutation_returns"]==2,
           "actual generator/permutation counts")
    return module,new,old,constants,capture,permutations
