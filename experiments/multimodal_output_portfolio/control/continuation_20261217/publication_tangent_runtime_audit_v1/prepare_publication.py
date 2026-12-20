"""Metadata-only fixed publication queue. No project/science code is executed.

prepare freezes identities; finalize requires externally observed normal Git
whole-byte readbacks for every blob without a qualifying inline DEL proof.
This module never calls Git/H, creates a tree/commit/ref, or changes originals.
"""
from pathlib import Path
import hashlib
import json
import stat
import sys

OUT = Path(__file__).resolve().parent
BASE = OUT.parent


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'git_blob':hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()}


def stamp(s):
    return [getattr(s,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink')]


def stable(path):
    path=Path(path)
    assert path.is_absolute() and path.is_relative_to(BASE)
    assert path.resolve()==path and not path.is_symlink()
    with path.open('rb') as file:
        import os
        before=os.fstat(file.fileno());assert stat.S_ISREG(before.st_mode)
        raw=file.read();after=os.fstat(file.fileno())
    assert stamp(before)==stamp(after)==stamp(path.stat()) and len(raw)==before.st_size
    return raw,stamp(after)


def save(name,value):
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
    (OUT/name).write_bytes(raw)
    return identity(raw)


def prepare():
    scope_raw,_=stable(OUT/'SCOPE.json');scope=json.loads(scope_raw)
    prefix=scope['repo_prefix'];assert prefix=='experiments/multimodal_output_portfolio/control/continuation_20261217/'
    entries=[];paths=set();counts={}
    def add(path,kind,expected=None,declaration=None):
        path=Path(path);raw,version=stable(path);pin=identity(raw)
        if expected is not None:assert pin=={k:expected[k] for k in pin},str(path)
        rel=path.relative_to(BASE).as_posix();assert rel not in paths,rel;paths.add(rel)
        if rel.startswith('recursive_event_promise_real_tree_v1/actual_carrier/'):
            assert path.name in ('COLLECTION.json','RECEIPT.json')
        assert not rel.startswith('recursive_event_promise_real_tree_v1/actual_one/')
        assert '/graphs/' not in rel
        proof={'local_complete_byte_identity_verified':True,'local_version':version,
               'normal_Git_full_readback':declaration}
        entries.append({'repo_path':prefix+rel,'local_path':str(path),**pin,'role':kind,'proof':proof})
        counts[kind]=counts.get(kind,0)+1
    for directory in scope['delivery_directories']:
        parent=BASE/directory;delivery=parent/'DELIVERY.json';body,_=stable(delivery)
        doc=json.loads(body);rows=doc.get('payload_files',doc.get('files'))
        assert type(rows)is list and rows
        if 'payload_count' in doc:assert doc['payload_count']==len(rows)
        if 'payload_total_bytes' in doc:assert doc['payload_total_bytes']==sum(r['bytes'] for r in rows)
        if 'payload_bytes' in doc:assert doc['payload_bytes']==sum(r['bytes'] for r in rows)
        for index,row in enumerate(rows):
            path=Path(row['path']);path=path if path.is_absolute() else parent/path
            assert path.is_relative_to(parent)
            full=(row.get('normal_complete_readback') is True and row.get('exact_content_equal') is True)
            full=full or row.get('normal_Git_full_readback_equal') is True
            proof=None
            if full:
                proof={'kind':'reuse_explicit_DEL_normal_complete_readback',
                       'declaration_local_path':str(delivery),'declaration_identity':identity(body),
                       'declaration_payload_index':index,
                       'declared_bytes':row['bytes'],'declared_sha256':row['sha256'],
                       'declared_git_blob':row['git_blob'],
                       'normal_complete_readback':True,'complete_content_equal':True}
            add(path,'DEL_payload',row,proof)
        add(delivery,'DELIVERY')
    for rel in scope['extra_exact_relative_paths']:add(BASE/rel,'ROOT_addition')
    if scope['include_publication_source_and_scope']:
        add(OUT/'prepare_publication.py','publication_metadata')
        add(OUT/'SCOPE.json','publication_metadata')
    entries.sort(key=lambda r:r['repo_path'])
    by_blob={}
    for row in entries:
        by_blob.setdefault(row['git_blob'],[]).append(row)
    needed=[]
    for blob,rows in sorted(by_blob.items()):
        assert len({(r['bytes'],r['sha256']) for r in rows})==1
        if all(r['proof']['normal_Git_full_readback'] is None for r in rows):
            first=rows[0];needed.append({k:first[k] for k in ('local_path','bytes','sha256','git_blob')})
    record={'schema':'hepta.tangent-runtime-audit.publication-selection.v1',
            'scope_identity':identity(scope_raw),'repository':scope['repository'],'repo_prefix':prefix,
            'entries':entries,'new_normal_readbacks_required':needed,'counts_by_role':counts,
            'path_count':len(entries),'unique_blobs':len(by_blob),'total_path_bytes':sum(r['bytes'] for r in entries),
            'new_readback_blob_count':len(needed),'new_readback_unique_bytes':sum(r['bytes'] for r in needed),
            'T_44_scientific_payloads_included':False,'T_full_44_reception_claimed':False,
            'CURRENT_or_research_conclusion_written':False,'originals_modified':False,
            'scientific_execution':False,'H_tree_commit_ref_calls':0}
    result=save('SELECTION.json',record)
    print(json.dumps({'selection':result,**{k:record[k] for k in
        ('path_count','unique_blobs','total_path_bytes','new_readback_blob_count','new_readback_unique_bytes','counts_by_role')}},sort_keys=True))


def finalize():
    raw,_=stable(OUT/'SELECTION.json');selection=json.loads(raw)
    evidence_raw,_=stable(OUT/'NEW_BLOB_READBACKS.json');evidence=json.loads(evidence_raw)
    assert evidence['repository']==selection['repository'] and evidence['normal_create_then_full_fetch'] is True
    expected={r['git_blob']:r for r in selection['new_normal_readbacks_required']}
    actual={r['git_blob']:r for r in evidence['rows']}
    assert len(actual)==len(evidence['rows']) and set(actual)==set(expected)
    for blob,row in actual.items():
        want=expected[blob]
        assert all(row[k]==want[k] for k in ('bytes','sha256','git_blob'))
        assert row['create_ack_sha']==blob and row['normal_complete_fetch'] is True
        assert row['whole_UTF8_content_equal'] is True and row['fetched_identity']=={k:want[k] for k in ('bytes','sha256','git_blob')}
    entries=selection['entries']
    inherited={r['git_blob']:r['proof']['normal_Git_full_readback'] for r in entries if r['proof']['normal_Git_full_readback'] is not None}
    for row in entries:
        current,version=stable(Path(row['local_path']))
        assert identity(current)=={k:row[k] for k in ('bytes','sha256','git_blob')},row['local_path']
        row['proof']['local_version_at_finalize']=version
        if row['proof']['normal_Git_full_readback'] is None:
            blob=row['git_blob']
            row['proof']['normal_Git_full_readback']=(inherited[blob] if blob in inherited else
                {'kind':'new_normal_create_and_whole_fetch','readback':actual[blob],
                 'readback_log_identity':identity(evidence_raw)})
    result={'schema':'hepta.tangent-runtime-audit.publication-queue.v1','state':'ALL_LOCAL_BYTES_AND_NORMAL_GIT_BLOBS_VERIFIED',
            'repository':selection['repository'],'repo_prefix':selection['repo_prefix'],
            'entries':entries,'selection_identity':identity(raw),'new_blob_readbacks_identity':identity(evidence_raw),
            'path_count':len(entries),'unique_blobs':len({r['git_blob'] for r in entries}),
            'total_path_bytes':sum(r['bytes'] for r in entries),'counts_by_role':selection['counts_by_role'],
            'explicit_DEL_reused_blob_count':len(inherited),'new_normal_readback_blob_count':len(actual),
            'every_entry_proof_is_complete':True,'T_44_scientific_payloads_included':False,
            'T_full_44_reception_claimed':False,'CURRENT_or_research_conclusion_written':False,
            'ROOT_only_tree_commit_ref_writer':True,'publication_has_not_been_claimed_from_file_presence':True,
            'queue_and_delivery_excluded_from_own_entries':True,'H_science_tree_commit_ref_calls':0}
    pin=save('QUEUE.json',result)
    print(json.dumps({'queue':pin,'path_count':len(entries),'total_path_bytes':result['total_path_bytes'],
                     'unique_blobs':result['unique_blobs'],'new_blob_readbacks':len(actual)},sort_keys=True))


if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ('prepare','finalize')
    prepare() if sys.argv[1]=='prepare' else finalize()
