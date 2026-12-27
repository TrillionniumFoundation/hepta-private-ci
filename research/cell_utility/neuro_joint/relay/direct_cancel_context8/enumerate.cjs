"use strict";
// Reconstruct every integer margin by a four-way recursion.
// Only the two ASCII JSON documents with integer numerals are inputs.
function integers(raw) {
    return JSON.parse(raw.replace(/-?\d+(?=\s*[,}\]])/g,x=>'"'+x+'"'),
        (_,v)=>typeof v==="string" && /^-?\d+$/.test(v) ? BigInt(v) : v);
}
function check(value) { if(!value) throw Error("ledger mismatch"); }
function verify(ledger,reports) {
    const scenarios=Object.keys(ledger).sort(), people=scenarios.map(k=>ledger[k]);
    const short=scenarios.map((k,i)=>i).filter(i=>!scenarios[i].includes("side"));
    const all=scenarios.map((k,i)=>i);
    const byScope={all,combined:short};
    const price=3125n*(1n<<36n)/100000n;
    const max=(a,b)=>a>b?a:b;
    const min=(a,b)=>a<b?a:b;
    const tariffs={};
    for(const mode of ["free","installed","matched","carry"]) {
        tariffs[mode]=people.map(row=>{
            let due=row.joint+(mode==="carry"||mode==="matched"?14n*row.panels:0n);
            const rate=mode==="free"?0n:price;
            return row.points.map((p,j)=>{
                let other=mode==="matched"?due:row.standalone[j];
                return 3125n*p+rate*(other-due);
            }).reduce(min);
        });
    }
    const costs=people.map(()=>0n), seen={};
    const checks=[];
    for(const feature of Object.keys(people[0].loss)) {
        let records=[];
        for(const [scope,indices] of Object.entries(byScope)) {
            for(const [name,t] of Object.entries(tariffs)) {
                const key=[scope,name,feature].join("/");
                const report=reports[key];
                check(String(indices.map(i=>scenarios[i]))===String(report.keys));
                records.push({indices,key,t,report,strict:0n,nonnegative:0n,
                              tied:0n,optimum:null,individual:[]});
            }
        }
        function visit(j,z) {
            if(j<0) {
                for(const r of records) {
                    const v=r.indices.map(i=>r.t[i]-costs[i]);
                    const m=v.reduce(min);
                    if(m>0n) r.strict++;
                    if(m>=0n) r.nonnegative++;
                    if(r.optimum===null||m>r.optimum) {
                        r.optimum=m;
                        r.tied=1n;
                        r.table=BigInt(z);
                        r.margins=v;
                    } else if(m===r.optimum) r.tied++;
                    r.individual=r.individual.length?v.map((e,i)=>max(e,r.individual[i])):v;
                }
                return;
            }
            for(let endpoint=0;endpoint<4;endpoint++) {
                const s=people.map(r=>3125n*r.loss[feature][j][endpoint]);
                for(const i of all) costs[i]+=s[i];
                visit(j-1,z*4+endpoint);
                for(const i of all) costs[i]-=s[i];
            }
        }
        visit(7,0);
        for(const r of records) {
            for(const k of ["margins","optimum","strict","nonnegative","individual","tied","table"])
                check(String(r[k])===String(r.report[k]));
            seen[r.key]=1;
        }
        for(const mode of ["carry"]) {
            const word=reports["combined/"+mode+"/"+feature].table;
            const limits=tariffs[mode];
            const margins=people.map((row,i)=>row.loss[feature].reduce(
                (g,v,j)=>g-3125n*v[(word>>BigInt(2*j))&3n],limits[i]));
            checks.push({feature,word:Number(word),worst:String(margins.reduce(min)),
                        margins:margins.map(String)});
        }
    }
    check(Object.keys(seen).length===40);
    return {scenarios,checks};
}
if(typeof module!=="undefined" && require.main===module) {
    const read=name=>integers(require("node:fs").readFileSync(__dirname+"/"+name,"utf8"));
    console.log(JSON.stringify(verify(read("audit.json").rows,read("results.json").reports)));
}
