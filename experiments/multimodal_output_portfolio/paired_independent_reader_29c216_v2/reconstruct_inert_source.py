"""Source/AST-only extraction from a complete pinned published source tree."""
from pathlib import Path
import ast
import hashlib
import json
import os

BASE = Path('/workspace/scratch/29c21622cfa1/hepta-private-ci/experiments/multimodal_output_portfolio/hard_lower_paired_29c216_v2/source_v2')
OUT = Path(__file__).resolve().parent
MF = 'aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'

def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def main():
    manifest_raw = (BASE/'SOURCE_MANIFEST.json').read_bytes()
    assert hashlib.sha256(manifest_raw).hexdigest() == MF
    manifest = json.loads(manifest_raw); pins = {}; outputs = {}
    def original(name):
        raw=(BASE/name).read_bytes(); assert identity(raw)==manifest['files'][name]
        pins[name]=identity(raw); return raw
    def save(name,raw):
        path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists(): assert path.read_bytes()==raw
        else:
            with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        if name.endswith('.py'):compile(ast.parse(raw,filename=name),name,'exec')
        outputs[name]=identity(raw)
    raw=original('dependencies/base/runner/mm4_typed.py')
    text=raw.decode('utf8'); lines=text.splitlines(keepends=True);tree=ast.parse(text)
    def fragment(node):
        first=min([node.lineno]+[x.lineno for x in getattr(node,'decorator_list',[])])
        return ''.join(lines[first-1:node.end_lineno])
    top={n.name:n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    names=('word_bytes','scalar_cell','scalar_value')
    methods=('__init__','_part','_build','node','_pool_value','_members','validate','materialize','close')
    constants=('GRAPH_SCHEMA','PART_SCHEMA','INERT','MAX_NODES','MAX_VISITS','MAX_DEPTH','MAX_PARTS',
        'NODE_BYTES','MAX_NODE_LINE','POOL_BYTES','MAX_ARRAY_BYTES','MAX_ARRAY_WORD_BYTES','MAX_INT_BITS',
        'MAX_STRING_BYTES','MAX_POOL_ITEMS','MISSING','REGISTRY_SHA','_raw','CLASS_FIELDS')
    assignments={n.targets[0].id:n for n in tree.body if isinstance(n,ast.Assign)
                 and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
    header='''"""Exact selected inert functions from pinned mm4_typed; no live restore."""
from array import array
from collections import OrderedDict
from fractions import Fraction
from pathlib import Path
import hashlib,struct
import numpy as np
from inert_json import parse_json
'''
    chunks=[header]+[fragment(assignments[name]) for name in constants]+['del _raw\n\n']
    chunks.extend(fragment(top[name])+'\n' for name in names)
    cls=top['GraphView']; method_map={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
    chunks.append('class GraphView:\n'+fragment(cls.body[0])+'\n')
    chunks.extend(fragment(method_map[name])+'\n' for name in methods)
    generated=''.join(chunks).encode();generated_tree=ast.parse(generated)
    out_top={n.name:n for n in generated_tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    comparison=[]
    for name in names:
        assert ast.dump(top[name],include_attributes=False)==ast.dump(out_top[name],include_attributes=False)
        comparison.append(name)
    out_methods={n.name:n for n in out_top['GraphView'].body if isinstance(n,ast.FunctionDef)}
    assert set(out_methods)==set(methods)
    for name in methods:
        assert ast.dump(method_map[name],include_attributes=False)==ast.dump(out_methods[name],include_attributes=False)
        comparison.append('GraphView.'+name)
    save('source/inert_graph.py',generated)
    source=original('dependencies/base/vendor/n4_return_pack.py').decode();nodes=ast.parse(source)
    node=next(n for n in nodes.body if isinstance(n,ast.FunctionDef) and n.name=='parse_json')
    pure=('"""Exact retained JSON parser; append/framing writer deliberately absent."""\n'
          'import json,math\nimport n4_fraction\n\n'+ast.get_source_segment(source,node)+'\n').encode()
    assert ast.dump(ast.parse(pure).body[-1],include_attributes=False)==ast.dump(node,include_attributes=False)
    save('source/inert_json.py',pure)
    save('source/n4_fraction.py',original('dependencies/base/vendor/n4_fraction.py'))
    save('source/CLASS_REGISTRY.json',original('dependencies/base/runner/CLASS_REGISTRY.json'))
    registry=json.loads((OUT/'source/CLASS_REGISTRY.json').read_bytes());assert len(registry['classes'])==27
    report={'schema':'ndu.paired.inert-source-extraction.recovery-v2','source_manifest_sha256':MF,
            'originals':pins,'outputs':outputs,'ast_equal_functions':comparison+['parse_json'],
            'exact_copy_files':['source/n4_fraction.py','source/CLASS_REGISTRY.json'],
            'registry_types':27,'candidate_imports':0,'candidate_functions_called':0,
            'live_restore_or_encoder_included':False,'old_reader_identity_claimed':False}
    save('INERT_EXTRACTION.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({'files':outputs,'ast_equal_functions':len(comparison)+1,'candidate_calls':0}))

if __name__=='__main__':main()
