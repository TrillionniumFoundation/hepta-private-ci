'use strict';
// Verify Git object identities, restore prior object accounting and validate cross-references.
// Read only. The command-line adapter needs full main and research history in one Git object store.
function audit({meta,tree,file,hash}) {
  const base='f1ed9b4708b50828590ca4a82996b8d679c01470';
  const head='31c959d1f5e25e6bd8399aba1e321dad7fbd489d';
  const ref='e5baf62e5660c09c6e7dce74269eccf57abfd2ff';
  const path0='tools/hcsn/grounded_stem_20261230/';
  const eligible=/\.(py|md|rs|hia|hepta)$/;
  const assert=(test,label)=>{if(!test)throw Error(label)};
  const bytes=x=>unescape(encodeURIComponent(x));
  const oid=(type,s)=>hash('sha1',type+' '+s.length+'\0'+s);
  const raw=hex=>hex.replace(/../g,x=>String.fromCharCode(parseInt(x,16)));
  const measure=s=>{const b=bytes(s);return {git_blob:oid('blob',b),bytes:b.length,
    lines:s.trimEnd().split('\n').length,sha256:hash('sha256',b)}};
  function index(path,sha){
    const s=file(ref,path0+path); assert(measure(s).git_blob===sha,path);
    return JSON.parse(s);
  }
  const prior=index('audit_follow.json','612f5dcd623c567fa5dfd3a1c137b044de66084c');
  const intake=index('intake_index.json','82f3291d2d61cc63ce8bbf9e357d44142c4c0868').body;
  const seen=new Set();let rows=0;
  for (const [name,d] of Object.entries(prior.indices)) {
    const s=file(prior.prior_ref,path0+name);
    assert(oid('blob',bytes(s))===d.sha,name);
    const lines=s.trimEnd().split(/\r?\n/),hdr=lines.shift().split('\t');
    assert(lines.length===d.rows&&hdr.includes('git_blob'),name);
    const one=new Set();
    for(const line of lines) {
      const a=line.split('\t'),id=a[hdr.indexOf('git_blob')];
      if(id&&(!name.startsWith('delta97_')||eligible.test(a[hdr.indexOf('path')]))) {
        assert(/^[0-9a-f]{40}$/.test(id),name);
        one.add(id);seen.add(id);
      }
    }
    rows+=lines.length;assert(one.size===d.eligible,name);
  }
  const previous={ref,table_ref:prior.prior_ref,tables:Object.keys(prior.indices).length,rows,table_union:seen.size};
  const update=files=>{for(const f of files)if(eligible.test(f.path))seen.add(f.after);return seen.size};
  previous.after_follow=update(prior.files);previous.after_intake=update(intake.files);
  assert(previous.table_union===intake.previous.before&&previous.after_follow===intake.previous.base&&previous.after_intake===intake.previous.head,'prior totals');
  const chain=[],cache=new Map();
  for(let id=head;;) {
    const c=meta(id);
    assert(c.sha===id&&chain.length<6&&c.parents.length===1,id);
    chain.unshift({sha:id,tree:c.tree,parents:c.parents});
    if(id===base)break;
    id=c.parents[0];
  }
  function listing(id) {
    if(!id)return new Map();
    if(!cache.has(id)) {
      const t=tree(id);
      const b=t.map(([m,kind,h,n])=>m.replace(/^0/,'')+' '+bytes(n)+'\0'+raw(h)).join('');
      assert(oid('tree',b)===id,id);
      const tab=new Map(t.map(([m,kind,h,n])=>[n,[m,kind,h]]));
      assert(tab.size===t.length,id);cache.set(id,tab);
    }
    return cache.get(id);
  }
  function compare(c,d) {
    const dirs=[],added=[];
    function walk(a,b,path) {
      const x=listing(a),y=listing(b);
      const changes=[...new Set([...x.keys(),...y.keys()])].filter(k=>String(x.get(k))!==String(y.get(k))).sort();
      dirs.push({path,base:a,head:b,old:x.size,now:y.size,different:changes.length});
      for(const k of changes) {
        const u=x.get(k),v=y.get(k),p=path?path+'/'+k:k;
        assert(v,'deletion '+p);
        if(v[1]==='tree'){
          assert(!u||u[0]===v[0]&&u[1]===v[1],p);
          walk(u?u[2]:null,v[2],p);
        } else {
          assert(!u&&v[0]==='100644'&&v[1]==='blob',p);
          added.push([p,v[2]]);
        }
      }
    }
    walk(c.tree,d.tree,'');
    return {base:c.sha,head:d.sha,dirs,added};
  }
  const steps=chain.slice(1).map((d,i)=>compare(chain[i],d));
  const all=compare(chain[0],chain[chain.length-1]);
  const flat=steps.flatMap(s=>s.added),same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  assert(flat.length===10&&same(flat.slice().sort(),all.added.slice().sort()),'endpoint');
  const files=[],docs={},identities={},matches={};
  const total={files:0,bytes:0,lines:0},subset={...total};
  function read(path,sha) {
    const s=file(head,path),id=measure(s);
    assert(id.git_blob===sha,path);const name=path.split('/').pop();
    assert(!Object.hasOwn(docs,name),name);
    docs[name]=s;identities[sha]={path,...id};return id;
  }
  for(const [path,sha] of all.added) {
    const commit=steps.find(t=>t.added.some(([p])=>p===path)).head;
    const id=read(path,sha),low=docs[path.split('/').pop()].toLowerCase();
    const freq={},keys={hcsn:/hcsn/g,theta:/theta|θ/g,pft:/\bpft\b|parameter field/g};
    for(const k of ['hia','rsi','neuron','cell'])keys[k]=new RegExp('(?<![a-z])'+k+'(?![a-z])','g');
    for(const [k,rx] of Object.entries(keys)){
      freq[k]=(low.match(rx)||[]).length;
      if(!matches[k])matches[k]=[0,0];
      if(freq[k]){matches[k][0]++;if(eligible.test(path))matches[k][1]++}
    }
    for(const z of eligible.test(path)?[total,subset]:[total]){z.files++;z.bytes+=id.bytes;z.lines+=id.lines}
    files.push({path,commit,mode:'100644',after:sha,bytes:id.bytes,lines:id.lines,sha256:id.sha256,freq});
  }
  previous.after_delta=update(files);
  const deps=intake.files.filter(f=>/\/(LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md|INDEPENDENT_MATHEMATICAL_REVIEW_V2.json)$/.test(f.path));
  assert(deps.length===2,'law');
  for(const d of deps){
    const dir=all.dirs.find(t=>t.path===d.path.slice(0,d.path.lastIndexOf('/')));
    assert(listing(dir.head).get(d.path.split('/').pop())[2]===d.after,d.path);
    const id=read(d.path,d.after);assert(id.sha256===d.sha256,d.path);
  }
  const json=name=>JSON.parse(docs[name+'.json']);
  const v1=json('INDEPENDENT_SOURCE_MATH_REVIEW_V1'),v2=json('DELTA_REVIEW_V2');
  const v3=json('COMPLETION_GEOMETRY_INDEPENDENT_REVIEW_V1');
  const manifest=[1,2].map(i=>json('DRAFT_SOURCE_MANIFEST_V'+i));
  const refs=[...manifest.flatMap(x=>x.files),...v1.input_identities,...v2.inputs,v2.prior_review,
    v3.reviewed_source,v3.associated_law_v2,v3.preserved_prior_peer];
  for(const r of refs){
    const id=identities[r.git_blob||r.git_blob_sha1];
    assert(id&&id.sha256===r.sha256&&id.bytes===r.bytes&&(r.lines===undefined||r.lines===id.lines),'identity '+JSON.stringify(r));
    if(r.path)assert(id.path.endsWith('/'+r.path),r.path);
  }
  for(const m of manifest)assert(m.files.reduce((s,f)=>s+f.lines,0)===(m.handwritten_lines||m.source_lines),'manifest');
  const edits={};
  for(const [k,names] of Object.entries({module:['rational_calibration_v1.py','rational_calibration_v2.py'],theory:['RATIONAL_CALIBRATION_V1_ZH.md','RATIONAL_CALIBRATION_V2_ZH.md']})){
    const [a,b]=names.map(n=>docs[n].split('\n'));
    const changes=v2.exact_text_delta[k];
    for(const z of changes.slice().reverse()){
      assert(same(a.splice(z.old_start-1,z.removed.length,...z.added),z.removed)&&same(b.slice(z.new_start-1,z.new_start-1+z.added.length),z.added),k);
    }
    assert(same(a,b),k);edits[k]=changes.length;
  }
  return {base,head,previous,chain,tree_count:cache.size,steps,endpoint_dirs:all.dirs,files,total,subset,matches,
    verified_references:refs.length,edits,verdicts:[v1.verdict,v2.verdict,v3.verdict],statuses:manifest.map(x=>x.status)};
}
if(typeof module!=='undefined'&&require.main===module){
  const {execFileSync}=require('node:child_process'),{createHash}=require('node:crypto');
  const repo=process.argv[2];if(!repo)throw Error('Pass path to local repository');
  const git=(...args)=>execFileSync('git',['-C',repo,'--no-replace-objects',...args],{encoding:'utf8',maxBuffer:128*1024*1024});
  const index=audit({
    meta(id){const [sha,tree,...parents]=git('show','-s','--format=%H %T %P',id).trim().split(' ');return {sha,tree,parents}},
    tree(id){return git('ls-tree','-z',id).split('\0').filter(Boolean).map(s=>{
      const i=s.indexOf('\t');return [...s.slice(0,i).split(' '),s.slice(i+1)];
    })},
    file:(rev,path)=>git('cat-file','blob',rev+':'+path),
    hash:(alg,data)=>createHash(alg).update(data,'latin1').digest('hex')
  });
  require('node:assert/strict').deepEqual(index,require('./main_hcsn_delta_index.json'));
  console.log(JSON.stringify({base:index.base,head:index.head,previous:index.previous,total:index.total,subset:index.subset}));
}
