"""Offline HCSN historical tip metadata inventory. Reads manifests, not source bodies."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
from functools import lru_cache
from pathlib import Path,PurePosixPath as P
import json,gzip,re,argparse

AUDIT='80d6cd811434efb333cee92a027ae5cd053f6094'
INDEX='7c6385ffbb88e33cc61df084b984adaf329aea7e'
MAIN='41e74bb8d91fd141a7f46301d84de165810a85354e15c31b8f5fe9c046199ad5'
UNION='d6db2d6ae761b1ee26cdcd43d46765cf17df1e0f4cc49385106781f8a006c260'
DIRECT='5aac5e8b9a84cb5caabbcaabc597aac72640ac221ed4f404d79aa3e332606e1b'
SYSTEM=set('.c .java .kt .kts .swift .go .mm .hpp .mjs .ts .js .rs .hia .hepta .hiaasm .cu .cpp .h .cc'.split())
RULE='hcsn|rrsnn|rollover|continuous[-_]?spik|hepta-neuron|hepta-ndu|wsp'
def need(ok,name):
    if not ok:raise ValueError(name)
def digest(b):
    return sha256(b).hexdigest()
def packed(obj,ascii=True):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=ascii).encode()
def read(p):
    return json.loads(p.read_bytes())
def reconstruct(d,cache,baseline,direct):
    refs=read(d/'branch_heads.json')['heads']
    heads=set(refs.values())
    pinned=read(d/'results'/'tip_audit.json')
    need(digest((d/'results'/'tip_audit.json').read_bytes())==
          '79d67878318254e1a53a8ad2c15f6a5cccd18f44e6411d3f808bfe4be70f4de9','tip audit')
    need(digest((d/'branch_heads.json').read_bytes())==
          '31116b5a86e11278cb64d691acaf7b5f3fafa489f96df4f5780e816cc9cba6cc','branch heads')
    recent_file=d/'results'/'branch_direct_trees.json'
    recent=read(recent_file)
    need(digest(recent_file.read_bytes())==pinned['direct_sha256'],'fresh tree digest')
    roots=read(d/'results'/'branch_roots.json')
    need(set(roots)==heads==set(pinned['heads']),'current tips')
    need(digest((d/'results'/'branch_roots.json').read_bytes())==pinned['root_ids'],'root index')
    rows=read(baseline)
    need(digest(packed(sorted(rows),False))==MAIN==pinned['snapshot_index_sha256'],'main tree')
    main={p:b for p,b,z in rows}
    base=set(main.values())
    def raw(s):
        b=(cache/s).read_bytes()
        need(sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==s,'archive Git ID')
        return b
    old=json.loads(gzip.decompress(raw(AUDIT)))
    index=raw(INDEX)
    need(old['path_rule']==RULE and digest(index)==old['content_index_sha256'],'archive bind')
    tips={i:r['tip'] for i,r in enumerate(old['branches']) if r['tip'] in heads}
    need(all(r['tree_review_completed'] for r in old['branches']),'archived cover')
    need(all(old['branches'][i]['tree']==roots[v] for i,v in tips.items()),'old tips')
    changes=defaultdict(set)
    counts=Counter()
    for line in gzip.decompress(index).splitlines():
        ent=json.loads(line)
        ids=set(ent['tip_indices'])
        need(len(ids)==len(ent['tip_indices']),'repeated index')
        counts.update(ids)
        p,b=ent['path'],ent['blob']
        if 'hcsn' in p.lower() and main.get(p)!=b:
            for idx in ids:
                if idx in tips:changes[p,b].add(tips[idx])
    need(set(counts)==set(range(len(old['branches']))) and
         all(counts[j]==r['path_rule_blobs'] for j,r in enumerate(old['branches'])),'archived membership')
    fresh=read(direct)
    need(digest(direct.read_bytes())==DIRECT,'direct diff identity')
    need(set(fresh)==set(recent)==heads-set(tips.values()),'missing direct tips')
    need(all(recent[t]['tree']==roots[t] for t in recent),'fresh tree roots')
    for t,vals in fresh.items():
        need(len(vals)==pinned['heads'][t]['exact_diff']==len(set(p for p,b in vals)),'direct counts')
        for p,b in vals:
            need('hcsn' in p.lower() and main.get(p)!=b,'direct diff')
            changes[p,b].add(t)
    found=Counter(t for tips_in in changes.values() for t in tips_in)
    need(all(found[t]==stats['exact_diff'] for t,stats in pinned['heads'].items()),'per-tip count')
    need(digest(packed(sorted(changes)))==UNION==pinned['union']['sorted_pair_sha256'],'path/blob union')
    objects=defaultdict(dict)
    for (p,b),who in changes.items():
        if b not in base:objects[b][p]=sorted(who)
    need(len(objects)==44762==pinned['union']['objects_absent_from_baseline'],'missing historical blobs')
    return objects,dict(branches=len(refs),tips=len(heads),inherited_tips=len(set(tips.values())),
           direct_tips=len(fresh),main_commit=pinned['snapshot'],prior_union=pinned['union'],
           unique_main_blobs=len(base),archive_coverage=sum(counts.values()))

# Match components, avoiding e.g. RSI in 'persistence', stem in 'system',
# screen in 'precision_screen' or differentiation in 'differentiable'.
def pattern(body):
    return re.compile(r'(?<![a-z0-9])(?:'+body+r')(?![a-z0-9])',re.I)
INTEREST={
    'device':pattern(r'android|ios|adb|phone|mobile|desktop|x11|computer[-_ ]use|screen[-_ ](?:capture|reader|shot)|screenshot|accessibility|device(?:s|[-_ ](?:act|action|effect|bridge|input|output|interface|control|runtime))?|window[-_ ]control|keyboard|mouse|touchscreen|actuator|gui|ui[-_ ]automation|computer[-_ ](?:control|agent)|browser[-_ ](?:action|control|agent)|external[-_ ]effect|execution[-_ ](?:intent|receipt)|action[-_ ](?:guard|mask|dispatch|proposal)'),
    'cell':pattern(r'hepta[-_ ](?:neuron|cell)|neuron|neurons|stem|stemcell|cells?|cellular|mitosis|differentiation|differentiate|division|lineage|daughter|organ(?:s)?|rolehia|role[-_ ](?:contract|vectors|head|readout)|organogenesis'),
    'edit':pattern(r'self[-_ ]?(?:edit(?:ing)?|modify|repair|improv(?:e|ement)|upgrade|write)|(?:weight|parameter|direct|online|feedback|knowledge|causal|model|local)[-_ ](?:edit(?:s|ing|or)?|write|update)|edit(?:s|ing|or)?[-_ ](?:weight|parameter|policy|model|rule)|rsi|plasticity|direct[-_ ]programmed|weight[-_ ]compiler|edit(?:s|ing|or)?|relearn|evolv(?:e|ing)|evolution|metaplasticity'),
    'pft':pattern(r'pft[0-9]*|parameter[-_ ]field(?:[-_ ]theory)?|parameterfield'),
    'theta':pattern(r'theta[0-9]*|θ'),
    'hia':pattern(r'hia[0-9]*|rolehia|hiaasm|hepta[-_ ](?:assembly|compiler)|(?:q24|q38)[-_ ](?:kernel|readout)'),
    'modality':pattern(r'multimodal|modalit(?:y|ies)|cross[-_ ]modal|omni(?:modal)?|audio|speech|spoken|video|image|text|vision|language|handwrit(?:ing|ten)|ocr'),
}
PRIORITY=('device','edit','cell','pft','theta','hia','modality')
VENDOR=pattern(r'vendor(?:ed|s)?|third[-_ ]?party|node_modules|site[-_ ]packages|vendored[-_ ]deps')
COPIED=pattern(r'upstream(?:[-_ ][0-9a-f]+)?|copied|copy|mirror(?:ed)?|source[-_ ]snapshot|snapshot[-_ ]source|original[-_ ]snapshot|executed[-_ ]sources|historical[-_ ]sources|frozen[-_ ]source|recovered[-_ ]failed[-_ ]source|checkout|source[-_ ]context|source[-_ ]release')
@lru_cache(maxsize=None)
def origin(p):
    if VENDOR.search(p):return 'vendor_marker'
    if COPIED.search(p):return 'copy_marker'
    return 'project_path'
@lru_cache(maxsize=None)
def topics(p):
    return tuple(k for k in PRIORITY if INTEREST[k].search(p))
@lru_cache(maxsize=None)
def preference(p):
    tags=topics(p)
    base=P(p).name
    rank=min((PRIORITY.index(k) for k in tags),default=len(PRIORITY))
    direct=any(INTEREST[k].search(base) for k in tags)
    time=max((int(v) for v in re.findall('202[0-9][01][0-9][0-3][0-9]',p)),default=0)
    low=bool(re.search(r'^(?:test_|verify_|audit_|__init__|conftest|check_|review_)',base))
    return (int(origin(p)!='project_path'),int(not tags),-min(3,len(tags)),
            rank,int(not direct),int(low),-time,len(p),p)
def python_queue(objects):
    rows=[]
    for blob,aliases in objects.items():
        paths=[p for p in aliases if P(p).suffix.lower()=='.py']
        if not paths:continue
        p=min(paths,key=preference)
        rows.append([p,blob,0,aliases[p][0]])
    return sorted(rows,key=lambda row:(preference(row[0]),row[1]))

# Categories concern paths, never verified type, provenance or authorship.
ORDER=('system','python','cython','aux_source','documents','model_hint','tensor_container',
       'machine_records','tabular_media','archive_shard','binary','workflow_config',
       'run_log','checksum','text','other')
MODEL=pattern(r'weights?|checkpoint[s]?|ckpt|safetensors|model[s]?|selected|trained|parameters?|theta|state_dict')
MODEL_EXT={'.safetensors','.checkpoint','.ckpt','.onnx','.gguf','.pth'}
ARRAY={'.npz','.npy','.pt','.vector','.f32','.f64','.h5','.hdf5'}
SHARD=re.compile(r'(?i)\.(?:part[-_]?\d*|vol\d+|gzpart|\d{3,})$')
BUNDLE=pattern(r'evidence|captures?|snapshot[s]?|frozen|receipt[s]?|artifacts?|bundles?|archived?|extracted|reproductions?|ci[-_ ]readbacks')
@lru_cache(maxsize=None)
def category(p):
    name=P(p).name.lower()
    ext=P(p).suffix.lower()
    if ext in SYSTEM:return 'system'
    if ext=='.py':return 'python'
    if ext in {'.pyx','.pxd'}:return 'cython'
    if ext in {'.sh','.bat','.ps1','.pyw','.pyi','.bzl','.bazel','.cuh','.inc','.patch','.diff','.sql','.r','.lua','.s'}:return 'aux_source'
    if ext in {'.md','.mdx','.rst','.pdf','.html','.tex','.docx','.org','.adoc'}:return 'documents'
    if ext in MODEL_EXT or (ext in ARRAY|{'.bin'} and MODEL.search(p)):return 'model_hint'
    if ext in ARRAY:return 'tensor_container'
    if ext in {'.json','.jsonl','.ndjson'}:return 'machine_records'
    if ext in {'.csv','.tsv','.parquet','.png','.svg','.jpg','.webp','.jpeg','.wav','.mp4','.gif','.flac','.bmp','.tif','.bmp','.ppm'}:return 'tabular_media'
    if ext in {'.tar','.zip','.tgz','.gz','.bz2','.xz','.lz4','.zst','.7z','.b64','.hex'} or SHARD.search(name):return 'archive_shard'
    if ext in {'.o','.a','.so','.bin','.exe','.dll','.wasm','.class','.dylib','.elf','.obj'}:return 'binary'
    if ext in {'.yaml','.yml','.cfg','.toml','.lock','.ini','.xml'} or name.startswith(('requirements','.gitignore')):return 'workflow_config'
    if ext in {'.log','.out','.err','.stdout','.stderr','.exit','.time','.exitcode'} or pattern(r'stdout|stderr|logs?').search(name):return 'run_log'
    if ext in {'.sha256','.sha1','.md5'} or 'sha256sum' in name:return 'checksum'
    if ext in {'.txt','.text'}:return 'text'
    return 'other'

def main_group(aliases):
    types={category(p) for p in aliases}
    return next(k for k in ORDER if k in types)

def provenance(aliases):
    marks={origin(p) for p in aliases}
    if len(marks)>1:return 'mixed_markers'
    return next(iter(marks))

def topic_union(paths):
    return sorted({tag for p in paths for tag in topics(p)},key=PRIORITY.index)

def systems_alignment(objects,root):
    ids=defaultdict(list)
    for p,b,who in sorted((p,b,tips) for b,v in objects.items() for p,tips in v.items()
                          if category(p)=='system'):
        ids[b].append([p,who[0],len(who)])
    need(dict(ids)==read(root/'system_sources_index.json'),'system grouping differs')
    need(len(ids)==695 and sum(map(len,ids.values()))==723,'system counts')
    return ids

def inspect(objects,d,index_file=None):
    systems=systems_alignment(objects,d)
    queue=python_queue(objects)
    qdigest=digest(packed(queue))
    need(len(queue)==8702 and qdigest==
         '8366cfa2f89796c76138de663987989c722b312e29c2adf6e52a6d06860af1e1','python retrieval identity')
    emitted=sha256()
    counts=Counter()
    aliases=Counter()
    origin_groups=defaultdict(Counter)
    category_tips=defaultdict(set)
    topic_groups=defaultdict(Counter)
    topic_tips=defaultdict(set)
    topic_duplicate=Counter()
    path_categories=Counter()
    category_overlap=Counter()
    all_tips=set()
    repeats=Counter()
    precise=Counter()
    extensions=Counter()
    targeted={
        'interaction':pattern(r'android|ios|adb|phone|mobile|desktop|x11|computer[-_ ]use|screen[-_ ](?:capture|reader|shot)|screenshot|accessibility|window[-_ ]control|keyboard|mouse|touchscreen|gui|ui[-_ ]automation|computer[-_ ](?:control|agent)|browser[-_ ](?:action|control|agent)'),
        'lineage':pattern(r'mitosis|differentiation|differentiate|division|divide|lineage|daughter|organogenesis|cell[-_]split|split[-_]cell|cell[-_]growth|growth[-_]runtime|speciali[sz]ation'),
        'weight_edit':pattern(r'self[-_ ]?(?:edit(?:ing)?|modify|repair|improv(?:e|ement)|upgrade|write)|weight[-_ ](?:edit(?:s|ing|or)?|write|update)|edit(?:s|ing|or)?[-_ ](?:weight|parameter|policy|model|rule)|plasticity|metaplasticity'),
    }
    non_system_paths=set()
    python_paths=set()
    source_copy=Counter()
    marker_pairs=Counter()
    service_markers=Counter()
    for b,v in sorted(objects.items()):
        kind=main_group(v)
        tags=topic_union(v)
        owners=provenance(v)
        coverage={t for tips in v.values() for t in tips}
        all_tips.update(coverage)
        counts[kind]+=1
        aliases[kind]+=len(v)
        origin_groups[kind][owners]+=1
        category_tips[kind].update(coverage)
        variants=set(category(p) for p in v)
        category_overlap['multiple_categories']+=int(len(variants)>1)
        category_overlap['system_and_other']+=int('system' in variants and len(variants)>1)
        if len(v)>1:repeats['objects_with_several_paths']+=1
        if len(coverage)>1:repeats['objects_at_multiple_tips']+=1
        repeats['path_tip_instances']+=sum(len(tips) for tips in v.values())
        for p in v:
            path_categories[category(p)]+=1
            if b not in systems:non_system_paths.add(p)
            if category(p)=='python':python_paths.add(p)
        if kind=='system':continue
        repeats['non_system_path_tip_instances']+=sum(len(tips) for tips in v.values())
        for extension in {P(p).suffix.lower() for p in v}:
            if extension in ('.pt','.npz','.npy','.bin','.safetensors','.checkpoint','.pdf','.md','.py','.pyx'):
                extensions[extension]+=1
        if len(v)>1:source_copy['several_paths']+=1
        if any(BUNDLE.search(p) for p in v):source_copy['package_context_hint']+=1
        if kind=='python':
            only=[p for p in v if category(p)=='python']
            if len(only)>1:source_copy['python_several_py_paths']+=1
            if any(BUNDLE.search(p) for p in only):source_copy['python_package_context_hint']+=1
            for key,find in targeted.items():
                if any(find.search(p) for p in only):precise[key]+=1
            for label in topic_union(only):
                service_markers[label]+=1
            if not topic_union(only):service_markers['no_path_marker']+=1
            if len(topic_union(only))>=2:service_markers['two_or_more']+=1
        if not tags:topic_duplicate['untagged']+=1
        if len(tags)>=2:topic_duplicate['two_or_more']+=1
        for tag in tags:
            topic_groups[tag][kind]+=1
            topic_tips[tag].update(t for p,tips in v.items() if tag in topics(p) for t in tips)
        for tag in {origin(p) for p in v}:marker_pairs[tag]+=1
        # One deterministic line per distinct non-system object. All real
        # aliases and every tip are preserved, not just the retrieval tip.
        line=packed([b,kind,owners,tags,[[p,v[p]] for p in sorted(v)]])+b'\n'
        emitted.update(line)
        if index_file is not None:index_file.write(line)
    n=len(objects)-len(systems)
    need(sum(counts.values())==44762 and n==44067,'disjoint inventory')
    need(sum(aliases.values())==sum(path_categories.values())==46714,'path pairs')
    need(emitted.hexdigest()=='44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed',
         'all non-system aliases and tip memberships')
    need(all(q[0] in objects[q[1]] and q[3] in objects[q[1]][q[0]] and q[2]==0 for q in queue),
         'queue does not point to observed occurrence')
    well=Counter()
    for k in ORDER:
        if k!='system':well.update(origin_groups[k])
    topic_breakdown={}
    for label in PRIORITY:
        counter=topic_groups[label]
        topic_breakdown[label]=dict(non_system=sum(counter.values()),python_paths_by_object=service_markers[label],
                      tips=len(topic_tips[label]),by_class=dict(counter))
    info=dict(objects=len(objects),path_objects=sum(aliases.values()),distinct_paths=len({p for v in objects.values() for p in v}),
        tips_with_absent_objects=len(all_tips),non_system_objects=n,
        non_system_path_objects=sum(aliases.values())-aliases['system'],
        non_system_distinct_paths=len(non_system_paths),physical_categories=dict(counts),
        primary_category_path_objects=dict(aliases),category_by_path_object=dict(path_categories),
        categories_overlapping=dict(category_overlap),category_tip_counts={k:len(v) for k,v in category_tips.items()},
        origin_by_primary_category={k:dict(v) for k,v in origin_groups.items()},
        non_system_origin=dict(well),origin_any_alias=dict(marker_pairs),repeats=dict(repeats),source_aliases=dict(source_copy),
        topic_hits=topic_breakdown,non_system_tag_overlap=dict(topic_duplicate),
        python_paths=len(python_paths),python_any_topic_counts=dict(service_markers),
        strict_python_terms=dict(precise),non_system_any_extension=dict(extensions),
        python_queue=dict(entries=len(queue),sha256=qdigest,bytes=len(packed(queue)),unique_tips=len({row[3] for row in queue}),
                          origin_of_selected_path=dict(Counter(origin(q[0]) for q in queue)),
                          first_topic_rank={k:next(i for i,row in enumerate(queue,1) if k in topics(row[0]))for k in PRIORITY}),
        non_system_canonical_jsonl_sha256=emitted.hexdigest())
    return info,queue

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path,help='cache with two pinned gzipped metadata objects')
    ap.add_argument('baseline',type=Path,help='baseline [path, blob, size] rows')
    ap.add_argument('direct',type=Path,help='fresh-tip path and blob pairs by commit')
    ap.add_argument('out',type=Path)
    ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--python-queue',type=Path,help='optional retrieval list for .py (size placeholder 0)')
    ap.add_argument('--index',type=Path,help='optional complete non-system metadata JSONL for internal use')
    opt=ap.parse_args()
    objects,source=reconstruct(opt.root,opt.cache,opt.baseline,opt.direct)
    if opt.index:
        with opt.index.open('xb') as handle:
            info,queue=inspect(objects,opt.root,handle)
    else:
        info,queue=inspect(objects,opt.root)
    report=dict(script_sha256=digest(Path(__file__).read_bytes()),archived_tree=AUDIT,
                archived_index=INDEX,baseline_digest=MAIN,direct_digest=DIRECT,source=source,summary=info,
                scope='path/string classification and Git identities only. No claim about contents, legal authorship, adoption or execution.')
    with opt.out.open('x') as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write('\n')
    if opt.python_queue:
        with opt.python_queue.open('xb') as f:f.write(packed(queue))
    print(info['objects'],info['non_system_objects'],info['python_queue']['entries'])

if __name__=='__main__':
    main()
