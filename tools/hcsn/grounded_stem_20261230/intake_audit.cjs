'use strict';
// Run against a local Git object database, never fetch, import or execute upstream code.
function audit(get, digest, scan, summary, checkTrees) {
  const BASE='fc44989916a2832869db235845924ad403825b2d';
  const HEAD='f1ed9b4708b50828590ca4a82996b8d679c01470';
  const core='research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_core_recovered_v1/';
  const priorSHA='e1da8f8a9af1dd10bd49484e68bb830a20fdcb5d5513017500c8a8b48e79d33f';
  const prefix='research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/';
  const path0='tools/hcsn/grounded_stem_20261230/';
  const ensure=(ok,msg)=>{ if(!ok)throw Error(msg) };
  const {chain,trees,changes}=summary;
  ensure(chain.length===6&&chain[0].sha===BASE&&chain[5].sha===HEAD,'range');
  chain.slice(1).forEach((v,i)=>ensure(v.parents.length===1&&v.parents[0]===chain[i].sha,'parents'));
  ensure(trees[0].base===chain[0].tree&&trees[0].head===chain[5].tree,'trees');
  ensure(changes.length===15&&new Set(changes.map(f=>f.path)).size===15,'fifteen distinct additions');
  if(checkTrees)checkTrees(summary);
  let docs={}, total={bytes:0,lines:0}, same={bytes:0,lines:0};
  let matches={},eligible=/\.(py|md|rs|hia|hepta)$/;
  const files=changes.map(f=>{
    ensure(f.mode==='100644'&&(f.path.startsWith(prefix)||f.path.startsWith(core)),'path');
    let raw=get(HEAD,f.path),id=digest(raw);
    ensure(id.git_blob===f.after&&id.lines===f.lines,'blob');
    let name=f.path.slice(f.path.startsWith(core)?core.length:prefix.length);
    docs[name]=name.endsWith('.json')?JSON.parse(raw):raw;
    for(let counter of eligible.test(f.path)?[total,same]:[total]){
      counter.bytes+=id.bytes; counter.lines+=id.lines;
    }
    let low=raw.toLowerCase(),freq={};
    const keys={hcsn:/hcsn/g,theta:/theta|θ/g,pft:/\bpft\b|parameter field/g};
    for(let k of ['hia','rsi','neuron','cell'])keys[k]=new RegExp('(?<![a-z])'+k+'(?![a-z])','g');
    for(let [k,rx] of Object.entries(keys)){
      freq[k]=(low.match(rx)||[]).length;
      if(!matches[k])matches[k]=[0,0];
      if(freq[k]){matches[k][0]++; if(eligible.test(f.path))matches[k][1]++}
    }
    return {...f,bytes:id.bytes,sha256:id.sha256,freq};
  });
  function validate(key,r){
    for(let f of ['bytes','git_blob','sha256','lines'])if(key[f]!==undefined)ensure(key[f]===r[f],'identity '+f);
  }
  const rev=docs['REVISION_V2.json'],ref=docs['BASIS_REFERENCE.json'];
  const peer=docs['INDEPENDENT_MATHEMATICAL_REVIEW_V2.json'];
  ensure(rev.source_only&&rev.new_numerical_calls===0&&rev.new_scientific_executions===0,'revision scope');
  ensure(ref.published_basis_commit===BASE&&ref.published_theory.length===4,'basis version');
  for(let t of ref.published_theory)validate(t,digest(get(BASE,t.path)));
  ensure(!ref.original_local_package.complete_package_recovered&&ref.original_local_package.file_count===14,'offline scope');
  ensure(peer.verdict===rev.current_status&&peer.verdict==='PASS_MATHEMATICAL_SOURCE_WITH_SCOPE','peer');
  ensure(peer.preserved_v1_review.paper_checks.length===24&&peer.preserved_v1_review.blocking_findings.length===2,'v1 checks');
  ensure(peer.v2_delta_checks.length===16&&peer.v2_delta_checks.every((r,i)=>r.verdict===(i===15?'PASS_WITH_SCOPE':'PASS')),'v2 checks');
  for(let k of ['candidate_imports','candidate_calls','numerical_roots_or_references','simulations','neural_or_torch_calls','media_decodes','provider_calls','scientific_runs'])ensure(peer.execution_counts[k]===0,k);
  for(let row of [rev.original_paper,rev.revised_paper,rev.independent_review])validate(row,digest(get(HEAD,prefix+row.path)));
  let parts=r=>Object.fromEntries(docs[r.path].split(/(?=^## )/m).map((q,i)=>[i?q.split('\n')[0]:'preamble',q.trimEnd()+'\n']));
  let a=parts(rev.original_paper),b=parts(rev.revised_paper), sections=[];
  for(let [i,row] of peer.source_section_comparison.entries()){
    let x=a[row.section],y=b[row.section],state=x===undefined?'ADDED':x===y?'EXACT_UNCHANGED':'CHANGED';
    ensure(y&&state===row.status&&row.v2_sha256===digest(y).sha256&&(!x||row.v1_sha256===digest(x).sha256),'section '+i);
    sections.push(state);
  }
  ensure(sections.length===14&&Object.keys(a).length===13&&Object.keys(b).length===14,'section count');
  const mf=docs['RECOVERY_MANIFEST_V1.json'],freeze=docs['history/SOURCE_FREEZE_V1.json'];
  const plan=docs['MANUAL_CASE_PLAN_V1.json'],cand=docs['history/SOURCE_CANDIDATE_V1.json'];
  ensure(mf.status==='EXACT_PARTIAL_ORIGINAL_RECOVERY'&&!mf.complete_original_package_recovered&&mf.files.length===8,'partial recovery');
  ensure(mf.actual_qualification_status==='NOT_EXECUTED'&&Object.values(mf.execution).every(x=>x===0),'qualification');
  ensure(mf.original_source_files_recovered===6&&mf.original_source_files_total===8,'coverage');
  for(let f of mf.files)validate(f,digest(get(HEAD,core+f.path)));
  validate(cand.source_freeze,digest(get(HEAD,core+'history/SOURCE_FREEZE_V1.json')));
  ensure(freeze.files.length===8&&!cand.numerical_execution_authorized,'freeze');
  let absent=[];
  for(let f of freeze.files){
    let available=mf.files.find(r=>r.path===f.relative_path);
    if(!available)absent.push(f.relative_path);
    validate(f,available||mf.unavailable_original_sources.find(r=>r.path===f.relative_path));
  }
  ensure(absent.join('|')==='SOURCE_PINS_V1.json|freeze_source_only.py','missing');
  ensure(plan.cases===28&&plan.actual_update_calls===0&&plan.positive_or_contract_result_cases.length===8&&plan.rejections.length===20,'manual plan');
  let limits=cand.bounds;
  ensure(limits.hidden_states===8&&limits.actions===8&&limits.joint_observable_outcomes===16&&limits.input_fraction_bits===64,'bounds');
  let prior=get(null,path0+'audit_follow.json');
  ensure(digest(prior).sha256===priorSHA,'prior index');
  const d=JSON.parse(prior);
  ensure(d.head===BASE,'prior boundary');
  const seen=new Set();let rows=0;
  for(let [name,desc] of Object.entries(d.indices)){
    let idList=scan(d.prior_ref,path0+name,desc);
    ensure(idList.length===desc.eligible&&new Set(idList).size===idList.length,'eligible');
    rows+=desc.rows;
    for(let id of idList){ensure(/^[a-f0-9]{40}$/.test(id),'bad id');seen.add(id)}
  }
  let before=seen.size;
  for(let f of d.files)if(eligible.test(f.path))seen.add(f.after);
  let base=seen.size;
  for(let f of files)if(eligible.test(f.path))seen.add(f.after);
  ensure(rows===18387&&before===16727&&base===16739&&seen.size===16747,'denominator');
  return {total,same,matches,sections,files,core:{absent,limits,qualification:mf.actual_qualification_status},basis:ref.published_theory,previous:{sha256:priorSHA,prior_ref:d.prior_ref,indices:Object.keys(d.indices).length,rows,before,base,head:seen.size}};
}

// CLI ENTRY
if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),cp=require('node:child_process'),crypto=require('node:crypto');
  const repo=process.argv[2];
  if(!repo)throw Error('Pass a complete local Git repository including prior audit history');
  const env={...process.env,GIT_NO_LAZY_FETCH:'1',GIT_NO_REPLACE_OBJECTS:'1',GIT_OPTIONAL_LOCKS:'0',GIT_TERMINAL_PROMPT:'0'};
  const git=(...args)=>cp.execFileSync('git',['-C',repo,...args],{env,encoding:'utf8',maxBuffer:8*1024*1024});
  function digest(x){
    let bytes=Buffer.byteLength(x);
    return {bytes,lines:x.trimEnd().split('\n').length,
      git_blob:crypto.createHash('sha1').update('blob '+bytes+'\0'+x).digest('hex'),
      sha256:crypto.createHash('sha256').update(x).digest('hex')};
  }
  const get=(ref,path)=>git('cat-file','blob',(ref||'2a3d3a7f0a6cfbb910f250636196fe044390610a')+':'+path);
  const scan=(rev,path,desc)=>{
    const raw=get(rev,path),rows=raw.trimEnd().split(/\r?\n/),hdr=rows.shift().split('\t');
    if(digest(raw).git_blob!==desc.sha||rows.length!==desc.rows)throw Error('TSV');
    let seen=new Set();
    for(let line of rows){
      let cols=line.split('\t'),id=cols[hdr.indexOf('git_blob')];
      if(id&&(!path.includes('/delta97_')||/\.(py|md|rs|hia|hepta)$/.test(cols[hdr.indexOf('path')])))seen.add(id);
    }
    return [...seen];
  };
  function checkTrees({chain,trees,changes,nTrees}){
    let touched=new Set();
    for(let c of chain){
      let s=git('show','-s','--format=%T %P',c.sha).trim();
      if(s!==[c.tree,...c.parents].join(' '))throw Error('commit '+c.sha);
    }
    function tree(id){
      if(!id)return new Map();
      touched.add(id);
      let m=new Map();
      for(let line of git('ls-tree','-z',id).split('\0'))if(line){
        let q=line.indexOf('\t');
        m.set(line.slice(q+1),line.slice(0,q));
      }
      return m;
    }
    function walk(old,head,path='',listing=[],files=[]){
      const a=tree(old),b=tree(head),names=[...new Set([...a.keys(),...b.keys()])].sort(),diff=names.filter(k=>a.get(k)!==b.get(k));
      listing.push({path,base:old,head,bsize:a.size,hsize:b.size,shared:names.length-diff.length,changed:diff.length});
      for(let k of diff){
        let loc=(path?path+'/':'')+k;
        let [mode,type,after]=b.get(k).split(' ');
        if(type==='tree')walk(a.has(k)?a.get(k).split(' ')[2]:null,after,loc,listing,files);
        else{
          if(a.has(k)||type!=='blob')throw Error('unexpected change');
          files.push({path:loc,mode,after});
        }
      }
      return {listing,files};
    }
    const same=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error('different tree boundary')};
    const diff=walk(chain[0].tree,chain[5].tree);
    same(diff.listing,trees);
    const project=({path,mode,after})=>({path,mode,after});
    same(diff.files,changes.map(project).sort((a,b)=>a.path<b.path?-1:+(a.path>b.path)));
    for(let i=1;i<chain.length;i++){
      let cur=walk(chain[i-1].tree,chain[i].tree);
      same(cur.files,changes.filter(f=>f.commit===chain[i].sha).map(project));
    }
    same(touched.size,nTrees);
  }
  const index=JSON.parse(fs.readFileSync(__dirname+'/intake_index.json','utf8'));
  const body=audit(get,digest,scan,index.summary,checkTrees);
  if(JSON.stringify(index.body)!==JSON.stringify(body))throw Error('index differs');
  process.stdout.write(JSON.stringify({total:body.total,same:body.same,matches:body.matches,previous:body.previous})+'\n');
}
