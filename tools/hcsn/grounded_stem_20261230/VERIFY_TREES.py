"""Offline checks for the deposited Git indexes, optionally against a local clone."""
from collections import Counter
from pathlib import Path
from csv import DictReader
import argparse
import subprocess

ROOT=Path(__file__).resolve().parent
MAIN='d055b89b582a6d303f315ab3dfe557a8c530f313'


def rows(file):
    with (ROOT/(file+'.tsv')).open() as f:
        return list(DictReader(f,delimiter='\t',quoting=3))


def repo_trees(repo,commit):
    raw=subprocess.check_output(['git','-C',repo,'ls-tree','-r','-z',commit])
    return {part.split(b'\t',1)[1].decode():part.split(b'\t',1)[0].split()[2].decode()
            for part in raw.split(b'\x00') if part and b' blob ' in part.split(b'\t',1)[0]}


def verify(repo=None):
    heads={r['branch']:r['commit'] for r in rows('hcsn_heads')}
    assert heads=={r['branch']:r['head'] for r in rows('branch_diffs')}
    assert len(heads)==len(set(heads.values()))==264
    sub=rows('subtrees')
    keys={r['git_object'][:10]:int(r['occurrences']) for r in sub}
    assert len(keys)==len(sub)==892
    refs=rows('branch_objects')
    assert {r['branch'] for r in refs}==set(heads)
    assert Counter(x for r in refs for x in r['object_prefixes'].split())==keys
    assert sum(keys.values())==6942
    table=rows('documents')+rows('code')
    docs={r['path']:r['git_blob'] for r in table}
    assert len(docs)==len(table)==1094
    assert sum(int(r['files']) for r in rows('path_groups'))==2901
    md=[r for i in range(1,9) for r in rows('audit/index_'+str(i))]
    code=[r for i in range(1,21) for r in rows('audit/code_%02d'%i)]
    for group,want in ((md,3601),(code,7983)):
        ids=[r['git_blob'] for r in group]
        assert len(set(ids))==len(group)==want
        assert all(len(bytes.fromhex(oid))==20 for oid in ids)
        assert all(r['sample_branch'] in heads for r in group)
    assert len({r['git_blob'] for r in table+md+code})==11677
    assert sum(int(r['bytes']) for r in code)==56781784
    assert all(len(r['markers'])==7 and not set(r['markers'])-set('01') for r in code)
    assert [sum(int(r['markers'][i]) for r in code) for i in range(7)]==[563,95,1742,1536,723,468,987]
    assert Counter(r['repo'] for r in rows('audit/cross'))=={'Hepta':35,'hepta-runtime':17,'HeptaTorch':58}
    if repo:
        files=repo_trees(repo,MAIN)
        assert len(files)==33066
        relevant={p:h for p,h in files.items() if 'hcsn' in p.lower()}
        assert len(relevant)==2901
        selected={p:h for p,h in relevant.items() if p.lower().endswith(('.md','.py','.hepta','.hia','.rs'))}
        assert docs==selected
    print('OK',len(heads),len(keys),len(docs),len(md),len(code))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo')
    verify(parser.parse_args().repo)
