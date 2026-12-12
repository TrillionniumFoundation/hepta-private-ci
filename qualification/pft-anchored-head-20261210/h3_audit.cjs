/* Offline inverse audit on the retained native H3 data. BigInt exact dyadics.
 * Usage: node h3_audit.cjs /path/to/experiments/native70m_h3_history_20261208/inputs
 * Inputs are read only. No model loads, optimizer calls or gradient updates.
 */
"use strict";
function h3Audit(tree,protocol,original) {
    const need=(ok,s)=>{if(!ok)throw Error(s);};
    const range=n=>Array.from({length:n},(_,i)=>i);
    const sum=xs=>xs.reduce((s,x)=>s+x,0n);
    const magnitude=x=>x>=0n?x:-x;
    const scale=1n<<80n;
    const hex=h=>{
        const m=/^0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?[0-9]+)$/.exec(h);
        need(m,"hex");
        const shift=80+Number(m[3])-4*m[2].length;
        need(shift>=0,"loss lattice");
        return BigInt("0x"+m[1]+m[2])<<BigInt(shift);
    };
    function lattice(s) {
        const [n,d=1n]=s.split("/").map(BigInt);
        need(n*scale%d===0n,"ratio grid");
        return n*scale/d;
    }
    function gcd(a,b){while(b){const t=a%b;a=b;b=t;}return magnitude(a);}
    function number(x,d=scale) {
        const k=gcd(x,d);
        return {ratio:String(x/k)+"/"+String(d/k),value:Number(x)/Number(d)};
    }
    const sorted=a=>a.slice().sort((x,y)=>x<y?-1:x===y?0:1);
    function resolution(a) {
        const v=sorted(a), n=v.length;
        const gaps=v.slice(1).map((x,i)=>x-v[i]);
        const min=sorted(gaps)[0];
        const q={};
        for(const b of [4,8,10,12,14,16,20,24,32,40,52]) {
            const d=scale>>BigInt(b);
            const bins=new Map();
            for(const x of a) {
                const y=(x+d/2n)/d;
                bins.set(y,1+(bins.get(y)||0));
            }
            q[b]=[bins.size,Math.max(...bins.values())];
        }
        return {count:n,distinct:new Set(a).size,min_gap:number(min),strict_noise_radius:number(min,2n*scale),quantized:q};
    }
    need(tree.complete&&tree.nodes.length===85&&tree.edges.length===84,"tree");
    need(tree.model_parameter_count===70426624&&protocol.model.revision==="a39f36b100fe8a5377810d56c3f4789b9c53ac42","source");
    const data=new Map();
    for(const row of tree.nodes) {
        need(!data.has(row.id)&&row.panel_ce_hex.length===16&&row.panel_rows.every((x,j)=>x===400+j),"panel");
        data.set(row.id,row.panel_ce_hex.map(hex));
    }
    const leaves=tree.nodes.filter(n=>n.depth===3);
    need(leaves.length===64,"terminals");
    const loss=id=>sum(data.get(id))/16n;
    const price=lattice(original.primary_lambda_exact);
    const marks=range(8).map(i=>[i>>2,(i>>1)&1,i&1]);
    const lines=new Map(original.all_128_affine_policy_lines.map(x=>[x.policy_id,x]));
    const policies=range(128).map(k=>{
        const id=k.toString(2).padStart(7,"0"), b=[...id].map(Number);
        const paths=marks.map(m=>{
            const a=[b[0],b[1+m[0]],b[3+2*m[0]+m[1]]];
            const path=["root",...a.map((_,j)=>a.slice(0,j+1).map((x,r)=>"a"+x+"m"+m[r]).join("_"))];
            return {a,path,last:path[3]};
        });
        const costs=range(16).map(i=>sum(paths.flatMap(p=>p.path.map(s=>data.get(s)[i])))/8n);
        const rows=range(16).map(i=>sum(paths.map(p=>data.get(p.last)[i]))/8n);
        const terminal=sum(rows)/16n;
        const intercept=sum(costs)/16n;
        const slope=sum(paths.flatMap(p=>p.a.map(x=>x?scale:scale/4n)))/8n;
        const line=lines.get(id);
        need(intercept===lattice(line.intercept_exact)&&slope===lattice(line.slope_exact),"stored policy line");
        const penalty=slope*price/scale;
        need(slope*price%scale===0n,"penalty");
        return {id,paths,costs,rows,terminal,intercept,penalty,
            value:intercept+penalty,terminalValue:terminal+penalty,open:line.open_loop};
    });
    const argmin=(p,f)=>{
        const value=sorted(p.map(f))[0];
        return p.filter(x=>f(x)===value);
    };
    const best=argmin(policies,p=>p.value), open=argmin(policies.filter(p=>p.open),p=>p.value);
    const gain=open[0].value-best[0].value;
    const ref=original.registered_objectives.find(r=>r.lambda_exact===original.primary_lambda_exact);
    need(gain===lattice(original.primary_gate.gap_exact)&&best[0].value===lattice(ref.causal_value_exact)&&
        JSON.stringify(best.map(x=>x.id))===JSON.stringify(ref.causal_minimizing_policy_ids),"full objective");
    const groupStats={};
    for(const [name,f] of Object.entries({full:p=>p.value,terminal:p=>p.terminal,terminal_penalized:p=>p.terminalValue})) {
        const sol=argmin(policies,f);
        groupStats[name]={best:sol.map(p=>p.id),regret_in_original:sol.map(p=>number(p.value-best[0].value)),
                           resolution:resolution(policies.map(f))};
    }
    const counts=new Map(leaves.map(n=>[n.id,0]));
    for(const p of policies)for(const path of p.paths)counts.set(path.last,counts.get(path.last)+1);
    need([...counts.values()].every(n=>n===16),"leaf ambiguity");
    const designs=range(256).map(mask=>{
        const relevant=range(8).filter(j=>mask>>j&1);
        const signatures=new Set(policies.map(p=>relevant.map(j=>loss(p.paths[j].last)).join("|")));
        return {mask,n:relevant.length,distinct:signatures.size};
    });
    const designsBySize=range(9).map(n=>{
        const a=designs.filter(d=>d.n===n);
        return {n,total:a.length,min:Math.min(...a.map(d=>d.distinct)),max:Math.max(...a.map(d=>d.distinct)),
            identifying:a.filter(d=>d.distinct===128).length};
    });
    function cover(n) {
        const k=BigInt(n);
        return number(4n**k-4n*3n**k+6n*2n**k-4n,4n**k);
    }
    const byRow=range(16).map(j=>({row:400+j,leaf:resolution(leaves.map(n=>data.get(n.id)[j])),
                 policy:resolution(policies.map(p=>p.rows[j]))}));
    const strongest=key=>byRow.map(r=>[r.row,r[key].min_gap.value]).sort((a,b)=>b[1]-a[1])[0];
    const meanResolution=resolution(leaves.map(n=>loss(n.id)));
    const recordedResolution=resolution(leaves.map(n=>hex(n.panel_mean_ce_hex)));
    const uniformCoverage=range(40).map(i=>({n:i+1,p:cover(i+1)}));
    // Each shard has four losses for each node, penalty counted only once.
    // Offline simulation: no client needs to hold another client's panel values.
    function shards(mode) {
        const pieces=range(4).map(i=>range(16).filter(j=>(mode==="blocks"?Math.floor(j/4):j%4)===i));
        const costs=pieces.map(sub=>policies.map(p=>sum(sub.map(j=>p.costs[j]))/4n+p.penalty));
        const masks=range(15).map(z=>{
            const use=range(4).filter(i=>(z+1)>>i&1);
            const vals=policies.map((p,k)=>sum(use.map(i=>costs[i][k])));
            const min=sorted(vals)[0];
            const win=policies.filter((_,k)=>vals[k]===min);
            if(use.length===4) need(policies.every((p,k)=>vals[k]===4n*p.value),"global score mismatch");
            return {owners:use,winning:win.map(p=>p.id),regrets:win.map(p=>number(p.value-best[0].value))};
        });
        return {mode,pieces,masks};
    }
    // Retain the original full-cost optimum if possible after dropping any one
    // balanced, unreplicated participant. Minimize worst true regret over exact
    // partitions (4 sets of 4), charging ties against the solver.
    const four=[];
    for(let a=0;a<13;a++)for(let b=a+1;b<14;b++)for(let c=b+1;c<15;c++)for(let d=c+1;d<16;d++) {
        const rows=[a,b,c,d], mask=rows.reduce((s,j)=>s+(1<<j),0);
        const vals=policies.map(p=>16n*p.value-4n*p.penalty-sum(rows.map(j=>p.costs[j])));
        let min=vals.reduce((s,x)=>x<s?x:s);
        const winners=policies.filter((p,k)=>vals[k]===min);
        const regret=sorted(winners.map(p=>p.value-best[0].value)).at(-1);
        four.push({mask,rows:rows.map(j=>400+j),winning:winners.map(p=>p.id),regret});
    }
    const all=65535;
    const inGroup=range(16).map(j=>four.filter(g=>g.mask&(1<<j)));
    function partition(maxRegret) {
        const no=new Set();
        function extend(used) {
            if(used===all)return [];
            if(no.has(used))return null;
            const low=31-Math.clz32((~used)&(used+1)&all);
            for(const group of inGroup[low]) {
                if(group.regret>maxRegret||(group.mask&used))continue;
                const tail=extend(used|group.mask);
                if(tail)return [group,...tail];
            }
            no.add(used);
            return null;
        }
        return extend(0);
    }
    const budgets=sorted([...new Set(four.map(g=>g.regret))]);
    let lo=-1,hi=budgets.length-1;
    while(hi-lo>1) {
        const mid=(lo+hi)>>1;
        if(partition(budgets[mid]))hi=mid; else lo=mid;
    }
    const plan=partition(budgets[hi]);
    need(plan&&plan.length===4&&(hi===0||!partition(budgets[hi-1])),"minimax");
    const minimax={groups:four.length,zero_regret_deletions:four.filter(g=>g.regret===0n).length,
        worst_regret:number(budgets[hi]),achieved:plan.map(g=>({rows:g.rows,without_these:g.winning,regret:number(g.regret)}))};
    for(const g of plan) {
        const rescored=argmin(policies,p=>sum(p.costs.filter((_,k)=>!g.rows.includes(400+k)))+12n*p.penalty);
        need(rescored.map(p=>p.id).join()===g.winning.join(),"leave-out reconstruction");
    }
    // Source-local evaluation of 4 losses per node, before possible dropout.
    // Encode the 85 unnormalized sums as three stripes and one parity stripe.
    // An owner retains only its summed stripe. Decode at ANY collecting peer.
    const keys=[...data.keys()].sort();
    const m=Math.ceil(keys.length/3);
    function encode(source) {
        const raw=keys.map(id=>sum(data.get(id).slice(4*source,4*source+4)));
        const blocks=range(3).map(i=>range(m).map(j=>raw[i*m+j]??0n));
        return [...blocks,range(m).map(j=>sum(blocks.map(b=>b[j])))];
    }
    const packets=range(4).map(encode);
    function roundTripSource(x){if(x<0n||x>=1n<<88n)throw Error('source size');return BigInt('0x'+x.toString(16).padStart(22,'0'));}
    const stored=range(4).map(dst=>range(m).map(j=>sum(packets.map((p,src)=>dst===src?p[dst][j]:roundTripSource(p[dst][j])))));
    const bitWidth=sorted(packets.flat(2).concat(stored.flat())).at(-1).toString(2).length;
    const bytes=Math.ceil(bitWidth/8);
    function roundTrip(x) {
        need(x>=0n&&x<1n<<BigInt(8*bytes),"wire overflow");
        const arr=Uint8Array.from(range(bytes).map(j=>Number((x>>BigInt(8*j))&255n)));
        let v=0n;
        for(let j=bytes-1;j>=0;j--)v=(v<<8n)+BigInt(arr[j]);
        return v;
    }
    function decode(parts) {
        const missing=range(4).filter(i=>!parts[i]);
        need(missing.length===1,"exactly one erasure");
        const b=missing[0];
        if(b<3) parts[b]=range(m).map(j=>parts[3][j]-sum(range(3).filter(i=>i!==b).map(i=>parts[i][j])));
        const raw=parts.slice(0,3).flat();
        need(raw.slice(85).every(x=>x===0n)&&raw.every(x=>x>=0n&&x%16n===0n),"invalid padding or scale");
        return new Map(keys.map((k,j)=>[k,raw[j]/16n]));
    }
    // Recursion depends only on recovered node scores, not the registered policy lines.
    function bellman(losses) {
        let nodes=0, actionComparisons=0, ties=0;
        function visit(name,d) {
            nodes++;
            if(d===3)return {v:losses.get(name),bits:{}};
            const q=range(2).map(a=>{
                const next=range(2).map(z=>visit((d===0?"":name+"_")+"a"+a+"m"+z,d+1));
                const total=next[0].v+next[1].v;
                need(total%2n===0n,"Bellman grid");
                const bits={"":String(a)};
                next.forEach((child,i)=>{for(const [s,x]of Object.entries(child.bits))bits[String(i)+s]=x;});
                return {v:losses.get(name)+(a?price:price/4n)+total/2n,bits};
            });
            actionComparisons++;if(q[0].v===q[1].v)ties++;
            return q[0].v<=q[1].v?q[0]:q[1];
        }
        const root=visit("root",0);
        const policy=["","0","1","00","01","10","11"].map(s=>root.bits[s]).join("");
        return {policy,value:number(root.v),nodes,actionComparisons,ties,exact:root.v===best[0].value};
    }
    const coded={m,bitWidth,bytes,owner_bytes:m*bytes,source_cross_peer_bytes:12*m*bytes,
        receiver_three_stripes_bytes:3*m*bytes,raw_matrix_bytes:85*bytes,erasure_checks:[]};
    for(let absent=0;absent<4;absent++)for(let reader=0;reader<4;reader++)if(reader!==absent) {
        const inbox=Array(4).fill(null);
        inbox[reader]=stored[reader].slice();
        for(let d=1;d<4;d++) {
            const i=(reader+d)%4;
            if(i!==absent)inbox[i]=stored[i].map(roundTrip);
        }
        const restored=decode(inbox);
        need(keys.every(k=>restored.get(k)===loss(k)),"node loss mismatch");
        const solution=bellman(restored);
        need(solution.policy===best[0].id&&solution.exact,"coded Bellman");
        coded.erasure_checks.push({absent,reader,...solution});
    }
    // A second profile for erasure BEFORE computing partial loss sums.
    // Peer i can access groups i and (i+1)%4, never all 16 rows.
    // Either opposite pair partitions the panel; a single dropout leaves a pair.
    const preCoded=[];
    for(let absent=0;absent<4;absent++) {
        const peers=range(4).filter(i=>i!==absent);
        const pair=peers.includes(0)&&peers.includes(2)?[0,2]:[1,3];
        const local=new Map();
        for(const owner of peers) {
            const idx=range(16).filter(j=>[owner,(owner+1)%4].includes(j>>2));
            const shard=keys.map(k=>idx.map(j=>data.get(k)[j]));
            local.set(owner,shard.map(row=>roundTrip(sum(row))));
        }
        for(const reader of peers) {
            const map=new Map(keys.map((k,j)=>{
                const z=local.get(pair[0])[j]+local.get(pair[1])[j];
                need(z%16n===0n,"nonintegral CE");
                return [k,z/16n];
            }));
            need(keys.every(k=>map.get(k)===loss(k)),"pre-erasure coverage");
            const result=bellman(map);
            need(result.exact&&result.policy===best[0].id,"replication");
            preCoded.push({absent,pair,reader,receive_bytes:(pair.includes(reader)?1:2)*85*bytes,...result});
        }
    }
    // Is the optimum invariant if a four-row block was never observed?
    // Holding the other 12 rows fixed, add a positive cost to the eight leaves
    // of the original optimal policy in one missing row. A different first
    // action avoids all those leaves and gives a strict alternative.
    const witness={};
    const other=policies.find(p=>p.id[0]!==best[0].id[0]);
    const visited=new Set(best[0].paths.map(p=>p.last));
    need(other.paths.every(p=>!visited.has(p.last)),"disjoint root paths");
    const add=1n+16n*(other.value-best[0].value)/scale;
    need(16n*(other.value-best[0].value)<add*scale,"strict observable ambiguity");
    witness.competitor=other.id;
    witness.unseen_increase_per_affected_leaf=String(add);
    witness.affected_leaves=visited.size;
    witness.competitor_original_regret=number(other.value-best[0].value);
    return {preCoded,witness,coded,minimax,schema:"pft.h3-terminal-inverse.v1",study:tree.study_id,model:protocol.model.repository,
        revision:protocol.model.revision,original_parameters:tree.model_parameter_count,nodes:data.size,leaves:leaves.length,
        original_updates:tree.physical_optimizer_updates,loss_rows_per_node:16,policy_paths:1024,source_lines_matched:128,
        parameter_digests:new Set(leaves.map(n=>n.parameter_sha256)).size,
        momentum_digests:new Set(leaves.map(n=>n.momentum_sha256)).size,
        meanResolution,recordedResolution,byRow,strongest_leaf:strongest("leaf"),strongest_policy:strongest("policy"),
        policies_per_leaf:[Math.min(...counts.values()),Math.max(...counts.values())],
        designsBySize,uniformCoverage,groupStats,primaryLambda:original.primary_lambda_exact,
        open_loop:open.map(p=>p.id),feedback_improvement:number(gain),shards:[shards("blocks"),shards("stripes")],
        new_pretrained_calls:0,new_optimizer_updates:0,new_backward_calls:0,physical_network_calls:0};
}

// The CLI checks the exact git blobs before parsing. The hosted evaluation
// received the same decoded strings from the pinned GitHub revision directly.
if(typeof module!=="undefined"&&module.exports) {
    module.exports=h3Audit;
    if(require.main===module) {
        const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
        if(process.argv.length!==3)throw Error("pass the H3 inputs directory");
        const files=[
            ["primary_tree.json","341c02dbed7a8b26e6fe23772e3a74b5ac72bcb3"],
            ["frozen_sources/protocol.json","eca191faee844a3b155a2255c289f519b524a7d8"],
            ["scalar_results.json","1b4f137c73705e7185517b7343cf98dbd59ca8ca"]
        ];
        const inputs=files.map(([name,id])=>{
            const buf=fs.readFileSync(path.join(process.argv[2],name));
            const hash=crypto.createHash("sha1").update("blob "+buf.length+"\0").update(buf).digest("hex");
            if(hash!==id)throw Error("unexpected input bytes: "+name);
            return JSON.parse(buf.toString("utf8"));
        });
        console.log(JSON.stringify(h3Audit(...inputs),null,2));
    }
}
