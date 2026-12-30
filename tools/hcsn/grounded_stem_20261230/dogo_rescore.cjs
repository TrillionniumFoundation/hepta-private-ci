"use strict";
function score(P,parse,read,hash,X,G,R,first){
    const ok=(v,m)=>{if(!v)throw Error(m)};
    ok(G.graph==="996002563f736d997bd9e5a1b52c4d0a711485662c546e402ba421a4d58116d9"&&
        G.stats.successes===256&&G.stats.rejections===11&&G.stats.steps===54272,"VM");
    ok(X.logical.join(",")==="1017,988"&&X.act.count===129,"model");
    for(let i=0;i<16;i++){
        const digits=X.donor[i];
        ok(digits.length===12&&digits[0]===first.prior[2*i]&&digits[1]===first.prior[2*i+1],"prior");
        for(let j=0;j<2;j++){
            const delta=digits.slice(2+5*j,7+5*j).reduce((z,v,k)=>z+v*13**k,0);
            ok(delta===first.patch[i*2+j],"increment");
        }
    }
    const domains={},names=Object.keys(R).sort();
    let events=0,accepted=0,moves=0,flips=0;
    for(const name of names){
        const src=R[name],child=X.siblings[name],state=src.train.state,raw=parse(read(name));
        ok(hash(raw.used)===src.prefix&&child.old_drift===0&&child.positions===state.events&&child.error<.25,"source or old channels");
        const reference=[],by=Array.from({length:32},()=>[0,0,0]);
        const v=G.q32[name];
        for(let j=0;j<32;j++){
            const c=j>>2,b=j%4;
            const [m,x,y]=state.position[j];
            const start=b*24+3*c;
            ok(child.counts.slice(start,start+3).join(",")===[m-x,x-y,y].join(","),"physical count");
            const probs=[];
            for(let h=0;h<2;h++){
                const offset=h*16+2*c;
                const a=BigInt(first.prior[offset]+first.patch[offset]),d=BigInt(12+first.patch[offset]+first.patch[offset+1]);
                const n=BigInt(state.context[c][0]),s=BigInt(state.context[c][h+1]),l=BigInt(m),r=BigInt(h?y:x);
                const D=d*(16n+n)*(24n+l);
                const N=24n*(16n*a+d*s)+r*d*(16n+n);
                ok(v[j][h]===Number((N<<32n)/D),"Q32");
                probs.push(Number(N)/Number(D));
            }
            reference.push(probs);
        }
        for(const turns of raw.groups.slice(1024))for(const row of P.project(turns)){
            const i=4*row.c+Number(row.past>=2)+Number(row.past>=5)+Number(row.past>=8);
            by[i][0]++;by[i][1]+=row.x;by[i][2]+=row.y;
        }
        const output=[];
        let qualifies=!src.overlap;
        for(let h=0;h<2;h++){
            let n=0,nll=0,bs=0,wrong=0,err=0;
            const bins=Array(10).fill(0);
            for(let j=0;j<32;j++){
                const p=v[j][h]/4294967296;
                const z=reference[j][h];
                const x=by[j][0],a=by[j][1+h];
                ok(z>=p-1e-15&&z-p<2**-32&&p>0&&p<1,"resolution");
                err=Math.max(err,z-p);
                if(Math.floor(z*10)!==Math.floor(p*10))moves+=x;
                if((z>=.5)!==(p>=.5))flips+=x;
                nll-=a*Math.log(p)+(x-a)*Math.log1p(-p);
                bs+=a*(1-p)**2+(x-a)*p*p;
                wrong+=p>=.5?x-a:a;
                n+=x;bins[Math.floor(10*p)]+=x*p-a;
            }
            ok(n===src.events,"denominator");
            const result={n,nll:nll/n,brier:bs/n,error:wrong/n,ece:bins.reduce((s,x)=>s+Math.abs(x),0)/n,maxDrop:err};
            for(const b of ["prior","transfer","global"]){
                const y=src.metrics[b][h];
                qualifies&&=result.nll<y.nll&&result.brier<y.brier&&result.ece<=y.ece;
            }
            output.push(result);
        }
        accepted+=Number(qualifies);
        events+=src.events;
        domains[name]={by,output,qualifies,initial:src.positionGate};
    }
    return {domains,events,predictions:2*events,moves,flips,accepted};
}
if(typeof module!=="undefined")module.exports=score;
if(typeof require!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=k=>fs.readFileSync(path.join(process.argv[2],k+".tsv"),"utf8");
    const hash=v=>crypto.createHash("sha256").update(v,"utf8").digest("hex");
    console.log(JSON.stringify(score(require("./lifetime_model.cjs")(),require("./dogo_eval.cjs").parse,
        read,hash,require("./dogo_physical.json"),require("./dogo_native.json"),
        require("./dogo_first.json"),require("./lifetime_results.json"))));
}
