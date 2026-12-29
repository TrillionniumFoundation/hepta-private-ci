"""Compare only the 25 supported upstream paths against fixed, locally applied COLD sources."""
import argparse
from pathlib import Path
import json
import difflib
import tempfile
from hashlib import sha256

from hostbundle import COLD,BASE,read,need,blob_id,sha
from job import apply_delta

TARGET='609a143a389f109c630f5b96b0b9ff3f30bb829e'
SET='5c6155de47c6d442316755b6a75a1760670e3b943a08dcf3e6d7fe33e6a98b28'
NOTES={
    'cell_journal.rs':'Function signature wrapping and trailing comma',
    'cell_journal_export.rs':'Two CJ04 doc lines only',
    'cell_journal_tests.rs':'One blank line',
    'cell_mixed_journal_tests.rs':'COLD adds next_snapshot test module',
    'cell_owner.rs':'Two snapshot lookups use equivalent Option.map before ok_or',
    'cell_temporal_journal_tests.rs':'Unused Current readout fixture removed in main',
    'cell_types.rs':'Two dormant and retired error variants removed in main',
    'lib.rs':'Module declaration order',
}


def compare(early,later):
    source=later/'research/cell_system_review_20261229/typed_integration/FINAL_SOURCE.json'
    target=json.loads(source.read_bytes())
    tree=json.loads((COLD/'TREE.json').read_bytes())
    full=(COLD/'COMMON.patch').read_bytes()
    need(len(target)==25 and sha(full)==tree['patch_sha256'],'scope')
    combined=sha256()
    result={}
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        for k,file in tree['files'].items():
            if file['main']:
                p=work/k
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(read(early/k,BASE[k]).encode())
        apply_delta(work,full)
        for path,goal in sorted(target.items()):
            name=path.removeprefix('codex-rs/')
            final=(later/path).read_bytes()
            combined.update((path+'\0'+sha(final)+'\n').encode())
            entry=tree['files'][name]
            cold=(work/name).read_bytes()
            need(sha(final)==goal['sha256'] and len(final)==goal['bytes'] and blob_id(final)==goal['git_blob'],path)
            need(sha(cold)==entry['sha256'] and blob_id(cold)==entry['tree'],name)
            stem=Path(path).name
            need((final!=cold)==(stem in NOTES),'classification')
            record=dict(equal=final==cold,main=sha(final),cold=sha(cold))
            if final!=cold:
                delta=list(difflib.unified_diff(cold.decode().splitlines(),final.decode().splitlines(),n=0))
                record.update(assessment=NOTES[stem],hunks=sum(k.startswith('@@') for k in delta),
                              removed=sum(k.startswith('-') for k in delta[2:]),
                              added=sum(k.startswith('+') for k in delta[2:]))
            result[name]=record
    need(combined.hexdigest()==SET,'25 sources')
    diff=sorted(set(tree['files'])-set(result))
    return dict(commit=TARGET,final_paths_digest=SET,upstream_paths=len(target),
                exact=sum(x['equal'] for x in result.values()),changed=len(NOTES),
                cold_paths_outside_upstream_set=diff,comparison=result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('early_codex_rs',type=Path)
    p.add_argument('later_root',type=Path)
    a=p.parse_args()
    print(json.dumps(compare(a.early_codex_rs,a.later_root),indent=2))
