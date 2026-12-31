"use strict";
// No production input. Arithmetic on a disclosed synthetic preference schedule.
function run(task,sha){
    const rule=(i,policy)=>policy[1]==="min"?task.cases[i][5]>=policy[2]:task.cases[i][5]<=policy[2];
    const addr=i=>task.cases[i][0]-1, group=i=>1017+task.regions.indexOf(task.cases[i][3]);
    const pass=i=>rule(i,task.rules[0]);
    const a=task.train.filter(pass).length;
    const claims=[];
    for(const n of task.cuts){
        const data=new DataView(new ArrayBuffer(1023*2*4));
        const row=i=>[data.getUint32(8*i,true),data.getUint32(8*i+4,true)];
        const repeated=new Map(),seen=new Set(),prior=[0,0];
        for(const j of task.train.slice(0,n)){
            const index=+!pass(j),g=group(j);
            prior[index]++;
            const count=repeated.get(g)||[0,0];
            count[index]++;repeated.set(g,count);
            data.setUint32(8*addr(j)+4*index,1,true);
            if(!seen.has(g))data.setUint32(8*g+4*index,1,true);
            seen.add(g);
        }
        function score(name,r){
            let total=0;
            for(const j of task.eval){
                const g=group(j),[s,f]=name==="address"?row(addr(j)):name==="region"?row(g):
                    name==="repeat"?(repeated.get(g)||[0,0]):name==="global"?prior:[0,0];
                const p=name==="disclosed_rule"?840*rule(j,r):840*(s+1)/(s+f+2);
                if(!Number.isInteger(p))throw Error("scale");
                total+=(p-840*rule(j,r))**2;
            }
            return total;
        }
        const losses={};
        for(const name of ["fixed","address","global","region","repeat","disclosed_rule"]){
            losses[name]=task.rules.map(r=>score(name,r));
        }
        claims.push({n,groups:seen.size,bytes:data.byteLength,changed:seen.size+n,
                     weight:sha(new Uint8Array(data.buffer)),losses});
    }
    const before=claims[0].losses.region,after=claims[claims.length-1].losses.region;
    const regression=task.rules.filter((_,j)=>after[j]>before[j]).map(r=>r[0]);
    return {positive:a,negative:task.train.length-a,denominator:task.eval.length*840*840,
            claims,regression,promoted:regression.length===0&&after.some((x,j)=>x<before[j])};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const task=JSON.parse(fs.readFileSync(path.join(__dirname,"joinrun_reward_tasks.json"),"ascii"));
    console.log(JSON.stringify(run(task,sha)));
}
