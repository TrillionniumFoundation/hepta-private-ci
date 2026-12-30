"use strict";
function analyze(cell,warm,data,old,mode=0){
    const Q=1n<<32n,K=256n;
    const T=1000000000000n,U=2n*T;
    const nearest=(x,d)=>(U*x+d)/(2n*d);
    const eps=(n,unit)=>mode>0?(n*unit+9999999999n)/10000000000n:0n;
    const abs=a=>a<0n?-a:a;
    const add=xs=>xs.reduce((z,v)=>z+v,0n);
    const textRatio=(n,d)=>Number(n)/Number(d);
    function pair(v,p,q,h){
        let a=0n,b=0n,c=0n,total=0n,d=0n,e=1n;
        for(let j=0;j<32;j++){
            const n=BigInt(v[j][0]),x=BigInt(v[j][h+1]),s=BigInt(p[j][h]),delta=BigInt(q[j][h])-s;
            total+=n;
            const r=n*s-x*Q;
            a+=n*delta**2n;b+=2n*delta*r;
            c+=n*s*s-2n*x*Q*s+x*Q*Q;
            const factor=s*(Q-s);
            d=d*factor+e*delta*r;e*=factor;
        }
        return {a,b,c,d,e,total};
    }
    const B=(w,i)=>w.a*i*i+w.b*K*i+w.c*K*K;
    function err(v,p,q,h,i){
        const sum=Array(10).fill(0n);
        for(let j=0;j<32;j++){
            const x=BigInt(p[j][h])*(K-i)+BigInt(q[j][h])*i;
            sum[Number(10n*x/(K*Q))]+=BigInt(v[j][0])*x-BigInt(v[j][h+1])*K*Q;
        }
        return add(sum.map(abs));
    }
    function intervals(start,base,p,q,v) {
        const min=(a,b)=>a<b?a:b;
        const half=(a,b)=>({n:a.n*b.d+b.n*a.d,d:2n*a.d*b.d});
        const frac=(n,d)=>{
            if(d<0n){n=-n;d=-d}
            if(!d)throw Error("zero denominator");
            let a=abs(n),b=d;
            while(b){[a,b]=[b,a%b]}
            return {n:n/a,d:d/a};
        };
        const cmp=(a,b)=>{const e=a.n*b.d-b.n*a.d;return e<0n?-1:e===0n?0:1};
        const inside=(x,a,b)=>cmp(a,x)<0&&cmp(x,b)<0;
        const zero=frac(0n,1n),one=frac(1n,1n);
        const mid=(a,b)=>{const t=half(a,b);return frac(t.n,t.d)};
        const points=[zero,one],curves=[],discrete=[];
        const unique=xs=>xs.sort(cmp).filter((x,i,a)=>i===0||cmp(x,a[i-1])!==0);
        for(let h=0;h<2;h++){
            const prot=pair(start,p,q,h),old=pair(start,base,base,h);
            if(mode===3){const den=old.total*Q*Q;curves.push({a:U*prot.a,b:U*prot.b,c:U*prot.c-(2n*nearest(old.c,den)+1n+2n*(T/1000n))*den,strict:false})}
            else curves.push({a:1000n*prot.a,b:1000n*prot.b,c:1000n*(prot.c-old.c)-old.total*Q*Q-1000n*eps(old.total,Q*Q),strict:false});
            for(const z of [v.actual,v.unique]){
                const data=pair(z,p,q,h),ref=pair(z,base,base,h);
                if(mode===3){
                    const den=data.total*Q*Q,score=nearest(min(data.c,ref.c),den);
                    curves.push({a:U*data.a,b:U*data.b,c:U*data.c-(2n*score-1n)*den,strict:true});
                }else curves.push({a:data.a,b:data.b,c:data.c-min(data.c,ref.c)-(mode===2?eps(data.total,Q*Q):0n),strict:mode!==2});
                const allowed=min(err(z,p,p,h,0n),err(z,base,base,h,0n))/K;
                const limit=mode===3?(2n*nearest(allowed,data.total*Q)+1n)*data.total*Q:allowed+eps(data.total,Q);
                discrete.push({z,h,limit});
            }
            for(let i=0;i<32;i++){
                const d=BigInt(q[i][h]-p[i][h]);
                if(!d)continue;
                for(let j=1n;j<10n;j++){
                    const t=frac(j*Q-10n*BigInt(p[i][h]),10n*d);
                    if(inside(t,zero,one))points.push(t);
                }
            }
        }
        const breaks=unique(points);
        const value=(r,x)=>r.a*x.n*x.n+r.b*x.n*x.d+r.c*x.d*x.d;
        function enough(r,x){const t=value(r,x);return r.strict?t<0n:t<=0n}
        function misses(r,a,b){
            const m=r.a?frac(-r.b,2n*r.a):null;
            if(m&&inside(m,a,b))return !enough(r,m);
            if(value(r,a)<0n||value(r,b)<0n)return false;
            return r.strict||r.a!==0n||r.b!==0n||r.c!==0n;
        }
        function masses({z,h},t){
            const bins=Array.from({length:10},()=>[0n,0n]);
            for(let j=0;j<32;j++){
                const n=BigInt(z[j][0]),y=BigInt(z[j][h+1]),x=BigInt(p[j][h]),d=BigInt(q[j][h])-x;
                const b=bins[Number(10n*(x*t.d+d*t.n)/(t.d*Q))];
                const scale=mode===3?U:1n;
                b[0]+=(x*n-Q*y)*scale;b[1]+=d*n*scale;
            }
            return bins;
        }
        const result={baseCuts:breaks.length,cuts:0,tested:0,pruned:0,split:0,unresolved:0,witness:null};
        const save=t=>{result.witness=[t.n.toString(),t.d.toString()]};
        function visit(rules,a,b,k){
            if(result.witness)return;
            if(rules.some(r=>misses(r,a,b))){result.pruned++;return}
            const t=mid(a,b);
            if(rules.every(r=>enough(r,t))){save(t);return}
            if(k===0){result.unresolved++;return}
            result.split++;visit(rules,a,t,k-1);visit(rules,t,b,k-1);
        }
        const all=breaks.slice();
        for(let i=1;i<breaks.length;i++){
            const a=breaks[i-1],b=breaks[i],m=mid(a,b);
            for(const rule of discrete)for(const [x,d] of masses(rule,m))if(d){
                const t=frac(-x,d);if(inside(t,a,b))all.push(t);
            }
        }
        const cuts=unique(all);
        result.cuts=cuts.length;
        for(const t of cuts.slice(1)){
            result.tested++;
            if(curves.every(r=>enough(r,t))&&discrete.every(d=>add(masses(d,t).map(([x,z])=>abs(x*t.d+z*t.n)))<=d.limit*t.d)){
                save(t);break;
            }
        }
        for(let i=1;i<cuts.length&&!result.witness;i++){
            const a=cuts[i-1],b=cuts[i],m=mid(a,b);
            const affine=discrete.map(r=>{
                let A=-r.limit,B=0n;
                for(const [x,d] of masses(r,m)){
                    const sign=x*m.d+d*m.n<0n?-1n:1n;
                    A+=sign*x;B+=sign*d;
                }
                return {a:0n,b:B,c:A,strict:false};
            });
            visit([...curves,...affine],a,b,32);
        }
        result.excluded=!result.witness&&!result.unresolved;
        return result;
    }
    const out={};
    for(const [domain,r] of Object.entries(data)){
        const start=warm[domain].train.state.position;
        const base=cell.table(start);
        let parent=start,feedback=old.domains[domain].by;
        out[domain]=[];
        for(const v of r.outcomes){
            const child=cell.merge(parent,feedback,1),p=cell.table(parent),q=cell.table(child);
            const fits=[],impossible=[],summary=[];
            for(let h=0;h<2;h++){
                const orig=pair(start,base,base,h),prot=pair(start,p,q,h);
                const keep=i=>1000n*(B(prot,i)-B(orig,i))<=orig.total*K*K*Q*Q;
                const tests=[v.actual,v.unique].map(x=>{
                    const z=pair(x,p,q,h),w=pair(x,base,base,h);
                    const lim=z.c<w.c?z.c:w.c;
                    const prev=err(x,p,p,h,0n),oldE=err(x,base,base,h,0n);
                    const max=prev<oldE?prev:oldE;
                    if(z.b>=0n||z.d>=0n)impossible.push([h,x===v.actual?"all":"distinct",z.b>=0n,z.d>=0n]);
                    summary.push([h,z.b.toString(),z.a.toString(),Math.sign(Number(z.d)),textRatio(z.b,z.total*Q*Q)]);
                    return i=>B(z,i)<lim*K*K&&err(x,p,q,h,i)<=max;
                });
                fits.push(i=>keep(i)&&tests.every(t=>t(i)));
            }
            const grid=[];
            for(let i=1n;i<=K;i++)if(fits.every(t=>t(i)))grid.push(Number(i));
            out[domain].push({phase:v.phase,impossible,summary,grid,intervals:intervals(start,base,p,q,v)});
            parent=child;feedback=v.actual;
        }
    }
    return out;
}
function diagnose(cell,warm,data,old){
    const sets=[0,1,2,3].map(m=>analyze(cell,warm,data,old,m));
    const totals=sets.map(a=>{
        const z=Object.values(a).flat();
        return {cuts:z.reduce((s,r)=>s+r.intervals.cuts,0),excluded:z.filter(r=>r.intervals.excluded).length,
            unresolved:z.reduce((s,r)=>s+r.intervals.unresolved,0)};
    });
    const outcomes={};
    for(const [name,rows] of Object.entries(sets[0])){
        const start=warm[name].train.state.position;
        const base=cell.table(start);
        let state=start,feedback=old.domains[name].by;
        outcomes[name]=rows.map((r,i)=>{
            const next=cell.merge(state,feedback,1),p=cell.table(state),q=cell.table(next);
            const x=data[name].outcomes[i];
            const strict=(a,b)=>a.every((t,h)=>t.brier<b[h].brier&&t.nll<b[h].nll&&t.ece<=b[h].ece);
            function passes(t){
                const mix=p.map((a,j)=>a.map((v,h)=>v+(q[j][h]-v)*t));
                const primary=[x.actual,x.unique].every(obs=>{
                    const y=cell.measure(mix,obs);
                    return strict(y,cell.measure(base,obs))&&strict(y,cell.measure(p,obs));
                });
                const old=cell.measure(base,start);
                return primary&&cell.measure(mix,start).every((z,h)=>z.brier-old[h].brier<=.001);
            }
            const grid=[];
            for(let j=1;j<=256;j++)if(passes(j/256))grid.push(j);
            const t=r.intervals.witness;
            const check=t===null?null:passes(Number(t[0])/Number(t[1]));
            state=next;feedback=x.actual;
            return {phase:i+1,derivatives:r.impossible,coefficients:r.summary,exactNecessaryGrid:r.grid,
                modes:sets.map(a=>a[name][i].intervals),frozenRulesGrid:grid,witnessPass:check};
        });
    }
    return {totals,outcomes};
}
if(typeof module!=="undefined")module.exports={diagnose,analyze};
if(typeof require!=="undefined"&&require.main===module){
    const P=require("./lifetime_model.cjs")();
    const cell=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch);
    const result=diagnose(cell,require("./dogo_first.json"),require("./progress_first.json"),require("./dogo_scores.json"));
    console.log(JSON.stringify(result));
}
