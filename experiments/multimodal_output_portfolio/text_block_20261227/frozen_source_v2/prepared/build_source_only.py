"""Copy existing source words and metadata only; never import candidate modules."""
from pathlib import Path
import ast, hashlib, json

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
T1 = PROJECT / 'ndu_text_block_owner_source_v1'
OLD = PROJECT / 'ndu_missing_text_hard_head_profile_v2/source'

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        if f.write(raw) != len(raw): raise OSError('Short source write')
    if path.read_bytes() != raw: raise OSError('Source readback differs')

def main():
    candidates = {}
    for folder in (T1/'vendor', OLD/'legacy/vendor', OLD/'legacy/runner', OLD/'legacy/source', OLD/'native'):
        for path in folder.glob('*.py'):
            candidates.setdefault(path.stem, []).append(path)
    roots = ['natural400_adaptive_actor_core','natural400_input','natural400_heads',
        'initial_walsh_field','learned_mass_readout','natural400_learned_composed',
        'natural400_media','memory_codec','neural_media_codecs','qvi_batch',
        'natural400_kernel','natural400_common','prefix_output_control',
        'native_c0_client','native_weighted_adapter','ndu_weighted_driver',
        'n4_retention','n4_meter','n4_return_pack','n4_return_reader','n4_fraction',
        'natural400_runtime','actor72_io','actor72_support']
    # Typed decoding is inert in this profile; the frozen original module is
    # copied separately because its former location was legacy/source.
    selected = {}; queue = list(roots)
    while queue:
        name = queue.pop()
        if name in selected: continue
        options = candidates.get(name)
        if not options: raise ValueError('Missing frozen module '+name)
        first = options[0]; raw = first.read_bytes()
        if any(p.read_bytes() != raw for p in options):
            raise ValueError('Ambiguous frozen module bytes '+name)
        selected[name] = first
        node = ast.parse(raw, filename=str(first))
        for item in ast.walk(node):
            imports = [a.name.split('.')[0] for a in item.names] if isinstance(item,ast.Import) else ([item.module.split('.')[0]] if isinstance(item,ast.ImportFrom) and item.module else [])
            for dependency in imports:
                if dependency in candidates and dependency not in selected:
                    queue.append(dependency)
    records = {}
    for name, origin in sorted(selected.items()):
        raw = origin.read_bytes(); rel = 'source/vendor/'+name+'.py'
        put(ROOT/rel, raw); records[rel] = {'origin':str(origin),**pin(raw),'arithmetic_modified':False}
    for name in ('text_block.py','text_block_budget.py','text_block_generation.py'):
        raw = (T1/'source'/name).read_bytes()
        rel = 'source/original_t/'+name
        put(ROOT/rel,raw); records[rel] = {'origin':str(T1/'source'/name),**pin(raw),'arithmetic_modified':False}
    raw = (OLD/'legacy/source/a72g_typed.py').read_bytes()
    put(ROOT/'source/vendor/a72g_typed.py',raw)
    records['source/vendor/a72g_typed.py']={'origin':str(OLD/'legacy/source/a72g_typed.py'),**pin(raw),'arithmetic_modified':False}
    # The only v1 generation delta closes the before-call snapshot failure
    # window. Original source above remains immutable and independently pinned.
    raw = (T1/'source/text_block_generation.py').read_text()
    before = "        budget.begin(label,spec[label])\n        meter.snapshot('T_'+mode+'_budget_before',budget.record())\n        try:\n            value=meter.call('T_'+mode+'_'+label,fn,*args,**kwargs)"
    after = "        try:\n            budget.begin(label,spec[label])\n            meter.snapshot('T_'+mode+'_budget_before',budget.record())\n            value=meter.call('T_'+mode+'_'+label,fn,*args,**kwargs)"
    if raw.count(before) != 1: raise ValueError('Original exact exception-window fragment')
    revised = raw.replace(before,after).encode()
    put(ROOT/'source/research/text_block_generation.py',revised)
    import difflib
    diff = ''.join(difflib.unified_diff(raw.splitlines(True),revised.decode().splitlines(True),
        fromfile='v1/text_block_generation.py',tofile='v2/text_block_generation.py'))
    put(ROOT/'V1_EXCEPTION_WINDOW_ONLY.patch',diff.encode())
    for name, origin in {
        'SCIPY_ENVIRONMENT_DISCOVERY.original.json':OLD/'bindings/SCIPY_ENVIRONMENT_DISCOVERY.original.json',
        'ENVIRONMENT_LOCK.json':OLD/'legacy/bindings/ENVIRONMENT_LOCK.json',
        'NATIVE_ORIGIN.json':OLD/'bindings/NATIVE_ORIGIN.json',
        'OWNER_ARCHIVE_IDENTITIES.original.json':PROJECT/'root_missing_text_actual_v2/originals/OWNER_ARCHIVE_IDENTITIES.json',
        'OBSERVED_MANIFEST.original.json':ROOT/'input_audit/OBSERVED_MANIFEST.json',
        'EMBEDDING_MANIFEST.original.json':ROOT/'input_audit/EMBEDDING_MANIFEST.json',
    }.items():
        raw=origin.read_bytes();rel='source/bindings/'+name;put(ROOT/rel,raw)
        records[rel]={'origin':str(origin),**pin(raw),'arithmetic_modified':False}
    put(ROOT/'DEPENDENCIES.json',(json.dumps(records,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({'copied':len(records),'new_generation_delta':pin(revised),
        'candidate_imports':0,'scientific_calls':0},sort_keys=True))

if __name__=='__main__': main()
