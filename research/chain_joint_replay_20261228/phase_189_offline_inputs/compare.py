"""Count distinct missing objects and bytes for the prepared inputs; excludes tool installs and Git mirrors."""
from pathlib import Path
import os,base64,hashlib,time,zlib,json,tomllib,collections,sys
def decode(record):
    b=base64.b64decode(record['suffix'],validate=True)
    vals={b[j:j+5].hex()for j in range(0,len(b),5)}
    check(len(b)==5*record['count']and len(vals)==record['count'],'distinct object abbreviations')
    return vals
def missing(source,observed):
    absent={k:value for k,value in source.items()if k[:10]not in observed}
    selected=set(source)-set(absent)
    check(len(selected)==len({k[:10]for k in selected}),'unambiguous matches')
    return dict(wanted=summarize(source),wanted_bytes=sum(source.values()),missing=summarize(absent),
                missing_bytes=sum(absent.values()),matched=summarize(selected))
def pair(source,observed):
    result=missing(source,observed)
    common={k[:10]for k in source if k[:10]in observed}
    result['skip_desktop']=prefixes(sorted(observed-common))
    return result
def required(work):
    os.nice(14)
    before=utc()
    n=work/'r4/step125-bz-clock/strict883'
    sys.path.insert(0,str(n));import common as c
    ready=json.loads((n/'ready.json').read_bytes())
    check(c.sh(n/'ready.json')=='70febdf06a522c59dcaae426eab993a419bec1f281207bd07bc91e97b4815ab3','sealed seed')
    origin,copy=c.source(c.J)
    check(origin==ready['inputs']['source_tree']==c.EXPECTED and len(copy)==22708,'candidate')
    startup,rows=index(c.J);check(len(rows)==len(copy),'tracked baseline')
    files={}
    for name,(h,mode) in rows.items():
        check([mode,h]==copy[name],'same Git object')
        f=c.S/name
        data=os.fsencode(os.readlink(f)) if mode=='120000'else f.read_bytes()
        check(c.obj('blob',data).hex()==h,'materialization')
        files[h]=len(data)
    media={};pool=collections.defaultdict(dict)
    def add(kind,h,file,verify=True):
        check(file.is_file()and file.stat().st_size>=0 and (not verify or c.sh(file)==h),'archive '+kind)
        size=file.stat().st_size;check(media.setdefault(h,size)==size,'consistent cache size')
        pool[kind][h]=size
    for branch in c.CACHE.iterdir():
        if (branch/'file').is_file():add('repository_cache',branch.name,branch/'file')
    check(len(pool['repository_cache'])>=2920,'pre-warmed')
    lock=tomllib.loads((c.S/'codex-rs/Cargo.lock').read_text())
    for p in lock['package']:
        if not p.get('source','').startswith('registry+'):continue
        name=p['name']+'-'+p['version']+'.crate'
        x=next(root/name for root in c.DISTS[:2]if(root/name).is_file())
        add('cargo_lock',p['checksum'],x)
    for name,(_,h)in json.loads((n/'rrprd-needed.json').read_bytes()).items():add('extra_dist',h,n/'dist100'/name)
    for name,h in ready['inputs']['dist98'].items():add('fixed_dist',h,c.DISTS[-1]/name)
    add('bazel',ready['inputs']['source_pins'][str(c.BZ.relative_to(c.R))],c.BZ)
    check(index(c.J)[0]==startup,'stable candidate')
    return dict(start=before,end=utc(),root=origin,rows=len(rows),current_index=startup),files,media,pool
def compare(work,old_record):
    observation,files,media,pool=required(work)
    existing=decode(old_record['identities']);cache=decode(old_record['archive'])
    return dict(snapshot=observation,source=pair(files,existing),archives=pair(media,cache),old_index=old_record['index'],
        desktop_source={k:old_record['identities'][k]for k in ['count','digest']},desktop_media={k:old_record['archive'][k]for k in ['count','digest']},
        by_kind={k:missing(v,cache)for k,v in pool.items()},
        candidate_artifacts_proven=False,no_git_mirror_or_install_count=True)
def confirm(old_values,record):
    excluded=decode(record['skip_desktop'])
    check(summarize(excluded)=={k:record['skip_desktop'][k]for k in ('count','digest')},'skipped desktop prefixes')
    selected={k for k in old_values if k[:10]not in excluded}
    check(summarize(selected)==record['matched'],'full sorted ID sets equal')
    return summarize(selected)
