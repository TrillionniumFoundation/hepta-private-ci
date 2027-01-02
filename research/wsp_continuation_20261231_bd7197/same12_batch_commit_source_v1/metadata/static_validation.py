"""Source/AST/identity metadata only. Never imports task source or private input."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

def sha(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read_json(path):
    return json.loads(path.read_bytes())

def main():
    index = read_json(ROOT/"UPSTREAM_SOURCE_INDEX.json")
    changes = read_json(ROOT/"SOURCE_DELTA.json")
    changed = {x["path"]:x for x in changes["modified"]}
    all_files = {}
    for entry in index["files"]:
        path = entry["path"]
        raw = (ROOT/path).read_bytes()
        expected = changed[path]["next"] if path in changed else entry
        assert sha(raw) == {k:expected[k] for k in ("bytes","sha256")}, path
        all_files[path] = sha(raw)
    for entry in changes["added"]:
        raw=(ROOT/entry["path"]).read_bytes()
        assert sha(raw)=={k:entry[k] for k in ("bytes","sha256")},entry["path"]
        all_files[entry["path"]]=sha(raw)
    parsed=[]
    for directory in ("source","tests","metadata"):
        for path in sorted((ROOT/directory).rglob("*.py")):
            ast.parse(path.read_bytes(),filename=str(path))
            parsed.append(str(path.relative_to(ROOT)))
    old_control=(ROOT/"basis/record_flush/control.py").read_text()
    new_control=(ROOT/"source/control.py").read_text()
    normalized=new_control.replace("batch-commit-r1","record-flush-r1").replace(
        "batch-commit-bd719729-r1","record-flush-bd719729-r1")
    assert normalized==old_control
    def assigned(tree,name):
        return next(n.value for n in tree.body if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id==name for t in n.targets))
    original_resource=assigned(ast.parse(old_control),"RESOURCE")
    assert ast.dump(assigned(ast.parse(new_control),"RESOURCE"))==ast.dump(original_resource)
    old_science=(ROOT/"basis/record_flush/science.py").read_text()
    new_science=(ROOT/"source/science.py").read_text()
    barriers=[
        '    evidence.commit_barrier("fixtures_acceptance")\n',
        '    evidence.commit_barrier("shared_acceptance")\n',
        '            evidence.commit_barrier(label+"_acceptance")\n']
    stripped=new_science
    for text in barriers:
        assert stripped.count(text)==1
        assert text+'    a.due()' in stripped or text+'            a.due()' in stripped
        stripped=stripped.replace(text,"")
    assert stripped==old_science
    old_decoder=(ROOT/"basis/record_flush/evidence_decode.py").read_text()
    new_decoder=(ROOT/"source/evidence_decode.py").read_text()
    def strip_docs(tree):
        for node in ast.walk(tree):
            if isinstance(node,(ast.Module,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                if node.body and isinstance(node.body[0],ast.Expr) and isinstance(node.body[0].value,ast.Constant) and isinstance(node.body[0].value.value,str):
                    node.body.pop(0)
        return tree
    assert ast.dump(strip_docs(ast.parse(old_decoder)))==ast.dump(strip_docs(ast.parse(new_decoder)))
    old_worker=(ROOT/"basis/record_flush/run_worker.py").read_text()
    new_worker=(ROOT/"source/run_worker.py").read_text()
    start=new_worker.index("            # No IO/retry in this prefix report.")
    end=new_worker.index("        if metrics is not None:",start)
    assert new_worker[:start]+new_worker[end:]==old_worker
    forbidden={"rational","dense_qp","schur_projection","numpy","torch","subprocess","socket","fractions"}
    for path in ("source/durability_batch.py","source/evidence_codec.py","source/phase_metrics.py"):
        tree=ast.parse((ROOT/path).read_bytes())
        names=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import): names.extend(a.name for a in node.names)
            if isinstance(node,ast.ImportFrom):
                names.append(node.module or "")
                names.extend(a.name for a in node.names)
        assert not (set(names)&forbidden),(path,names)
    result={"schema":"hepta.same12.batch-commit.source-static.v1",
            "all_source_bytes":all_files,"active_python_files":len(all_files),
            "unchanged_upstream_python":len(index["files"])-len(changed),
            "modified_upstream_python":sorted(changed),
            "additional_python":[x["path"] for x in changes["added"]],
            "AST_parsed_files":parsed,"control_only_namespace":True,
            "RESOURCE_AST_equal":True,"three_barriers_before_original_due":True,
            "science_text_equal_after_exact_three_lines_removed":True,
            "decoder_AST_equal_ignoring_documentation":True,
            "worker_only_failure_prefix_report":True,"IO_modules_no_scientific_import":True,
            "scientific_module_imports":0,"private_input_reads":0,
            "optimizer_calls":0,"H_calls":0,"scientific_execution_admitted":False}
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    assert len(sys.argv)==2
    out=Path(sys.argv[1])
    fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            assert n>0
            view=view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    assert out.read_bytes()==raw
    print(json.dumps({"result":sha(raw),"source_files":len(all_files),
                      "unchanged":result["unchanged_upstream_python"],
                      "AST_files":len(parsed),"target_calls":0},sort_keys=True))

if __name__=="__main__":
    main()
