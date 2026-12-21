
"use strict";
(function () {
  // Pure data analysis. No model, VJP, Gram, solver, codec, filesystem or network calls.
  const HASH = (function(){
function bytes(text) { const out=[]; for (const ch of text) { const c=ch.codePointAt(0); if(c<128)out.push(c); else if(c<2048)out.push(192|(c>>>6),128|(c&63)); else if(c<65536)out.push(224|(c>>>12),128|((c>>>6)&63),128|(c&63)); else out.push(240|(c>>>18),128|((c>>>12)&63),128|((c>>>6)&63),128|(c&63)); } return out; }
const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
function sha256(text) { const msg=bytes(text),n=msg.length,bitlen=BigInt(n)*8n; msg.push(128); while(msg.length%64!==56)msg.push(0); for(let j=7;j>=0;j--)msg.push(Number((bitlen>>BigInt(8*j))&255n)); const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]; const rr=(x,n)=>(x>>>n)|(x<<(32-n)); for(let off=0;off<msg.length;off+=64){ const w=new Uint32Array(64); for(let i=0;i<16;i++)w[i]=((msg[off+4*i]<<24)|(msg[off+4*i+1]<<16)|(msg[off+4*i+2]<<8)|msg[off+4*i+3])>>>0; for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2],s0=rr(a,7)^rr(a,18)^(a>>>3),s1=rr(b,17)^rr(b,19)^(b>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;} let [a,b,c,d,e,f,g,h]=H; for(let i=0;i<64;i++){const s1=rr(e,6)^rr(e,11)^rr(e,25),ch=(e&f)^(~e&g),t1=(h+s1+ch+K[i]+w[i])>>>0,s0=rr(a,2)^rr(a,13)^rr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(s0+maj)>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;} const tmp=[a,b,c,d,e,f,g,h];for(let i=0;i<8;i++)H[i]=(H[i]+tmp[i])>>>0;} return H.map(x=>x.toString(16).padStart(8,"0")).join("");}
return {bytes,sha256};
})();
  const LAWS = ["continuous_q","fine64_q","legacy_hamilton16"];
  const MODES = ["text","image","audio","video"];
  const LABELS = ["anchor","lambda_1","lambda_1_2","lambda_1_4"];
  const CANDIDATES = LABELS.slice(1);
  const LAMBDAS = [["1","1"],["1","2"],["1","4"]];
  const TREE_NAMES = ["anchor_TREE.json","lambda_1_TREE.json","lambda_1_2_TREE.json","lambda_1_4_TREE.json"];
  const ENDPOINT_NAMES = ["ANCHOR_ENDPOINT.json","R2_FULL_ENDPOINT.json","R2_HALF_ENDPOINT.json","R2_QUARTER_ENDPOINT.json"];
  const ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8";
  const ANCHOR = "5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22";
  const ZERO={n:0n,d:1n},ONE={n:1n,d:1n};
  function canonicalJSON(value) {
    if(Array.isArray(value))return "["+value.map(canonicalJSON).join(",")+"]";
    if(value&&typeof value==="object")return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonicalJSON(value[k])).join(",")+"}";
    return JSON.stringify(value);
  }
  function runContext2Breakdown(spec, files) {
    const started = Date.now();
    const work = {checks:0, rational_products:0, rational_additions:0, rational_comparisons:0,
      rational_parses:0, bigint_products:0, gcd_steps:0, maximum_integer_bits:0,
      input_bytes:0, completed_coordinates:0};
    const completed = [];
    let inputPins = [];
    const limits = {max_wall_ms:20000,max_checks:250000,max_rational_products:50000,
      max_rational_additions:200000,max_rational_comparisons:200000,
      max_bigint_products:2000000,max_gcd_steps:20000000,max_integer_bits:32768,
      max_input_bytes:8388608,max_input_file_bytes:2097152,max_output_bytes:8388608};
    function clock() {
      if (Date.now()-started > limits.max_wall_ms) throw new Error("BUDGET: wall time");
      for (const [field, limit] of [["checks","max_checks"],["rational_products","max_rational_products"],
        ["rational_additions","max_rational_additions"],["rational_comparisons","max_rational_comparisons"],
        ["bigint_products","max_bigint_products"],["gcd_steps","max_gcd_steps"]]) {
        if(work[field]>limits[limit]) throw new Error("BUDGET: "+field);
      }
    }
    function requireTrue(ok, message) {
      work.checks += 1;
      if ((work.checks & 255)===0) clock();
      if(!ok) throw new Error("ADMISSION_OR_IDENTITY: "+message);
    }
    function magnitude(x) { return x<0n ? -x : x; }
    function bounded(x) {
      const n=magnitude(x), bits=n===0n?0:n.toString(2).length;
      work.maximum_integer_bits=Math.max(work.maximum_integer_bits,bits);
      if(bits>limits.max_integer_bits) throw new Error("BUDGET: integer bits");
      return x;
    }
    function product(x,y) { work.bigint_products+=1; return bounded(x*y); }
    function gcd(x,y) {
      x=magnitude(x);y=magnitude(y);
      while(y!==0n) { const t=x%y;x=y;y=t;work.gcd_steps+=1;if((work.gcd_steps&16383)===0)clock(); }
      return x;
    }
    function fraction(n,d) {
      bounded(n);bounded(d);
      requireTrue(d!==0n,"nonzero denominator");
      if(d<0n){n=-n;d=-d;}
      if(n===0n)return ZERO;
      const g=gcd(n,d);return {n:n/g,d:d/g};
    }
    function readPair(x,where) {
      work.rational_parses+=1;
      requireTrue(Array.isArray(x)&&x.length===2,"pair "+where);
      requireTrue(x.every(v=>typeof v==="string"&&v.length<=1024),"pair strings "+where);
      requireTrue(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1]),"integer spelling "+where);
      const f=fraction(BigInt(x[0]),BigInt(x[1]));
      requireTrue(f.n.toString()===x[0]&&f.d.toString()===x[1],"canonical pair "+where);
      return f;
    }
    function pair(f){return [f.n.toString(),f.d.toString()];}
    function add(a,b) {
      work.rational_additions+=1;
      const g=gcd(a.d,b.d), ad=a.d/g,bd=b.d/g;
      return fraction(product(a.n,bd)+product(b.n,ad),product(ad,b.d));
    }
    function negate(a){return {n:-a.n,d:a.d};}
    function subtract(a,b){return add(a,negate(b));}
    function multiply(a,b) {
      work.rational_products+=1;
      const g1=gcd(a.n,b.d),g2=gcd(b.n,a.d);
      return fraction(product(a.n/g1,b.n/g2),product(a.d/g2,b.d/g1));
    }
    function divide(a,b) {requireTrue(b.n!==0n,"nonzero rational divisor");return multiply(a,fraction(b.d,b.n));}
    function compare(a,b) {
      work.rational_comparisons+=1;
      const x=product(a.n,b.d),y=product(b.n,a.d);return x<y?-1:x>y?1:0;
    }
    function equal(a,b){return a.n===b.n&&a.d===b.d;}
    function positive(a){return a.n>0n?a:ZERO;}
    function max(a,b){return compare(a,b)>=0?a:b;}
    function sum(xs){let s=ZERO;for(const x of xs)s=add(s,x);return s;}
    function maxList(xs){let s=ZERO;for(const x of xs)s=max(s,x);return s;}
    function pairEqualsStored(f,p,where){requireTrue(equal(f,readPair(p,where)),where);}
    function jsonSame(a,b){return JSON.stringify(a)===JSON.stringify(b);}
    function coordinate(index) {
      return {law:LAWS[Math.floor(index/32)],context:Math.floor((index%32)/4),modality:index%4};
    }
    function rowId(label,index){return label+"/"+LAWS[Math.floor(index/32)]+"/c"+Math.floor((index%32)/4)+"/m"+index%4;}
    const need=requireTrue,frac=fraction,mul=multiply,div=divide,sub=subtract,cmp=compare,eq=equal,neg=negate;
    function same(x,y){return canonicalJSON(x)===canonicalJSON(y);}
    function abs(x){return x.n<0n?neg(x):x;}
    function min(x,y){return cmp(x,y)<=0?x:y;}
    function unit(x,where){need(cmp(x,ZERO)>=0&&cmp(x,ONE)<=0,"unit "+where);}
    function exact(x,p,where){need(eq(x,readPair(p,where)),where);}
    Object.assign(work,{raw_F32_words:0,policy_nodes:0,physical_leaf_tables:0,
      leaf_contribution_rows:0,pair_remainder_gaps:0,candidate_node_comparisons:0});
    function rawF32(hex,where){
      need(typeof hex==="string"&&/^[0-9a-f]{8}$/.test(hex),"F32 hex "+where);
      const b=[];for(let i=0;i<4;i++)b.push(parseInt(hex.slice(2*i,2*i+2),16));
      const bits=(b[0]|(b[1]<<8)|(b[2]<<16)|(b[3]<<24))>>>0;
      const exponent=(bits>>>23)&255,mantissa=bits&0x7fffff;
      need((bits>>>31)===0&&exponent!==255&&(exponent!==0||mantissa!==0),"positive finite F32 "+where);
      const m=BigInt(exponent===0?mantissa:mantissa+0x800000),e=exponent===0?-149:exponent-150;
      work.raw_F32_words++;
      return e>=0?frac(m<<BigInt(e),1n):frac(m,1n<<BigInt(-e));
    }
    function hamilton(p,N){
      const quota=p.map(x=>mul(frac(N,1n),x));
      const floors=quota.map(x=>x.n/x.d),rem=quota.map((x,i)=>sub(x,frac(floors[i],1n)));
      let left=N;for(const k of floors)left-=k;
      need(left>=0n&&left<=4n,"five-action Hamilton remainder");
      const order=[0,1,2,3,4].sort((i,j)=>{const c=cmp(rem[i],rem[j]);return c===0?i-j:-c;});
      const winners=order.slice(0,Number(left)),weights=floors.slice();
      for(const i of winners)weights[i]+=1n;
      need(weights.reduce((a,b)=>a+b,0n)===N,"Hamilton total");
      return {quota,floors,rem,left:Number(left),order,winners,weights};
    }
    function nodeRecord(node,label,index){
      work.policy_nodes++;
      need(same(node.legal_actions,[0,1,2,3,4]),"fixed five legal actions");
      need(typeof node.policy_f32_hex==="string"&&node.policy_f32_hex.length===40,"five policy words");
      const raw=Array.from({length:5},(_,i)=>rawF32(node.policy_f32_hex.slice(8*i,8*i+8),label+"/"+index+"/"+i));
      const total=sum(raw),p=raw.map(x=>div(x,total));
      need(eq(sum(p),ONE)&&p.every(x=>x.n>0n),"exact normalized original policy");
      need(node.normalized_represented_probabilities.length===5,"five saved normalized probabilities");
      p.forEach((x,i)=>exact(x,node.normalized_represented_probabilities[i],"saved normalized p"));
      const h=hamilton(p,11n),fine=hamilton(p,1n<<60n);
      const counts=h.weights.map(x=>Number(1n+x));
      need(same(counts,node.integer_counts)&&counts.reduce((a,b)=>a+b,0)===16,"original Hamilton counts");
      const continuous=p.map(x=>div(add(ONE,mul(frac(11n,1n),x)),frac(16n,1n)));
      const legacy=counts.map(x=>frac(BigInt(x),16n));
      const finer=fine.weights.map(x=>frac((1n<<60n)+11n*x,1n<<64n));
      for(const q of [continuous,finer,legacy])need(eq(sum(q),ONE)&&q.every(x=>cmp(x,frac(1n,16n))>=0),"normalized floor law");

      const gaps=[];
      for(let i=0;i<5;i++)for(let j=i+1;j<5;j++){
        const gap=sub(h.rem[i],h.rem[j]);work.pair_remainder_gaps++;
        gaps.push({i,j,remainder_difference:pair(gap),exact_tie:gap.n===0n});
      }
      const losers=[0,1,2,3,4].filter(i=>!h.winners.includes(i));
      const boundary=[];
      let radius=ONE;
      for(let i=0;i<5;i++){
        radius=min(radius,p[i]);
        radius=min(radius,div(h.rem[i],frac(11n,1n)));
        radius=min(radius,div(sub(ONE,h.rem[i]),frac(11n,1n)));
      }
      for(const i of h.winners)for(const j of losers){
        const gap=sub(h.rem[i],h.rem[j]),strict=i>j;
        need(strict?gap.n>0n:gap.n>=0n,"Hamilton winner/loser tie rule");
        boundary.push({winner:i,loser:j,gap:pair(gap),strict,exact_tie:gap.n===0n});
        radius=min(radius,div(gap,frac(22n,1n)));
      }
      const laws={continuous_q:continuous,fine64_q:finer,legacy_hamilton16:legacy};
      const publicRecord={label,node:index,public_history_sha256:node.public_history_sha256,
        policy_f32_hex:node.policy_f32_hex,raw_F32_values:raw.map(pair),raw_sum:pair(total),
        normalized_probabilities:p.map(pair),remaining_refines:node.remaining_refines,
        quota_N:11,quotas:h.quota.map(pair),floors:h.floors.map(String),
        remainders:h.rem.map(pair),leftover:h.left,descending_remainder_order:h.order,
        winners:h.winners,integer_counts:counts,
        lower_floor_slacks:h.rem.map(pair),upper_floor_slacks:h.rem.map(x=>pair(sub(ONE,x))),
        all_ten_remainder_differences:gaps,winner_loser_boundaries:boundary,
        normalized_probability_open_Linf_radius:pair(radius),
        radius_scope:"Sufficient open neighborhood in normalized five-action p, preserving these floors and winners; not a theta radius or a necessary condition.",
        actual_laws:Object.fromEntries(LAWS.map(law=>[law,laws[law].map(pair)])),
        fine64_quota_N:(1n<<60n).toString(),fine64_weights:fine.weights.map(String),
        fine64_remainder_order:fine.order};
      return {p,h,counts,radius,laws,publicRecord};
    }
    function leafMass(nodes,law){
      const rows=nodes.map(n=>n.laws[law]),out=[rows[0][4]];
      for(let b=0;b<8;b++){
        const reach=div(rows[0][Math.floor(b/2)],frac(2n,1n));
        out.push(mul(reach,rows[b+1][4]));
        for(let j=0;j<4;j++){
          const p=div(mul(reach,rows[b+1][j]),frac(2n,1n));out.push(p,p);
        }
      }
      need(out.length===73&&out.every(x=>x.n>0n)&&eq(sum(out),ONE),"73 positive physical probabilities");
      work.physical_leaf_tables++;return out;
    }
    function treeRecord(tree,label,checkpoint){
      need(tree.schema==="neural-media-actual-tree-text-initial-memory-v1","TREE schema");
      need(tree.video_id==="P14_03"&&tree.checkpoint_sha256===checkpoint,"TREE context/checkpoint");
      need(tree.head_argument_is_before_innovation===true,"saved head argument convention");
      need(same(tree.requested_modalities,[true,true,true,true])&&same(tree.root_legal_actions,[0,1,2,3,4]),"TREE requested modalities/actions");
      need(tree.policy_nodes.length===9&&tree.payloads.length===76&&tree.leaves.length===73&&tree.first_branches.length===8,"TREE fixed physical sizes");
      need(tree.actual_head_outputs===76&&tree.actual_byte_decodes===76&&tree.policy_calls===9&&tree.leaf_scores===73&&tree.rng_calls===0,"saved original work counters");
      need(tree.payloads_fully_saved===true&&tree.all_canonical_paths_constructed===true,"saved complete TREE");
      const nodes=tree.policy_nodes.map((n,i)=>nodeRecord(n,label,i));
      const aliasMap=new Map();
      for(let i=0;i<9;i++){
        const key=tree.policy_nodes[i].public_history_sha256;
        need(typeof key==="string"&&/^[0-9a-f]{64}$/.test(key),"policy public key");
        if(aliasMap.has(key)){
          const first=aliasMap.get(key)[0];
          need(tree.policy_nodes[first].policy_f32_hex===tree.policy_nodes[i].policy_f32_hex,"same checkpoint public alias has same raw policy");
          aliasMap.get(key).push(i);
        }else aliasMap.set(key,[i]);
      }
      const payloadQuality=tree.payloads.map((p,i)=>{
        need(MODES.includes(p.mode)&&Number.isSafeInteger(p.bytes)&&p.bytes>=0&&/^[0-9a-f]{64}$/.test(p.sha256),"payload metadata "+i);
        const q=readPair(p.quality,label+"/payload/"+i);unit(q,"payload quality");return q;
      });
      const qualities=[],paths=[];
      for(let i=0;i<73;i++){
        const leaf=tree.leaves[i];
        need(Array.isArray(leaf.payload_ids)&&leaf.payload_ids.length===4,"four payload ids");
        const q=leaf.payload_ids.map((id,m)=>{
          need(Number.isInteger(id)&&id>=0&&id<76&&tree.payloads[id].mode===MODES[m],"payload modality index");
          return payloadQuality[id];
        });
        let expectedPath,depth;
        if(i===0){expectedPath=["STOP"];depth=0;}
        else{
          const branch=Math.floor((i-1)/9),position=(i-1)%9,first=Math.floor(branch/2),innovation=branch%2===0?-1:1;
          if(position===0){expectedPath=[first,innovation,"STOP"];depth=1;}
          else{const second=Math.floor((position-1)/2),innovation2=(position-1)%2===0?-1:1;expectedPath=[first,innovation,second,innovation2];depth=2;}
        }
        need(same(leaf.path,expectedPath)&&leaf.depth===depth,"physical path order");
        qualities.push(q);paths.push(expectedPath);
      }
      for(let b=0;b<8;b++){
        const branch=tree.first_branches[b],stop=1+9*b;
        need(branch.first_action===Math.floor(b/2)&&branch.stop_leaf===stop,"first-branch physical indexing");
        need(same(branch.legal_actions,[0,1,2,3,4]),"first branch actions");
        need(same(branch.refine_leaves,Array.from({length:4},(_,j)=>[stop+1+2*j,stop+2+2*j])),"second-branch physical indexing");
        need(branch.public_key===tree.policy_nodes[b+1].public_history_sha256,"branch policy public key");
      }
      const masses=Object.fromEntries(LAWS.map(law=>[law,leafMass(nodes,law)]));
      for(let i=0;i<73;i++){
        need(Number.isSafeInteger(tree.leaves[i].count)&&tree.leaves[i].count>=0,"saved legacy leaf integer");
        need(eq(masses.legacy_hamilton16[i],frac(BigInt(tree.leaves[i].count),1024n)),"saved legacy leaf count");
      }
      const publicRecord={label,checkpoint,video_id:tree.video_id,inputs_sha256:tree.inputs_sha256,targets_sha256:tree.targets_sha256,
        policy_alias_groups_within_this_context:Array.from(aliasMap.values()),
        payloads:tree.payloads.map((p,i)=>({id:i,mode:p.mode,bytes:p.bytes,sha256:p.sha256,
          quality:pair(payloadQuality[i]),decoded_valid:p.decoded_valid,decode_status:p.decode_status,
          structural_complete:p.structural_complete})),
        leaves:tree.leaves.map((leaf,i)=>({leaf:i,path:paths[i],payload_ids:leaf.payload_ids,
          quality_by_modality:qualities[i].map(pair),structural_complete:leaf.structural_complete,
          terminal_status:leaf.terminal_status})),
        probabilities:Object.fromEntries(LAWS.map(law=>[law,masses[law].map(pair)]))};
      return {tree,nodes,qualities,masses,publicRecord};
    }

    function cellComparison(before,after,label,node){
      work.candidate_node_comparisons++;
      const lower=[],upper=[],winnerLoser=[],reasons=[];
      let floorPass=true,pairPass=true,delta=ZERO;
      for(let i=0;i<5;i++){
        const q=mul(frac(11n,1n),after.p[i]);
        const lo=sub(q,frac(before.h.floors[i],1n)),hi=sub(frac(before.h.floors[i]+1n,1n),q);
        lower.push(pair(lo));upper.push(pair(hi));
        if(lo.n<0n){floorPass=false;reasons.push("lower_floor_"+i);}
        if(hi.n<=0n){floorPass=false;reasons.push("upper_floor_"+i);}
        delta=max(delta,abs(sub(after.p[i],before.p[i])));
      }
      const losers=[0,1,2,3,4].filter(j=>!before.h.winners.includes(j));
      for(const i of before.h.winners)for(const j of losers){
        const slack=sub(mul(frac(11n,1n),sub(after.p[i],after.p[j])),frac(before.h.floors[i]-before.h.floors[j],1n));
        const strict=i>j,pass=strict?slack.n>0n:slack.n>=0n;
        winnerLoser.push({winner:i,loser:j,slack:pair(slack),strict,pass});
        if(!pass){pairPass=false;reasons.push("winner_loser_"+i+"_"+j);}
      }
      const fixedCell=floorPass&&pairPass,countsSame=same(before.counts,after.counts);
      const within=cmp(delta,before.radius)<0;
      if(fixedCell)need(countsSame,"fixed floor/winner cell implies unchanged counts");
      if(within)need(fixedCell,"open normalized-p radius sufficiency");
      return {label,node,anchor_floors:before.h.floors.map(String),anchor_winners:before.h.winners,
        lower_floor_slacks_at_candidate:lower,upper_floor_slacks_at_candidate:upper,
        anchor_winner_loser_slacks_at_candidate:winnerLoser,anchor_fixed_floor_and_winner_cell:fixedCell,
        violated_conditions:reasons,anchor_counts:before.counts,candidate_counts:after.counts,
        counts_unchanged:countsSame,normalized_probability_delta_Linf:pair(delta),
        anchor_open_Linf_radius:pair(before.radius),strictly_inside_certified_radius:within,
        same_cell_is_not_inferred_from_same_counts:true,
        this_is_an_endpoint_p_test_not_a_theta_segment_certificate:true};
    }
    function routeDelta(before,after,law,label){
      const p0=before.masses[law],p1=after.masses[law],n0=before.nodes,n1=after.nodes;
      const out=[],channelMasses=Array.from({length:9},()=>ZERO);
      for(let leaf=0;leaf<73;leaf++){
        let rootPart,childPart=ZERO,childNode=null;
        if(leaf===0)rootPart=sub(n1[0].laws[law][4],n0[0].laws[law][4]);
        else{
          const branch=Math.floor((leaf-1)/9),position=(leaf-1)%9,rootAction=Math.floor(branch/2);
          childNode=branch+1;
          const childAction=position===0?4:Math.floor((position-1)/2);
          const chance=frac(1n,position===0?2n:4n);
          const r0=n0[0].laws[law][rootAction],r1=n1[0].laws[law][rootAction];
          const c0=n0[childNode].laws[law][childAction],c1=n1[childNode].laws[law][childAction];
          rootPart=mul(mul(sub(r1,r0),c1),chance);
          childPart=mul(mul(r0,sub(c1,c0)),chance);
        }
        const dp=sub(p1[leaf],p0[leaf]);
        need(eq(add(rootPart,childPart),dp),"root/child probability telescoping");
        channelMasses[0]=add(channelMasses[0],rootPart);
        if(childNode!==null)channelMasses[childNode]=add(channelMasses[childNode],childPart);
        out.push({dp,rootPart,childPart,childNode});
      }
      for(const x of channelMasses)need(x.n===0n,"each policy-node probability channel conserves mass");
      const tv=div(sum(out.map(x=>abs(x.dp))),frac(2n,1n));unit(tv,"leaf TV");
      return {label,law,rows:out,tv,publicRecord:{label,law,total_variation:pair(tv),
        channel_mass_sums:channelMasses.map(pair),
        convention:"Delta(root*child)=Delta(root)*new_child+old_root*Delta(child); root term contains root/child cross term.",
        leaves:out.map((x,i)=>({leaf:i,delta_probability:pair(x.dp),root_probability_channel:pair(x.rootPart),
          child_probability_channel:pair(x.childPart),child_node:x.childNode}))}};
    }
    function selectedQuality(endpoint,law,modality){
      const index=LAWS.indexOf(law)*32+2*4+modality,row=endpoint.quality.rows[index];
      need(row&&row.context===2&&row.law===law&&row.modality===modality&&row.available===true,"selected exact quality row");
      const q=readPair(row.quality,"saved quality"),k=readPair(row.kappa,"saved kappa"),q0=readPair(row.q0,"original theta0 quality");
      unit(q,"saved Q");unit(k,"saved kappa");unit(q0,"saved original Q0");
      exact(sub(q,k),row.kappa_margin,"saved kappa margin");
      exact(positive(sub(k,q)),row.deficit,"saved deficit");
      exact(k,row.target,"original kappa target");
      need(row.original_kappa_pass===(cmp(q,k)>=0),"saved original kappa pass");
      return {index,row,q,k,q0};
    }

    const partial={nodes:[],cell_comparisons:[],completed_coordinate_summaries:[]};
    try{
      need(spec.schema==="roundcontext-r2-context2-breakdown-input-v1","fixed INPUT schema");
      need(spec.context===2&&spec.video_id==="P14_03"&&spec.anchor_checkpoint===ANCHOR&&spec.original_checkpoint===ORIGIN,"fixed identity context");
      need(same(spec.laws,LAWS)&&same(spec.labels,LABELS)&&same(spec.lambdas,LAMBDAS),"fixed diagnostic menu");
      const expectedNames=[...TREE_NAMES,"EXTRACTION_RESULT.json","EXTRACTION_MANIFEST.json","ROOT_EXTRACTION_ACCEPTANCE.json",
        "R2_MODEL.json",...ENDPOINT_NAMES,"ROOT_R2_ACCEPTANCE.json"];
      need(Array.isArray(spec.files)&&spec.files.length===13,"thirteen explicit inputs");
      need(same(spec.files.map(x=>x.file).sort(),expectedNames.slice().sort()),"no missing or additional input pins");
      need(files&&typeof files==="object"&&!Array.isArray(files)&&same(Object.keys(files).sort(),expectedNames.slice().sort()),"only fixed raw JSON inputs");
      const parsed={},pinMap={};
      for(const pin of spec.files){
        need(typeof pin.git_blob==="string"&&/^[0-9a-f]{40}$/.test(pin.git_blob)&&/^[0-9a-f]{64}$/.test(pin.sha256),"input immutable identity");
        const raw=files[pin.file];need(typeof raw==="string","raw UTF8 input string");
        const size=HASH.bytes(raw).length;
        need(size===pin.bytes&&size<=limits.max_input_file_bytes,"complete input byte count");
        need(HASH.sha256(raw)===pin.sha256,"complete input SHA256");
        work.input_bytes+=size;need(work.input_bytes<=limits.max_input_bytes,"aggregate input cap");
        pinMap[pin.file]=pin;inputPins.push(pin);parsed[pin.file]=JSON.parse(raw);clock();
      }
      const extracted=parsed["EXTRACTION_RESULT.json"],extractManifest=parsed["EXTRACTION_MANIFEST.json"];
      const rootExtract=parsed["ROOT_EXTRACTION_ACCEPTANCE.json"],rootR2=parsed["ROOT_R2_ACCEPTANCE.json"];
      need(extracted.schema==="roundcontext-r2-focus-tree-extraction.v1"&&extracted.normal===true&&extracted.status==="COMPLETE_BYTE_ONLY_EXTRACTION","normal original extraction");
      need(extracted.source.git_blob==="298dcb8aafc6bb6db76d24fcc127d13215639767"&&extracted.input_sha256==="eb02b086b5eb57bbd6f547d1957b597991b4cdce50bf3daa4abee78264e431f4","fixed extraction source/input");
      need(extracted.counts.tree_members_copied===4&&extracted.counts.archive_bytes===4414829&&extracted.counts.read_calls===6&&extracted.counts.read_bytes===4436623,"fixed original extraction work");
      need(extractManifest.schema==="roundcontext-r2-focus-tree-extraction.v1.manifest"&&extractManifest.normal===true&&extractManifest.files.length===5,"complete extraction manifest");
      need(rootExtract.schema==="ROOT-existing-context2-TREE-reception.v1"&&rootExtract.normal===true,"ROOT extraction reception");
      need(rootExtract.source===extracted.source.git_blob&&rootExtract.result===pinMap["EXTRACTION_RESULT.json"].sha256&&rootExtract.manifest===pinMap["EXTRACTION_MANIFEST.json"].sha256,"ROOT extraction complete identity");
      need(rootExtract.new_model_codec_probability_quality_calls===0&&rootExtract.original_failures_preserved===true,"byte-only extraction scope");
      need(rootR2.schema==="ROOT-RoundContext-round2-complete-negative-reception.v1"&&rootR2.status==="COMPLETE_COLD_AND_ROOT_ARITHMETIC_ALL_R2_CANDIDATES_REJECTED","ROOT R2 normal negative reception");
      need(rootR2.root_arithmetic.normal===true&&rootR2.root_arithmetic.quality_rows_checked===384&&rootR2.root_arithmetic.all_r2_candidates_rejected===true,"original completed row arithmetic");
      need(rootR2.retained_checkpoint===ANCHOR&&rootR2.thetaF===null&&rootR2.objective_arms_started===0,"unchanged retained partial status");
      need(rootR2.cold.all_three_complete===true&&rootR2.cold.complete_archives===24&&rootR2.cold.all_complete_archive_bytes_equal===true&&rootR2.cold.full_assessment_endpoint_decision_bytes_equal===true,"completed original cold reception");
      const endpoints=ENDPOINT_NAMES.map(n=>parsed[n]),trees=[];
      const checkpoints=[ANCHOR,"9c66a293b2997b84596f0d8d35bbeaf79f0ec39363cd63e9bcc500bbd5617799",
        "22e1b722bad1ee5cd43059576246ebd0b799bdc29c1d76701eb65890ae75f521","2e3e68c34fcec5ce72dd3e0da6ecee24ef37a3d357d9039e813750025cb8a477"];
      for(let k=0;k<4;k++){
        const name=TREE_NAMES[k],pin=pinMap[name],out=extracted.outputs[k],ep=endpoints[k];
        need(out.label===LABELS[k]&&out.context===2&&out.checkpoint===checkpoints[k],"extracted label/context/checkpoint");
        need(out.output.name===name&&out.output.bytes===pin.bytes&&out.output.sha256===pin.sha256,"exact TREE extraction output");
        need(out.original_member==="TREE.json"&&out.payloads===76&&out.physical_leaves===73&&out.policy_nodes===9&&out.decoded_media_calls===0&&out.probability_quality_arithmetic_calls===0,"byte-only TREE scope");
        const mf=extractManifest.files.find(x=>x.name===name),rf=rootExtract.all_tree_bytes_normal_Git.find(x=>x.name===name);
        need(mf&&rf&&mf.bytes===pin.bytes&&mf.sha256===pin.sha256&&rf.bytes===pin.bytes&&rf.sha256===pin.sha256&&rf.git_blob===pin.git_blob,"TREE manifest and full ROOT reception");
        need(ep.checkpoint.sha256===checkpoints[k]&&ep.checkpoint.bytes===3308492,"saved endpoint checkpoint");
        need(ep.quality.rows.length===96&&ep.quality.target_is_original_kappa_not_max_with_baseline===true,"unchanged exact 96 original kappa rows");
        need(ep.archives[2].bytes===out.archive.bytes&&ep.archives[2].sha256===out.archive.sha256&&ep.archives[2].name===out.archive.manifest_name,"TREE ZIP identity from complete endpoint");
        if(k>0){
          const orig=rootR2.root_received_full_endpoints.find(x=>x.name==="endpoints/"+LABELS[k]+".json");
          need(orig&&orig.full_received===true&&orig.sha256===pinMap[ENDPOINT_NAMES[k]].sha256&&orig.bytes===pinMap[ENDPOINT_NAMES[k]].bytes,"ROOT full endpoint identity");
        }
        const tr=treeRecord(parsed[name],LABELS[k],checkpoints[k]);
        if(k>0)need(same(tr.tree.inputs_sha256,trees[0].tree.inputs_sha256)&&same(tr.tree.targets_sha256,trees[0].tree.targets_sha256),"fixed same context input/target bytes");
        const cs=ep.structure.contexts[2];
        need(cs.context===2&&cs.video_id==="P14_03"&&cs.all9_actual_Hamilton16_counts.length===9&&cs.all9_actual_fine64.length===9,"endpoint context structure");
        for(let node=0;node<9;node++){
          need(same(tr.nodes[node].counts,cs.all9_actual_Hamilton16_counts[node]),"endpoint saved Hamilton node counts");
          const f=cs.all9_actual_fine64[node];
          need(f.denominator===(1n<<64n).toString()&&same(f.latent_weights,tr.nodes[node].publicRecord.fine64_weights),"endpoint saved fine64 weights");
          need(Array.isArray(f.action_numerators)&&f.action_numerators.length===5,"five fine64 numerators");
          for(let action=0;action<5;action++){
            need(typeof f.action_numerators[action]==="string"&&/^[0-9]+$/.test(f.action_numerators[action]),"fine64 integer numerator");
            need(eq(tr.nodes[node].laws.fine64_q[action],frac(BigInt(f.action_numerators[action]),1n<<64n)),"endpoint fine64 action probability");
          }
        }
        trees.push(tr);partial.nodes.push(...tr.nodes.map(x=>x.publicRecord));
      }
      const resultMF=extractManifest.files.find(x=>x.name==="RESULT.json");
      need(resultMF&&resultMF.sha256===pinMap["EXTRACTION_RESULT.json"].sha256&&resultMF.bytes===pinMap["EXTRACTION_RESULT.json"].bytes,"extraction RESULT manifest identity");
      const model=parsed["R2_MODEL.json"];
      need(model.schema==="current-anchored-parent-exact-primal-recheck.v1"&&model.quality_changes_exact.length===96&&model.signed_deficits_exact.length===96,"saved original-unit 96-row model");
      const routes=[];
      for(let c=0;c<3;c++){
        for(let node=0;node<9;node++)partial.cell_comparisons.push(cellComparison(trees[0].nodes[node],trees[c+1].nodes[node],CANDIDATES[c],node));
        routes.push(Object.fromEntries(LAWS.map(law=>[law,routeDelta(trees[0],trees[c+1],law,CANDIDATES[c])])));
      }

      for(let c=0;c<3;c++)for(let lawIndex=0;lawIndex<3;lawIndex++)for(let modality=0;modality<4;modality++){
        const label=CANDIDATES[c],law=LAWS[lawIndex],lambda=readPair(LAMBDAS[c],"fixed lambda");
        const oldRow=selectedQuality(endpoints[0],law,modality),newRow=selectedQuality(endpoints[c+1],law,modality);
        need(eq(oldRow.k,newRow.k)&&eq(oldRow.q0,newRow.q0),"unchanged original threshold and theta0 comparison");
        const index=oldRow.index,a=readPair(model.quality_changes_exact[index],"saved Ac"),
          b=readPair(model.signed_deficits_exact[index],"saved signed deficit");
        need(eq(b,sub(oldRow.k,oldRow.q)),"saved model b equals original kappa minus actual current anchor");
        const p0=trees[0].masses[law],p1=trees[c+1].masses[law],rd=routes[c][law];
        let Q0=ZERO,Q1=ZERO,media=ZERO,mediaOld=ZERO,cross=ZERO,routing=ZERO,deltaLeaves=ZERO;
        let qmin=ONE,qmax=ZERO;
        const routeByNode=Array.from({length:9},()=>ZERO),leafRows=[];
        for(let leaf=0;leaf<73;leaf++){
          const q0=trees[0].qualities[leaf][modality],q1=trees[c+1].qualities[leaf][modality],
            dq=sub(q1,q0),d=rd.rows[leaf];
          const oldValue=mul(p0[leaf],q0),newValue=mul(p1[leaf],q1),left=sub(newValue,oldValue);
          const m=mul(p1[leaf],dq),m0=mul(p0[leaf],dq),cx=mul(d.dp,dq),p=mul(d.dp,q0);
          const pr=mul(d.rootPart,q0),pc=mul(d.childPart,q0);
          need(eq(left,add(m,p))&&eq(m,add(m0,cx))&&eq(p,add(pr,pc)),"per-leaf content/routing/cross identities");
          Q0=add(Q0,oldValue);Q1=add(Q1,newValue);deltaLeaves=add(deltaLeaves,left);
          media=add(media,m);mediaOld=add(mediaOld,m0);cross=add(cross,cx);routing=add(routing,p);
          routeByNode[0]=add(routeByNode[0],pr);
          if(d.childNode!==null)routeByNode[d.childNode]=add(routeByNode[d.childNode],pc);
          qmin=min(qmin,q0);qmax=max(qmax,q0);
          leafRows.push({leaf,media:pair(m),routing:pair(p),media_at_old_probability:pair(m0),
            cross_term_allocated_to_media:pair(cx),routing_root:pair(pr),routing_child:pair(pc),child_node:d.childNode});
          work.leaf_contribution_rows++;
        }
        need(eq(Q0,oldRow.q)&&eq(Q1,newRow.q),"all physical leaves independently recover saved actual quality");
        const delta=sub(Q1,Q0);
        need(eq(delta,add(media,routing))&&eq(delta,deltaLeaves)&&eq(media,add(mediaOld,cross))&&eq(sum(routeByNode),routing),"complete coordinate conservation");
        const comparison=endpoints[c+1].comparison_to_current_anchor.laws[law].quality[2*4+modality];
        need(comparison.context===2&&comparison.modality===modality,"original endpoint comparison coordinate");
        exact(delta,comparison.difference,"original endpoint comparison difference");
        const tvBound=mul(sub(qmax,qmin),rd.tv);
        need(cmp(abs(routing),tvBound)<=0,"sharp range-times-TV bound on routing");
        const predicted=mul(lambda,a),proposal=sub(predicted,b),residual=sub(delta,predicted),
          margin=sub(Q1,oldRow.k),empiricalReserve=positive(neg(residual)),
          proposalReserve=sub(proposal,empiricalReserve),coverage=add(residual,empiricalReserve);
        need(eq(margin,add(proposal,residual))&&eq(margin,add(proposalReserve,coverage))&&coverage.n>=0n,"signed proposal/remainder/coverage identity");
        const modelPass=proposal.n>=0n,actualPass=margin.n>=0n;
        const classification=actualPass?(modelPass?"ACTUAL_PASS_MODEL_PASS":"ACTUAL_PASS_MODEL_SHORT"):
          (modelPass?"ACTUAL_FAIL_MODEL_PASS":"ACTUAL_FAIL_MODEL_SHORT");
        const id=label+"/"+law+"/context2/modality"+modality;
        const row={id,label,lambda:pair(lambda),law,context:2,video_id:"P14_03",modality,modality_name:MODES[modality],
          model_index:index,anchor_quality:pair(Q0),candidate_quality:pair(Q1),kappa:pair(oldRow.k),
          delta_quality:pair(delta),media:pair(media),routing:pair(routing),media_at_old_probability:pair(mediaOld),
          cross_term_allocated_to_media:pair(cross),old_media_new_route_quality:pair(add(Q0,routing)),
          new_media_old_route_quality:pair(add(Q0,mediaOld)),routing_by_policy_node:routeByNode.map(pair),
          total_variation:pair(rd.tv),anchor_leaf_quality_min:pair(qmin),anchor_leaf_quality_max:pair(qmax),
          routing_absolute_bound:pair(tvBound),saved_full_step_linear_change:pair(a),signed_deficit:pair(b),
          scaled_linear_change:pair(predicted),proposal_slack:pair(proposal),residual:pair(residual),
          actual_margin:pair(margin),actual_deficit:pair(positive(neg(margin))),classification,
          posthoc_negative_residual_reserve:pair(empiricalReserve),posthoc_reserved_proposal_slack:pair(proposalReserve),
          posthoc_coverage_slack:pair(coverage),posthoc_reserve_is_not_a_future_bound:true,
          exact_leaf_contributions:leafRows};
        completed.push(row);work.completed_coordinates++;
        partial.completed_coordinate_summaries.push({id,classification,media:pair(media),routing:pair(routing),residual:pair(residual),actual_margin:pair(margin)});
        clock();
      }
      const groupDefs=[];
      for(const label of CANDIDATES){
        groupDefs.push({id:label+"/all_laws_all_modalities",rows:completed.filter(x=>x.label===label)});
        for(const law of LAWS)groupDefs.push({id:label+"/"+law+"/all_modalities",rows:completed.filter(x=>x.label===label&&x.law===law)});
      }
      const groups=groupDefs.map(g=>{
        const aggregate={id:g.id,coordinates:g.rows.length,actual_failures:g.rows.filter(x=>x.classification.startsWith("ACTUAL_FAIL")).map(x=>x.id)};
        for(const field of ["delta_quality","media","routing","media_at_old_probability","cross_term_allocated_to_media","residual"])
          aggregate[field+"_sum"]=pair(sum(g.rows.map(x=>readPair(x[field],"exact group sum"))));
        return aggregate;
      });
      need(work.raw_F32_words===180&&work.policy_nodes===36&&work.physical_leaf_tables===12&&work.leaf_contribution_rows===2628&&work.pair_remainder_gaps===360&&work.candidate_node_comparisons===27&&work.completed_coordinates===36&&groups.length===12,"complete fixed menu");
      clock();
      const result={schema:"roundcontext-r2-context2-content-routing-and-cells.v1",normal:true,status:"COMPLETE_FIXED_EXISTING_DATA_DIAGNOSTIC",
        input_pins:inputPins,source_identity:spec.source,context:2,video_id:"P14_03",
        original_checkpoint:ORIGIN,retained_checkpoint:ANCHOR,thetaF:null,
        original_R2_all_candidates_rejected:true,new_candidate_selection_performed:false,
        counts:work,limits,wall_ms:Date.now()-started,
        original_media_quality_scope:"Exact saved decoded quality fractions, source-received TREE bytes; this program does not decode or re-evaluate media.",
        decomposition_convention:"Delta Q=M+P; M=sum p_new*(q_new-q_old) contains cross term sum Delta p*Delta q; P=sum Delta p*q_old.",
        node_routing_convention:"Delta(root*child)=Delta(root)*new_child+old_root*Delta(child); root node receives the route cross term.",
        physical_leaf_inputs:trees.map(x=>x.publicRecord),nodes:partial.nodes,
        candidate_node_cell_checks:partial.cell_comparisons,probability_channel_decompositions:routes.flatMap(r=>LAWS.map(law=>r[law].publicRecord)),
        coordinates:completed,groups,negative_coordinates:completed.filter(x=>x.classification.startsWith("ACTUAL_FAIL")).map(x=>x.id),
        interpretations_not_claimed:["unique causal explanation","theta-space certified radius","every positive theta step crosses a cell","empirical remainder as future bound",
          "public partition unchanged implies Hamilton counts unchanged","new derivative/VJP/Gram/LP/codec validation","new feasible thetaF"]};
      work.checks++; // The following complete-output cap check is counted before serialization.
      const output=JSON.stringify(result,null,2)+"\n";
      if(HASH.bytes(output).length>limits.max_output_bytes)throw new Error("BUDGET: full exact output cap");
      clock();
      return {result,output};
    }catch(error){
      const failure={schema:"roundcontext-r2-context2-content-routing-and-cells.v1",normal:false,status:"INCOMPLETE_FIXED_DIAGNOSTIC",
        error:String(error&&error.stack||error),input_pins:inputPins,counts:work,limits,wall_ms:Date.now()-started,
        completed_coordinate_summaries:partial.completed_coordinate_summaries,
        completed_policy_nodes:partial.nodes.length,completed_cell_comparisons:partial.cell_comparisons.length,
        original_R2_all_candidates_rejected:true,retained_checkpoint:ANCHOR,thetaF:null,
        new_model_codec_solver_calls:0,complete_result_claimed:false};
      return {result:failure,output:JSON.stringify(failure,null,2)+"\n"};
    }
  }
  return runContext2Breakdown;
})()
