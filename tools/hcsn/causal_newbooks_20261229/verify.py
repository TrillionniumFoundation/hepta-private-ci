"""Public metadata and mechanical byte verification only. Text is never printed."""
import hashlib,json,re
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parent
PIN='f18351d009cd655cdedf8c732b849eda757e5cecceae9b56fcaadb4a370cd835'
PD='Public domain in the USA.'


def check(cond,msg):
    if not cond:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()


def metadata(raw):
    m=yaml.load(raw,Loader=yaml.BaseLoader)
    author=m['creator'].get('author',m['creator'].get('authors'))
    if isinstance(author,list):
        author=author[0]
    return dict(yaml_title=m.get('title'),yaml_author=author.get('agent_name'),
                yaml_author_id=author.get('gutenberg_agent_id'),yaml_repo=m['_repo'],
                metadata_blob_sha1=blob(raw),language=m['language'],rights=m['rights'],
                gutenberg_id=int(m['identifiers']['gutenberg']))


def qualify(raw):
    out=dict(bytes=len(raw),sha256=sha(raw),blob_sha1=blob(raw))
    if not 100000<=len(raw)<=500000:
        return dict(out,reason='file_size')
    try:
        raw.decode('utf-8','strict')
    except UnicodeDecodeError:
        return dict(out,reason='not_utf8')
    out.update(utf8=True)
    bounds=[]
    for side in (b'START',b'END'):
        hits=list(re.finditer(rb'\*\*\* *'+side+rb' OF (THIS |THE )PROJECT GUTENBERG',raw,re.I))
        if len(hits)!=1:
            return dict(out,reason=side.decode().lower()+'_marker_count')
        m=hits[0]
        j=raw.find(b'\n',m.end())
        if j<0 or (m.start() and raw[m.start()-1]!=10) or not raw[m.end():j].rstrip().endswith(b'***'):
            return dict(out,reason=side.decode().lower()+'_marker_format')
        bounds.append(j+1 if side==b'START' else m.start())
    lo,hi=bounds
    out.update(body_start=lo,body_end=hi,body_bytes=hi-lo)
    if hi-lo<80000:
        out.update(reason='body_size')
    return out


SOURCE='6bfbcd052fb4190e32652ace0e59e615b9c614b18c3e0f1efbb5d8e059599dfa'
EXCLUDED='bc7e072fac0f558dfb252e72023fefbd5494136860013226d200dd9d7a2ec50d'
YEARS='bf0ec746e42b6c0bd235974a3b77e2b7fbdfb4a8db12d90c206adf50a2017270'


def manifest(file,pin):
    data=(ROOT/file).read_bytes()
    check(sha(data)==pin,'manifest '+file)
    return json.loads(data)


def registration():
    lines=(ROOT/'FREEZE.sha256').read_bytes()
    check(sha(lines)==PIN,'preregistration')
    for line in lines.decode('utf8').splitlines():
        pin,file=line.split('  ')
        check(sha((ROOT/file).read_bytes())==pin,'preregistered '+file)
    reg=json.loads((ROOT/'REGISTRATION.json').read_bytes())
    first,second,order=[manifest(f,p) for f,p in reg['prior_sha256'].items()]
    prior=first['books']+second['books']
    check(len(prior)==42 and len(order)==86,'previous data')
    check(reg['excluded_authors']==[b['author'] for b in prior]+[
        'Lewis Carroll','Charles Lutwidge Dodgson'],'prior authors')
    check(reg['candidates']==[dict(order=i,title=t,author=a,year=y)
             for i,(t,a,y) in enumerate(order,1) if i>=28],'candidate identity')
    return reg,prior


def root_tree(entries):
    # Git emits root entries in tree order and uses unpadded directory mode.
    raw=bytearray()
    files={}
    for mode,path,ident,size in entries:
        check(path not in files and '/' not in path,'root filename')
        files[path]=(ident,size)
        raw.extend(mode.lstrip('0').encode('ascii')+b' '+path.encode('utf8')+b'\0'+bytes.fromhex(ident))
    key=hashlib.sha1(b'tree %d\0'%len(raw)+raw).hexdigest()
    return key,files


def check_repo(row,entries,meta_dir):
    tree,files=root_tree(entries)
    n=row['gutenberg_id']
    check(row['root_tree']==tree and re.fullmatch('[0-9a-f]{40}',row['commit']),'git identity')
    check(row['repo']=='GITenberg/'+row['yaml_repo'] and row['repo'].endswith('_'+str(n)),
          'repository id')
    key=next((p for p in (f'{n}-0.txt',f'{n}.txt',f'{n}-8.txt') if p in files),None)
    check(key==row['path'] and files[key]==(row['blob_sha1'],row['bytes']),'text selection')
    check(files['metadata.yaml'][0]==row['metadata_blob_sha1'],'metadata identity')
    if meta_dir:
        data=(meta_dir/f'pg{n}.yaml').read_bytes()
        check(files['metadata.yaml']==(blob(data),len(data)),'metadata bytes')
        check(all(row[k]==v for k,v in metadata(data).items()),'metadata fields')


def verify(folder,meta_dir=None):
    reg,prior=registration()
    src=manifest('SOURCES.json',SOURCE)
    books=src['books']
    exclusions=manifest('EXCLUSIONS.json',EXCLUDED)
    years=manifest('YEARS.json',YEARS)
    trees=json.loads((ROOT/'TREES.json').read_bytes())
    check(len(books)==len(years)==reg['target']==src['book_count']==21,'count')
    check([b['order'] for b in books]==sorted(b['order'] for b in books),'book sequence')
    check(len(trees)==38,'root count')
    authors=set(reg['excluded_authors'])
    chosen=set()
    all_rows=sorted(books+exclusions,key=lambda r:r['order'])
    check(len(all_rows)==50 and all_rows[-1]==books[-1],'stop position')
    for r,c in zip(all_rows,reg['candidates'][:50],strict=True):
        check(all(c[k]==r[k] for k in c),'candidate provenance')
        author=r['author']
        reason=r.get('reason')
        if author in authors:
            check(reason=='prior_author','prior author')
            continue
        if author in chosen:
            check(reason=='selected_author','selected author')
            continue
        if reason=='no_matched_gitenberg':
            check(r['order']==76 and len(r['queries'])==3,'repository absence')
            continue
        check_repo(r,trees[str(r['order'])],meta_dir)
        if r['rights']!=PD:
            check(reason=='metadata_rights','rights filter')
            continue
        if not 100000<=r['bytes']<=500000:
            check(reason=='file_size','size filter')
            continue
        if reason=='raw_utf8_unverified':
            check(r['order']==30 and r['path']=='51060-8.txt','unverified exception')
            continue
        check(reason is None and 0<r['year']<1920 and not re.search('carroll|dodgson',author,re.I),
              'accepted candidate')
        n=r['gutenberg_id']
        check(n!=11 and r['id']==f'pg{n}' and r['file']==f'pg{n}.txt','id')
        check(r['catalog']==f'https://www.gutenberg.org/ebooks/{n}' and
              r['catalog_language']=='English' and r['language']=='en' and
              r['catalog_rights']==r['rights']==PD and
              r['catalog_author'].startswith(r['yaml_author']),'catalog metadata')
        data=qualify((folder/r['file']).read_bytes())
        check('reason' not in data and all(r[k]==v for k,v in data.items()),'text identity')
        chosen.add(author)
    for b,y in zip(books,years,strict=True):
        check(y['reference'].startswith('https://') and all(y[k]==b[k] for k in ('order','id','year')),
              'bibliographic index')
    for k in ('author','title','gutenberg_id','sha256','blob_sha1'):
        check(len(set(str(x[k]).casefold() for x in prior+books))==63,'overlap '+k)
    check(len(chosen)==len(set(b['yaml_author_id'] for b in books))==21,'author count')
    def stats(k):
        v=[x[k] for x in books]
        return {'min':min(v),'max':max(v),'total':sum(v)}
    return dict(sources_sha256=SOURCE,freeze_sha256=PIN,tree_file_sha256=sha((ROOT/'TREES.json').read_bytes()),
                first=all_rows[0]['order'],last=all_rows[-1]['order'],accepted=len(books),
                excluded=len(exclusions),prior_authors=42,overlap=0,root_trees=38,
                rechecked_metadata=38 if meta_dir else 0,raw_bytes=stats('bytes'),
                body_bytes=stats('body_bytes'),github_blob_matches=21,online_requery=False,
                plaintext_published=False,fitting_or_evaluation=False)


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('book_dir',type=Path)
    ap.add_argument('--metadata-root',type=Path)
    args=ap.parse_args()
    try:
        print(json.dumps(verify(args.book_dir,args.metadata_root),indent=2))
    except (ValueError,KeyError,OSError,yaml.YAMLError) as exc:
        raise SystemExit('Registration check failed. '+str(exc if type(exc) is ValueError else type(exc).__name__)) from None
