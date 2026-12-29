"""Read-only reconstruction of the reviewed artifact bindings, from the listed snapshots only."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

ROOT=Path(__file__).resolve().parent
H=lambda data:hashlib.sha256(data).hexdigest()
BLOB=lambda data:hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
PINS={'cold133-config.json':'cfa6f12f10ae6c248d7f88b8fcd21e916d013fdb9c3986f57383ede9d773b783',
      'bind133/matrix.json':'62b5fbd529a1c0bc0ff949f5bcd598db24c978d7bde824b0533ae1dfc70475d2',
      'bind133/calls.zb64':'b4d03a99077c0d095d1d32af498cb7f81102c41ce30a39c6144faf7fce1a8fbe'}
PREFIX='trillionnium/crates/trnm-data-availability/src/cell/'
REF='19762e61dc440ee151362120fc770d40a52e9e9118b8c2661b42e53ee2fbe832'


def require(ok,what):
    if not ok:
        raise ValueError(what)


def linked_sources(root,conf):
    out={}
    ar={}
    for name,path in conf['files']:
        require(name.startswith(PREFIX) and path in ['stage96/'+k+'/ready/'+name for k in ('cache130','window132')],'layout')
        rel=name[len(PREFIX):]
        old=(root/'cache130/parent'/rel).read_bytes()
        new=(root/path.removeprefix('stage96/')).read_bytes()
        # Surface check for existing unrestricted Rust declarations, not a type-system proof.
        pattern=rb'(?m)^\s*pub (?:fn|struct|enum|const|type|trait) [A-Za-z0-9_]+'
        names=lambda b: [x.strip().decode() for x in re.findall(pattern,b)]
        require(names(old)==names(new) and new!=old,'public names '+name)
        if rel.endswith('tests.rs'):
            require(new.startswith(old),'extended tests')
        ar[rel]=(old.decode(),new.decode())
        out[rel]=dict(stage=path.split('/')[1],before_git_blob=BLOB(old),candidate_git_blob=BLOB(new),
                      before_sha256=H(old),candidate_sha256=H(new),same_unrestricted_declared_names=names(new))
    intermediate=(root/'cache130/ready'/PREFIX/'store.rs').read_bytes()
    require(b'fits_plan_source' in intermediate and b'MAX_COLD_CELLS' not in intermediate,'variant stages')
    fixture=(root/'cache130/parent/version_retention/tests/shard_plan_capacity.rs').read_bytes()
    expr=re.search(r'128 => \(\s+1_440_802,\s+\[([^]]+)\]',fixture.decode())
    require(expr and b'const N: usize = 128;' in fixture,'capacity reference')
    reference=''.join(re.findall(r'0x(..)',expr[1]))
    before,after=ar['erasure/retained_plan.rs']
    require(before.count('catalog.populate_cache(root.operation, cache, deadline)?;')==2
            and after.count('catalog.populate_cache(root.operation, cache, deadline)?;')==1
            and after.count('catalog.populate_retained::<true>(root.operation, cache, deadline)?;')==1,
            'stage_from_catalog still ordinary')
    require(before.replace('} else {\n                catalog.populate_cache(root.operation, cache, deadline)?;',
        '} else {\n                catalog.populate_retained::<true>(root.operation, cache, deadline)?;')==after,
        'sole derive change')
    require(all(token in after for token in [
            'MAX_CELL_RETAINED_SHARD_CHUNKS_V1: usize = 128;',
            'MAX_CELL_RETAINED_SHARD_ROOTS_V1: usize = 64;',
            'MAX_CELL_RETAINED_SHARD_PLAN_BYTES_V1: usize = 2 * 1024 * 1024;',
            'pub funding_operations: Vec<[CellDigestV1; 6]>',
            'if !OBSERVE && !RESUME {', 'if confirmed == chunks.len()',
            'cache.verify_resume_cache(source.manifests.iter(), deadline)?;',
            'cache.verify_resume_cache(value.manifests.iter().chain(slots), deadline)?;']),
            'role and resource bounds')
    prior,provider=ar['erasure/provider.rs']
    require(prior.split('impl SmallCodewords {')[0].replace('MAX_CODEWORD_CELLS};','MAX_CODEWORD_CELLS, MAX_COLD_CELLS};')
            ==provider.split('impl SmallCodewords {')[0],'provider outside window')
    require(prior.split('pub(super) fn stage(')[-1].replace('== MAX_CODEWORD_CELLS','== MAX_COLD_CELLS')
            ==provider.split('pub(super) fn stage(')[-1],'single stage change')
    store_before,store=ar['store.rs']
    need_same=['fn write_with_deadline<T>(', 'fn codeword_snapshot(', 'fn cached_codeword_matches(', 'fn verify_resume_cache<',
               'fn resume_codeword(', 'fn write_checked_cells<']
    for key in need_same:
        body=lambda text: text.split(key,1)[1].split('\n    }',1)[0]
        require(body(store_before)==body(store),key)
    require('const MAX_CODEWORD_CELLS: usize = 8 * CELL_RS46_TOTAL_SHARDS_V1;' in store and
            'const MAX_COLD_CELLS: usize = 4 * MAX_CODEWORD_CELLS;' in store and
            'const MAX_CODEWORD_BYTES: usize = 1 << 20;' in store and
            'const MAX_CHUNK_COMMIT_BATCH: usize = 8;' in store and
            'manifest.size() > 2 << 20' in store and 'self.config.max_database_bytes < 8 << 20' in store,
            'constants')
    require('self.populate_retained::<false>' in ar['retention.rs'][1] and
            'self.populate_retained::<false>' in ar['version_retention/owner.rs'][1] and
            'PLAN && cache.fits_plan_source(manifest, deadline)?' in ar['retention.rs'][1],
            'ordinary calls')
    require('cells.chunks(MAX_CODEWORD_CELLS)' in ar['erasure/provider.rs'][1] and
            'self.entries.len() == MAX_COLD_CELLS' in ar['erasure/provider.rs'][1],'window routing')
    return dict(files=out,intermediate_store_sha256=H(intermediate),fixture_sha256=H(fixture),
                protocol_pin=reference,unchanged_bodies=need_same)


def summaries(log,case,filtered,ignored=False,children=0):
    require(log.count('test '+case+' ... ')==1+children,'named test')
    stats=re.findall(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',log,re.M)
    require(stats==[('ok',str(int(not ignored)),'0',str(int(ignored)),'0',str(filtered))]*(1+children),'libtest')


def replay_matrix(m,cfg,pin):
    require(m['mount']=='ext4' and m['check']=='read-only logical equality','comparison')
    layouts={x[0]:x for x in m['layouts']}
    require([layouts[k][3] for k in ('A','B')]==[cfg['ancestor'],cfg['root']],'layout trees')
    require(m['schemas']['A']==m['schemas']['B'],'final rows')
    spec=m['schemas']['A']
    require(spec['plan']==[1440802,REF] and spec['manifest'][:2]==[770,237076] and
            spec['payload'][:2]==[896,5292847],'recorded logical projection')
    # The two reported table totals already add up to the reader logical count.
    size=sum(s[1] for s in (spec['manifest'],spec['payload']))
    require(size==5529923,'logical byte accounting')
    events=[]
    processes=set()
    inputs=[]
    for r in m['calls']:
        a,b=r['writer'],r['reader']
        action=r['call'][0].split('::')[-1]
        case='cell::version_retention::tests::shard_plan::capacity::process41::'+action
        log=r['log']
        require(r['rc']==0 and r['call']==[case,'--exact','--ignored','--test-threads=1','--nocapture'] and
                r['file']==f'{a}-{b}-{action}.log' and H(log.encode())==r['sha256'] and
                r['program']==layouts[b][4] and r['pid'] not in processes,'process')
        processes.add(r['pid'])
        summaries(log,case,991 if b=='A' else 994)
        marks=[(key,json.loads(v)) for key,v in re.findall(r'R41_([A-Z]+) (\{[^\n]+\})',log)]
        require(len(marks)==len(r['events']) and dict(marks)==r['events'] and
                all(ev['pid']==r['pid'] for key,ev in marks),'events')
        ev=r['events']
        if action=='cold':
            require(a==b and [k for k,_ in marks]==['INPUT','COLD'] and ev['COLD']['ok'] and
                    ev['COLD']['output'] and not ev['COLD']['expired'],'cold')
            inputs.append(H(b''.join(bytes(ev['INPUT'][k]) for k in ['version','request','anchor'])))
        else:
            require(action=='readback' and list(ev)==['READBACK'],'readers')
            row=ev['READBACK']
            require((row['bytes'],row['logical'],row['funding'],bytes(row['pin']).hex())==
                    (1440802,size,768,pin),'readback pin')
        events.append(r['file'])
    require(events==['A-A-cold.log','A-A-readback.log','A-B-readback.log','B-B-cold.log',
                     'B-B-readback.log','B-A-readback.log'] and inputs[0]==inputs[1],'coverage')
    return layouts,dict(schema=spec,logical=size,fixture_identity=inputs[0],programs={k:row[4] for k,row in layouts.items()},
                        processes=events,logs=[r['sha256'] for r in m['calls']])


def replay_calls(receipts,layouts,config):
    prep=receipts['directory']
    scrubbed=[]
    for name,item in prep.items():
        raw=item['lines'].encode()
        if H(raw)!=item['sha256']:
            require(b'$RUN' in raw,'normalization')
            scrubbed.append(name)
        else:
            require(len(raw)==item['bytes'],'raw length')
    require(sorted(scrubbed)==['build-joint.log','joint-lint.log'],'scrubbed')
    rows=list(map(json.loads,prep['calls.jsonl']['lines'].splitlines()))
    require(len(rows)==6 and set(x['log'] for x in rows)==(set(prep)-{'calls.jsonl'})|{'joint-rustfmt.log'},'prepare')
    for r in rows:
        require(r['rc']==0,'wrapper')
        if r['log']=='joint-rustfmt.log':
            require(r['cmd'][-7:]==[x for x,_ in config['files']] and (r['size'],r['sha256'])==(0,H(b'')),'format list')
        else:
            q=prep[r['log']]
            require((r['size'],r['sha256'])==(q['bytes'],q['sha256']),'directory linkage')
    logs={}
    sets={}
    for tag,n in [('A',10),('B',10),('joint',29)]:
        group=receipts[tag]
        require(H(group['journal'].encode())==group['sha256'],'journal')
        entries=list(map(json.loads,group['journal'].splitlines()))
        program=layouts['A' if tag=='A' else 'B'][4]
        require(len(entries)==len(group['logs'])==n and {r['file'] for r in entries}==set(group['logs']),'entries')
        ok=[]
        for rec in entries:
            label=rec['label']
            log=group['logs'][rec['file']]
            require(rec['file']==label+'.log' and H(log.encode())==rec['output_sha256'] and
                    len(log.encode())==rec['bytes'] and rec['rc']==0 and rec['sha256']==program,'log '+label)
            case=rec['argv'][0]
            children=2 if label=='joint-selected-25' else 0
            ignored=label=='joint-case-25'
            require(rec['argv'][1:]==['--exact','--nocapture','--test-threads=1']+
                    (['--ignored'] if children else []),'flags')
            summaries(log,case,991 if tag=='A' else 994,ignored,children)
            if not ignored:
                ok.append(case)
            else:
                require(case==next(e for e in entries if e['label']=='joint-selected-25')['argv'][0],'ignored sibling')
        require(len(ok)==len(set(ok))==n-int(tag=='joint'),'distinct selected tests')
        sets[tag]=set(ok)
        logs[tag]=dict(total=n,passed=len(ok),ignored=n-len(ok),sha256=group['sha256'],
                       passed_selectors=[x.split('::')[-1] for x in ok])
    require(sets['A']==sets['B'],'matched control cases')
    return dict(journals=logs,prepare_commands=len(rows),only_scrubbed=sorted(scrubbed))


def audit(root):
    data={k:(root/k).read_bytes() for k in PINS}
    require({k:H(b) for k,b in data.items()}==PINS,'input identity')
    config=json.loads(data['cold133-config.json'])
    m=json.loads(data['bind133/matrix.json'])
    calls=json.loads(zlib.decompress(base64.b64decode(data['bind133/calls.zb64'].strip(),validate=True)))
    sources=linked_sources(root,config)
    layouts,mat=replay_matrix(m,config,sources['protocol_pin'])
    return dict(pins=PINS,config={k:config[k] for k in ('parent','ancestor','root','finish')},sources=sources,
                matrix=mat,tests=replay_calls(calls,layouts,config))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage96',type=Path,default=ROOT.parent)
    print(json.dumps(audit(ap.parse_args().stage96),indent=2,sort_keys=True))
