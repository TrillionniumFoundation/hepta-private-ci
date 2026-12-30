"use strict";
// Exact dyadic coordinates. Multiplying individual points or whole matrices by
// positive powers of two leaves subspaces and the affine feature ratios unchanged.
const assert=(x,msg)=>{if(!x)throw Error(msg)};
function integers(a){
  const items=a.flat().map(s=>{
    const m=/^(-?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?\d+)$/.exec(s);
    assert(m,"bad hexadecimal");
    return [(m[1]?-1n:1n)*BigInt("0x"+m[2]+m[3]),Number(m[4])-4*m[3].length];
  });
  const e=Math.min(...items.map(x=>x[1]));let k=0;
  return a.map(row=>row.map(()=>{const [v,j]=items[k++];return v<<BigInt(j-e)}));
}
const dot=(A,v)=>A.map(row=>row.reduce((s,b,i)=>s+b*v[i],0n));
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b)[a,b]=[b,a%b];return a}
function basis(points){
  const rows=[];
  for(let r of points){
    for(const [i,v] of rows){
      if(r[i]===0n)continue;
      r=r.map((x,j)=>x*v[i]-r[i]*v[j]);
      const d=r.reduce(gcd,0n);if(d>1n)r=r.map(x=>x/d);
    }
    const j=r.findIndex(x=>x!==0n);
    if(j>=0)rows.push([j,r]);
  }
  return rows.map(([i,r])=>r);
}
function exact(f){
  const start=integers([f.initial_hex])[0],maps=f.maps_hex.map(m=>({A:integers(m.A),C:integers(m.C)}));
  const first={};
  let level=[{word:"",v:start}],states=[start],features=[],constant=[],witnesses=[],ranks=[];
  for(let i=1;i<=5;i++){
    level=level.flatMap(t=>maps.map(({A,C},b)=>{
      const word=t.word+b,v=dot(A,t.v),y=dot(C,v);
      states.push(v);features.push(y);
      if(/^0+$|^1+$/.test(word))constant.push(y);
      if(i<=2)first[word]=y;
      if(i<=2)witnesses.push([word,Number(y[0]-y[1])/Number(y[2])]);
      return {word,v};
    }));
    ranks.push([basis(states).length,basis(features).length,basis(constant).length]);
  }
  const V=basis(states),F=basis(features);
  for(const {A,C} of maps)for(const v of V){
    const z=dot(A,v);
    assert(basis([...V,z]).length===V.length,"unclosed state space");
    assert(basis([...F,dot(C,z)]).length===F.length,"unclosed observation space");
  }
  function det(last){
    const [a,b,c]=["0","1",last].map(w=>first[w]);
    const d=a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]);
    const e=a[2]*b[2]*c[2],g=gcd(d,e);
    return {numerator:String(d/g),denominator:String(e/g),numeric:Number(d)/Number(e)};
  }
  return {constant_det:det("00"),switch_det:det("10"),ranks,dimension:3-F.length,annihilates:F.every(x=>x[0]===x[1]),witnesses};
}

// Exhaust exact reachable frame-boundary states, not rectangular interval products.
function readBit(pos,a){
  assert(Number.isInteger(pos)&&pos>=0&&pos<4&&Number.isInteger(a)&&a>=0&&a<=255,"integer lane");
  return Number(a<=(pos===0?231:222));
}
function clock(bank,err,versions=[0,1]){
  assert(bank.denominator===255&&[0,1,2,3].includes(err),"unexpected integer clock");
  function tick(states,c){
    const [u,v,w,x,y]=c,next=new Set();
    const clamp=z=>Math.min(255,Math.max(0,z));
    for(const code of states){
      const b=code>>8,a=code&255;
      const qb=Math.floor((u*b+v*a+127)/255)+w,qa=Math.floor((x*a+127)/255)+y;
      for(let i=-err;i<=err;i++)for(let j=-err;j<=err;j++)
        next.add((clamp(qb+i)<<8)+clamp(qa+j));
    }
    return next;
  }
  const lanes=[],union=[new Set(),new Set()];
  for(let pos=0;pos<4;pos++){
    const intervals=versions.map(()=>[-1,256]);
    const bins=versions.map(()=>[new Set(),new Set()]);
    const seen=new Set([(bank.start[0]<<8)+bank.start[1]]);
    let fresh=seen,depth=0,firstFailure=null;
    while(fresh.size){
      const more=new Set();depth++;
      for(const [i,version] of versions.entries())for(let bit=0;bit<2;bit++){
        let active=fresh;
        for(let t=0;t<5;t++){
          const pair=version&&t===0?bank.pulse:bank.cold;
          active=tick(active,pair[t===pos?bit:0]);
        }
        const cut=bank.threshold[version][version?0:pos];
        for(const code of active){
          bins[i][bit].add(code);union[bit].add(code);
          if(err<=2)assert(readBit(pos,code&255)===bit,"A bit mismatch");
          const out=code>>8;
          if(Number(out>=cut)!==bit&&firstFailure===null)firstFailure=depth;
          intervals[i][bit]=bit?Math.min(intervals[i][1],out):Math.max(intervals[i][0],out);
          if(!seen.has(code))more.add(code);
        }
      }
      for(const code of more)seen.add(code);
      fresh=more;
    }
    const collisions=bins.map(([zero,one])=>[...zero].filter(v=>one.has(v)).length);
    const a=bins.map(([zero,one])=>[Math.min(...[...zero].map(x=>x&255)),Math.max(...[...one].map(x=>x&255))]);
    const cut=pos===0?231:222;
    const decoded=a.every(([min0,max1])=>max1<=cut&&cut<min0);
    if(err<=2)assert(decoded,"A threshold failed");
    const overlap=[...bins[0][0]].filter(t=>bins[0][1].has(t)).sort((a,b)=>a-b);
    const same=overlap.length?[overlap[0]>>8,overlap[0]&255]:null;
    lanes.push({pos,states:seen.size,max_shortest:depth-1,intervals,a,cut,decoded,
                firstFailure,collisions,old_state_collision:same});
  }
  const common=versions.map((v,i)=>[1+Math.max(...lanes.map(l=>l.intervals[i][0])),
                                      Math.min(...lanes.map(l=>l.intervals[i][1]))]);
  const untagged_overlap=[...union[0]].filter(t=>union[1].has(t)).length;
  return {err,versions,lanes,common,untagged_overlap};
}

function project(source){
  const at=(k)=>JSON.parse(source[k]);
  const taps=["tap01","tap05","tap1"].map(k=>{
    const t=at(k),tests=Object.values(t.tests),a=tests.flatMap(x=>Object.values(x.checks));
    assert(a.every(q=>q.changed===0&&q.old===q.new&&q.peak===0),"changed prior outputs");
    assert(tests.every(q=>q.port_changed===0),"port mismatch");
    return {compared:a.reduce((s,x)=>s+x.n,0),ports:tests.reduce((s,x)=>s+x.port_n,0)};
  });
  const dense=["dense01","dense05"].map(k=>{
    const d=at(k),q=d.coordinate_probes;
    return {n:q.n,changed:q.changed,lexical:d.lexical.ports*d.lexical.n,lexical_error:d.lexical.mismatch};
  });
  const mixed=Object.fromEntries(Object.entries(at('mixed')).map(([k,v])=>[k,
    {initial_hex:v.initial_hex,maps_hex:v.maps_hex}]));
  const openpi=["initial","edited"].map(key=>{
    const {targets,events,event_core,subjects,event_core_f1}=at("scores").combined.events[key];
    return {key,targets,events,event_core,subjects,event_core_f1};
  });
  const stream=Object.entries(at("stream").repositories).map(([name,o])=>{
    const {files,positions,macro}=o.groups.all;
    const {single_8,hcsn,static:uniform}=macro;
    return {name,files,positions,single_8,hcsn,uniform};
  });
  const a=at('transfer').stats.arms,b=at('clone').metrics.all;
  const {items,missed,spurious,wrong,wrong_payload}=at('attention').grid;
  const {direct,hia,blind,reset}=at("bridge").totals;
  const {denominator,start,cold,pulse,threshold}=at('time');
  const bank={denominator,start,cold,pulse,threshold};
  const t=at("third");
  const next=Object.fromEntries(Object.entries(t.details).map(([key,o])=>[key,
    Object.fromEntries(["fast","coupled","guard","per_file"].map(s=>[s,o.loss[t.arms.indexOf(s)]]))]));
  return {bank,next,taps,dense,mixed,openpi,stream,fusion:{before:a.old,after:a.continuous},
          clone:{before:b.old,after:b.triplet},attention:{items,missed,spurious,wrong,wrong_payload},
          bridge:{direct,hia,blind,reset}};
}

const records=s=>s.trimEnd().split("\n").slice(1).map(l=>l.split("\t"));
const eq=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
function run(files,digest,git=null){
  const e=JSON.parse(files["frontier_heads_evidence.json"]);
  for(const [f,h] of Object.entries(e.indices))assert(digest(files[f])===h,"hash "+f);
  const all=records(files["frontier_heads.tsv"]),seg=records(files["frontier_heads_segments.tsv"]);
  const related=records(files["frontier_heads_related.tsv"]);
  const initial=Object.fromEntries(records(files["hcsn_heads.tsv"]));
  const refreshed={...initial};
  for(const [,name,old,id] of records(files["audit/shift.tsv"])){
    assert(old===initial[name],"refresh base");refreshed[name]=id;
  }
  for(const [b,old,r,h,a,k,z,m] of all){
    assert((initial[b]??"-")===old&&(refreshed[b]??"-")===r&&/hcsn/i.test(b),"lineage");
    for(const [left,right,d] of [[old,h,a],[r,h,k],[h,z,m]]){
      if(left==="-"){assert(d==="-","invented baseline");continue}
      assert((left===right)===(Number(d)===0),"head identity");
    }
  }
  const count=(i)=>new Set(all.map(row=>row[i])).size;
  const moved=(i,j)=>all.filter(row=>row[i]!=="-"&&row[i]!==row[j]).length;
  const heads={rows:all.length,names:count(0),initial:Object.keys(initial).length,
    first_distinct:count(3),second_distinct:count(6),from_initial:moved(1,6),
    from_refresh:moved(2,6),between_scans:moved(3,6),related:related.length,
    related_capped:related.filter(x=>x[6]==="1").length,
    related_with_hcsn:related.filter(x=>Number(x[7])>0).length};
  assert(eq(Object.values(heads),[265,265,264,265,265,4,3,3,55,3,8]),"snapshot counts");
  const changes=[];
  for(const [name,,base,observed,,,last] of all){
    if(base==="-"||base===last)continue;
    let at=base,total=0,added=0,modified=0,slices=0;
    const union=new Set();
    for(const [b,u,v,d,n,a,m,hash] of seg.filter(r=>r[0]===name)){
      assert(at===u&&Number(n)<300&&Number(a)+Number(m)===Number(n),"incomplete diff");
      at=v;total+=Number(d);added+=Number(a);modified+=Number(m);slices++;
      if(git){
        const list=git("diff","--name-status","--no-renames",u,v).trimEnd().split("\n").sort();
        assert(digest(list.join("\n")+"\n")===hash,"path digest "+b);
        assert(git("merge-base",u,v).trim()===u&&Number(git("rev-list","--count",u+".."+v))===Number(d),"ancestry");
        for(const l of list)union.add(l.slice(2));
      }
    }
    assert(at===last,"missing terminal segment");
    if(git){
      const net=git("diff","--name-status","--no-renames",base,last).trimEnd().split("\n");
      assert(net.length===union.size&&net.every(l=>union.has(l.slice(2))),"net changes");
    }
    changes.push({name,slices,total,added,modified});
  }
  assert(eq(changes.map(x=>[x.slices,x.total,x.added]),[[1,4,115],[9,140,1582],[7,132,1147]]),"segments");
  if(git){
    const source={};
    for(const [k,v] of Object.entries(e.sources)){
      const obj=v.ref+":"+v.path;
      assert(git("rev-parse",obj).trim()===v.blob,"source blob "+k);
      source[k]=git("show",obj);
      assert(digest(source[k])===v.sha256,"source hash "+k);
    }
    assert(eq(project(source),e.inputs),"projection");
  }
  const {mixed,bank,openpi,bridge,next,stream,taps,dense,fusion,clone,attention}=e.inputs;
  const ranks=[exact(mixed.False),exact(mixed.True)];
  assert(ranks[0].dimension===0&&ranks[0].constant_det.numerator!=="0"
    &&ranks[1].dimension===1&&ranks[1].annihilates,"rank");
  const timing=[1,2,3].map(r=>clock(bank,r));
  assert(timing[0].lanes.every(l=>l.firstFailure===null)&&timing[2].lanes[0].collisions[0]===33,"clock");
  assert(eq(bridge.hia,bridge.direct)&&bridge.hia.completed===30,"bridge");
  for(const v of Object.values(bridge)){
    assert(v.completed+v.false_claim+v.stopped===v.tasks&&v.value===v.completed-4*v.false_claim
        &&v.net_visible===v.value-4*v.wrong_exposure,"utility");
  }
  assert(openpi.every(x=>Math.abs(2*x.event_core/(x.events+x.targets)-x.event_core_f1)<1e-12),"F1");
  assert(stream.every(x=>x.single_8<x.hcsn&&x.hcsn<x.uniform),"stream");
  assert(Object.values(next).every(x=>x.per_file<x.guard&&x.guard<x.fast&&x.fast<x.coupled),"third");
  return {heads,changes,ranks,timing,taps,dense,openpi,stream,next,fusion,clone,attention,
          bridge_hia:bridge.hia,bridge_blind:bridge.blind};
}
if(typeof module!=="undefined"){
  module.exports={run,project,clock,exact,readBit};
  if(require.main===module){
    const fs=require("fs"),crypto=require("crypto"),cp=require("child_process"),path=require("path");
    const read=f=>fs.readFileSync(path.join(__dirname,f),"utf8");
    const digest=x=>crypto.createHash("sha256").update(x).digest("hex");
    const repo=process.argv[2];
    const git=repo?(...args)=>cp.execFileSync("git",["-C",repo,...args],{encoding:"utf8",maxBuffer:8000000}):null;
    const names=["frontier_heads.tsv","frontier_heads_segments.tsv","frontier_heads_related.tsv",
                 "frontier_heads_evidence.json","hcsn_heads.tsv","audit/shift.tsv"];
    const files=Object.fromEntries(names.map(n=>[n,read(n)]));
    process.stdout.write(JSON.stringify(run(files,digest,git),null,2)+"\n");
  }
}
