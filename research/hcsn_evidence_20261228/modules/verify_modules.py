"""Self-contained module table and direct HCSN scope checks without GitHub access."""
import argparse
from collections import Counter,defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent


def check(ok,label):
    if not ok:raise ValueError(label)


def rows(root,table):
    for name,pin in sorted(table.items()):
        check(re.fullmatch(r'(?:module|direct|tips|rust|native)_\d\d\.tsv',name),'file name')
        file=root/name
        check(sha256(file.read_bytes()).hexdigest()==pin,'table checksum')
        with file.open(encoding='utf8') as f:
            yield from csv.DictReader(f,delimiter='\t')


def expand(text,limit):
    values=set()
    for group in text.split(','):
        pair=group.split('-')
        check(len(pair) in (1,2),'range shape')
        a,b=int(pair[0]),int(pair[-1])
        check(0<=a<=b<limit and (not values or max(values)<a),'ordered indices')
        values.update(range(a,b+1))
    return values


def verify(root=None):
    report=json.loads((HERE/'modules.json').read_bytes())
    total=6061
    source={}
    if root:
        path=root/'coverage.json'
        check(sha256(path.read_bytes()).hexdigest()==report['tips_manifest'],'tip inventory')
        items=list(rows(root,json.loads(path.read_bytes())['object_tables']))
        check(len(items)==total and all(int(t['id'])==i for i,t in enumerate(items)),'tip order')
        source={i:t['source'] for i,t in enumerate(items)}
    modules=list(rows(HERE,report['module_index']))
    check(len(modules)==report['total_module_objects'],'module total')
    scope=defaultdict(Counter)
    ids={}
    missing=defaultdict(set)
    represented=set()
    for i,m in enumerate(modules):
        check(int(m['id'])==i and re.fullmatch('[a-f0-9]{40}',m['sha']),'module id')
        cat=m['category']
        ids[i]=expand(m['tip_ids'],total)
        check(len(ids[i])==int(m['commits']) and m['listed'] in ('0','1'),'module coverage')
        for j in ids[i]:
            check((cat,j) not in represented,'duplicate category')
            represented.add((cat,j))
            if m['listed']=='0':missing[j].add(cat)
        s=scope[cat]
        s['total']+=1
        s['resolved']+=int(m['listed'])
        s['pending']+=int(m['listed']=='0')
    check(dict(scope)==report['modules'],'per-category counts')
    check(sum(x['resolved'] for x in scope.values())==report['listed_module_objects'],'listed count')
    docs=defaultdict(set)
    new=set()
    listed=set()
    unlisted=set()
    objects={}
    direct=list(rows(HERE,report['direct_index']))
    seen=set()
    incomplete=0
    for e in direct:
        name=e['prefix']
        cat,leaf=name.split('/')
        check(cat!='codex-rs' and 'hcsn' in leaf.lower(),'wrong HCSN prefix')
        key=e['object']
        check(re.fullmatch('[a-f0-9]{40}',key) and (name,key) not in seen,'duplicate object')
        seen.add((name,key))
        mids=expand(e['module_ids'],len(modules))
        for j in mids:
            check(modules[j]['listed']=='1' and modules[j]['category']==cat,'unknown module')
            docs[key].update(ids[j])
        counts=tuple(e[k] for k in ['files','blobs','absent_from_baseline'])
        if counts[0]=='-':
            check(counts==('-','-','-') and e['kind']=='tree','unresolved')
            incomplete+=1
            unlisted.add(key)
        else:
            f,b,n=map(int,counts)
            check(f>=b>=n>=0,'file and blob count')
            if n:new.add(key)
            listed.add(key)
        check(objects.setdefault(key,(e['kind'],counts))==(e['kind'],counts),'same-object disagreement')
    check(listed.isdisjoint(unlisted),'contradictory status')
    current=set().union(*docs.values())
    waiting=set().union(*(docs[k] for k in unlisted))
    novel=set().union(*(docs[k] for k in new))
    expected=report['seen_families']['hcsn']
    check(len(current)==expected['tips_with_confirmed_entry'] and len(direct)==expected['entries']
          and incomplete==expected['pending'] and len(unlisted)==expected['pending_trees']
          and sum(t=='tree' for t,v in objects.values())==expected['trees'],'entry counts')
    for phase in ('all','H','A','T') if root else ('all',):
        states=Counter()
        for j in range(total):
            if phase!='all' and source[j]!=phase:continue
            group=missing[j]
            if group-{'codex-rs'}:decision='unknown_module'
            elif j not in current:decision='empty'
            elif j in waiting:decision='missing_direct'
            elif j in novel:decision='new_content'
            else:decision='covered_before'
            states[decision]+=1
            states['runtime_module_pending']+=int('codex-rs' in group)
            states['any_module_pending']+=int(bool(group))
        check(states==report['tip_states'][phase],'tip states')
    if report.get('runtime_index'):
        status=defaultdict(Counter)
        memberships=defaultdict(set)
        for v in rows(HERE,report['runtime_index']):
            folder=v['prefix'].split('/')
            check(len(folder)==2 and folder[0]=='codex-rs','crate prefix')
            family=folder[1]
            check(re.fullmatch('[a-f0-9]{40}',v['object']),'runtime object')
            branch_ids=set()
            for index in expand(v['module_ids'],len(modules)):
                m=modules[index]
                check(m['category']=='codex-rs' and m['listed']=='1','runtime module')
                branch_ids.update(ids[index])
            s=status[family]
            s['entries']+=1
            if v['files']=='-':
                check(v['hcsn_paths']=='-','unread listing')
                s['pending']+=1
            else:
                count=int(v['hcsn_paths'])
                check(int(v['files'])>=count>=0,'runtime size')
                s['listed']+=1
                if count:memberships[family].update(branch_ids)
        for family,m in status.items():
            check(all(report['seen_families'][family][k]==m[k] for k in ['entries','listed','pending']),'runtime family')
        entries=list(rows(HERE,report['runtime_entries']))
        check(all('hcsn' in e['path'].lower() and e['path'].startswith('codex-rs/'+e['family']+'/')
                  and int(e['representative_tip']) in memberships[e['family']]
                  and re.fullmatch('[a-f0-9]{40}',e['object']) and int(e['bytes'])>=0
                  for e in entries),'runtime HCSN inventory')
        check(len({e['path'] for e in entries})==report['known_runtime_hcsn_paths']
              and len({e['object'] for e in entries})==report['known_runtime_hcsn_blobs'],'runtime paths')
    print('Verified %d module objects, %d direct entries and %d confirmed tip memberships'%
          (len(modules),len(direct),len(current)))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--tips',type=Path)
    verify(cli.parse_args().tips)
