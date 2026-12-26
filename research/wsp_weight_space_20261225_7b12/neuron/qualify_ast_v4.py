"""Check frozen AST serialization using official CPython 3.13 dump code."""
import ast
import sys
from pathlib import Path
import cloud_features
import io_tools as c

HERE=Path(__file__).resolve().parent
p3=c.load(HERE/'cloud_development44_v3/DEVELOPMENT44_PROTOCOL.json')
p4=c.load(HERE/'cloud_development44_v4/DEVELOPMENT44_PROTOCOL.json')
excluded={'execution_revision','code_pins'}
added={'inherited_completed_shard0','failed_predecessor_shard1','ast_serialization_contract'}
assert set(p4)==set(p3)|added
unchanged=[k for k in p3 if k not in excluded]
assert all(p3[k]==p4[k] for k in unchanged)
changed=[n for n in p3['code_pins'] if p3['code_pins'][n]!=p4['code_pins'][n]]
assert changed==['cloud_features.py']
assert c.pin(c.read(HERE/'cloud_features.py'))==p4['code_pins']['cloud_features.py']
official=c.module(HERE/'reference/cpython313_dump.py','cpython313_dump')
source_root=HERE.parent/'root/transfer/qp_originals/materials/source_closure/selected/event/inputs/original_sources'
results={}
for name in cloud_features.WHITELIST:
    raw=c.read(source_root/name,p4['original_source_pins'][name])
    tree,newpin=cloud_features.selected(raw,name)
    legacy=c.pin(ast.dump(tree,include_attributes=False).encode())
    with_empty=c.pin(official.dump(tree,include_attributes=False,show_empty=True).encode())
    assert legacy==newpin==with_empty==p3['selected_AST_pins'][name]==p4['selected_AST_pins'][name]
    results[name]=dict(source=c.pin(raw),legacy312=legacy,compatibility=with_empty,equal=True)
build=c.load(HERE/'cloud_development44_v4/BUILD_RECEIPT.json')
src=build['shards'][0]['source'];c.read(HERE/'cloud_development44_v4'/src['file'],src)
receipt=dict(completed=True,python=sys.version,original_model_forwards=0,gradient_steps=0,new_worlds=0,
    official_source=dict(repository='python/cpython',ref='v3.13.18',file='Lib/ast.py',blob='37b20206b8af4fda67c631fd010eda0008985511',extracted_dump=c.pin(c.read(HERE/'reference/cpython313_dump.py'))),
    scope='Official 3.13 dump(show_empty=True) applied to identical 3.12 parsed AST nodes; actual 3.13 Actor/array bits still required on cloud before optimization',
    results=results,scientific_keys_unchanged=unchanged,changed_code_files=changed,source=src,
    successful_shard0_inherited_without_replay=True,dispatch_ready=True)
print(c.save(HERE,'AST_SERIALIZATION_COMPATIBILITY_V4.json',receipt))
