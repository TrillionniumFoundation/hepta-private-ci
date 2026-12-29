"""Single-move trial in disposable copies. No change to the supplied main tree."""
import argparse
import ast
import gzip
import os
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import restore
from restore import OLD,NEW,R1,R2,V1,V2,M1,M2
from trees import (BASE,HEAD,START,END,RULES,SCRIPT,INDEX,HERE,PINS,
                   tree,history,update,oid,digest)

DELTA='9f0e9054a10f24f375cd1c35dcaf9b7e378804f2d44c53392bd1fa27c365eef4'
PATCH='de42ede6ff256ba40323e42de7c01c1162d369342237a12644212b799f1a03ad'
MOVED='767a9331d4fe1e2cd6790e8faed38ac69751a9ef'
VALIDATION='research/cell_system_review_20261229/validation/'
GATE='33bb604ebdf6e7587a666700bc05d536ec94fe8c9c8a0c503b1dcc8259846a52'
EARLY_LOG='fb5f9de9c046d8e6a90c7607a5d26b57c591b383dbdad53eccb4abe85bf0bc8a'


def saved_gate(repo):
    gates=json.loads(restore.read(repo,VALIDATION+'STATIC_GATES.json',pin=GATE))
    row,=[x for x in gates['results'] if x['name']=='development_documents']
    assert gates['baseline']==BASE and row['exit_code']==1
    assert row['log_sha256']==EARLY_LOG
    old=restore.read(repo,VALIDATION+'development_documents.log.gz',pin=EARLY_LOG)
    return gzip.decompress(old).decode().strip()


def gate(repo,root):
    """Use only the three inspected, unchanged top-level function definitions."""
    src=restore.read(repo,SCRIPT,pin=PINS[SCRIPT])
    mod=ast.parse(src)
    names={'die','need','verify_legacy'}
    defs=[node for node in mod.body if isinstance(node,ast.FunctionDef) and node.name in names]
    assert {f.name for f in defs}==names and len(defs)==3
    args={'re':re,'Path':Path,'ROOT':root}
    exec(compile(ast.Module(body=defs,type_ignores=[]),SCRIPT,'exec'),args)
    return args['verify_legacy']


def path_matches(rules,index):
    tests=[(x['id'],re.compile(x['regex'],re.I)) for x in rules['forbiddenLegacyPathRules']]
    exceptions=set(rules['canonicalPaths'])
    rejected=[]
    for path in sorted(index):
        if path in exceptions:
            continue
        for name,regex in tests:
            if regex.search(path):
                rejected.append((path,name))
                break
    return rejected


def inventory(repo):
    before=history(repo)
    changed=json.loads(restore.read(HERE,'delta.json',pin=DELTA))
    index=update(before,changed)
    assert OLD in index and NEW not in index
    for file,pin in PINS.items():
        assert oid('blob',restore.read(repo,file,pin=pin))==index[file][1]
    for j in range(4):
        k=INDEX+f'TRACKED_FILES.jsonl.gz.part-{j:03}'
        assert oid('blob',restore.read(repo,k))==index[k][1]
    next_index=index.copy()
    next_index[NEW]=next_index.pop(OLD)
    assert tree(next_index)==MOVED
    restored=next_index.copy()
    restored[OLD]=restored.pop(NEW)
    assert restored==index and tree(restored)==END
    return before,index,next_index


def git_index(work,index,migrated):
    """An independent native Git cross-check of the complete metadata projection.

    write-tree --missing-ok validates the tree representation without pretending
    that unexamined blobs have been downloaded into this empty repository.
    """
    local=work/'projection'
    local.mkdir()
    env={'PATH':os.environ['PATH'],'LANG':'C','GIT_CONFIG_NOSYSTEM':'1',
         'GIT_CONFIG_GLOBAL':os.devnull,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}

    def git(*args,stdin=b''):
        r=subprocess.run(['git',*args],cwd=local,env=env,timeout=30,
                         input=stdin,capture_output=True,check=True)
        return r.stdout

    def put(data):
        git('update-index','-z','--index-info',stdin=data)

    def entry(name):
        mode,blob=index[OLD]
        return f'{mode} {blob}\t{name}\0'.encode()

    def drop(name):
        return ('0 '+'0'*40+'\t'+name+'\0').encode()

    def proof(expected,paths):
        assert git('write-tree','--missing-ok').decode().strip()==expected
        actual=git('ls-files','-z').decode().split('\0')
        assert actual[-1]=='' and actual[:-1]==sorted(paths)
        return expected

    git('init','-q','--object-format=sha1','--template=')
    put(b''.join(f'{m} {b}\t{p}\0'.encode() for p,(m,b) in sorted(index.items())))
    original=proof(END,index)
    put(drop(OLD)+entry(NEW))
    candidate=proof(MOVED,migrated)
    put(drop(NEW)+entry(OLD))
    reverse=proof(END,index)
    return dict(source=original,migrated=candidate,restored=reverse,paths=len(index),
                mode='temporary empty Git object store, write-tree --missing-ok')


def patch(directory,reverse=False):
    restore.read(HERE,'move.patch',pin=PATCH)
    cmd=['git','apply','--no-index']+(['--reverse'] if reverse else [])
    for option in (['--check'],[]):
        proc=subprocess.run(cmd+option+[str(HERE/'move.patch')],cwd=directory,
                            capture_output=True,timeout=15)
        assert proc.returncode==0


def copy_frozen(repo,root,entries):
    assert not root.exists()
    root.mkdir()
    for old,(_,size,blob,pin,_,mode) in entries.items():
        raw=restore.read(repo,old,size,pin)
        assert oid('blob',raw)==blob
        dest=root/old
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(raw)
        dest.chmod(0o755 if mode=='100755' else 0o644)
        restore.bounds(old,raw)


def check_copy(folder,entries,moved):
    for old,(new,size,blob,pin,_,mode) in entries.items():
        file=new if moved else old
        assert oid('blob',restore.read(folder,file,size,pin))==blob
        assert bool((folder/file).stat().st_mode & 0o111)==(mode=='100755')
    assert not (folder/(OLD if moved else NEW)).exists()


def direct_failures(new,work):
    # A real direct rerun on the physically renamed layout fails before receipt creation.
    fail1=restore.process(new,V1,[])
    outfile=work/'native_unmapped.json'
    fail2=restore.process(new,V2,['--output',str(outfile)])
    for proc in (fail1,fail2):
        assert proc.returncode==1
        assert b'FileNotFoundError' in proc.stdout+proc.stderr and OLD.encode() in proc.stdout+proc.stderr
    native=json.loads(outfile.read_bytes())
    assert not native['passed'] and [r['name'] for r in native['checks']]==[
        'frozen_sources','frozen_input_artifacts','prior_manifest_identity']
    manifest=restore.read(new,M1)
    assert manifest.count(OLD.encode())==1
    hypothetical=manifest.replace(OLD.encode(),NEW.encode())
    assert digest(hypothetical)!=restore.PINS[M1]
    return dict(editing_exit=fail1.returncode,bridge_exit=fail2.returncode,
                both_unmapped_errors='FileNotFoundError',bridge_last_pass='prior_manifest_identity',
                hypothetical_manifest_pin_still_valid=False)


def negatives(new,entries,work):
    names=['dual_path','one_byte_change','wrong_table','missing_target']
    # Operate on the disposable copy only. Recheck its complete identity afterwards.
    original=restore.read(new,NEW,pin=restore.PINS[OLD])
    denied=[]
    for name in names:
        if name=='dual_path':
            (new/OLD).write_bytes(original)
        elif name=='one_byte_change':
            (new/NEW).write_bytes(bytes([original[0]^1])+original[1:])
        elif name=='missing_target':
            (new/NEW).unlink()
        try:
            if name=='wrong_table':
                restore.parse((HERE/'mapping.tsv').read_bytes().replace(NEW.encode(),OLD.encode()))
            else:
                restore.inverse(new,work/name,entries)
        except (AssertionError,ValueError):
            denied.append(name)
        finally:
            if (new/OLD).exists():
                (new/OLD).unlink()
            (new/NEW).write_bytes(original)
    assert denied==names
    check_copy(new,entries,True)
    return denied


def run(repo,work):
    before,index,migrated=inventory(repo)
    native_tree=git_index(work,index,migrated)
    rules=json.loads(restore.read(repo,RULES,pin=PINS[RULES]))
    original=path_matches(rules,index)
    assert original==path_matches(rules,before)==[(OLD,'versioned-development-plan')]
    assert path_matches(rules,migrated)==[]
    report0=saved_gate(repo)
    documents=gate(repo,work)
    try:
        documents(rules,sorted(index))
    except SystemExit as err:
        assert str(err)==report0
    else:
        raise AssertionError('historical negative disappeared')
    data=(HERE/'mapping.tsv').read_bytes()
    assert restore.encode_map(repo,index)==data
    entries=restore.parse(data)
    old=work/'old'
    copy_frozen(repo,old,entries)
    check_copy(old,entries,False)
    baseline=restore.replay(old,work)
    check_copy(old,entries,False)
    # The same files now physically occupy the candidate namespace.
    patch(old)
    check_copy(old,entries,True)
    file_names=sorted(v[0] for v in entries.values())
    assert len(file_names)==552
    gate(repo,old)(rules,file_names)
    config=rules['referenceScanPolicy']
    checked=sum(Path(p).suffix.lower() in set(config['scanExtensions']) and
                p not in config['allowedReferenceFiles'] for p in file_names)
    failed=direct_failures(old,work)
    tests=negatives(old,entries,work)
    # The standalone inverse sees only the prospective files. No access to a
    # renamed source by fallback, soft link, archive alias or verifier rewrite.
    with TemporaryDirectory(dir=work) as t:
        recovered=restore.restore(old,Path(t))
        check_copy(Path(t)/'old',entries,False)
    assert recovered['replay']==baseline
    patch(old,reverse=True)
    check_copy(old,entries,False)
    assert restore.encode_map(old,index)==data
    return dict(base_commit=BASE,base_tree=START,base_paths=len(before),target_commit=HEAD,
                target_tree=END,target_paths=len(index),delta_sha256=DELTA,
                delta=dict(added=96,modified=11),git_index=native_tree,
                candidate=dict(tree=MOVED,files=len(migrated),patch_sha256=PATCH,
                            old=OLD,new=NEW,mode=index[OLD][0],blob=index[OLD][1],
                            bytes=entries[OLD][1],sha256=restore.PINS[OLD],reverse_tree=END),
                documents=dict(pins=PINS,saved_failure_archive=EARLY_LOG,old_hits=original,
                               old_failure_equal_saved=True,all_paths_after=len(migrated),
                               path_hits_after=0,source_subset=len(file_names),
                               reference_texts_scanned=checked,reference_hits=0,
                               full_development_profile_rerun=False),
                original_receipts=restore.PINS,unmapped=failed,negative_rejections=tests,
                baseline=baseline,from_new_layout=recovered)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    with TemporaryDirectory(dir=HERE) as tmp:
        result=run(a.repo.resolve(),Path(tmp))
    data=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    if a.emit:
        a.emit.write_bytes(data)
    else:
        assert data==(HERE/'evidence.json').read_bytes()
    print(digest(data))
