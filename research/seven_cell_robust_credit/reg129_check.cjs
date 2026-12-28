function repartition(doc) {
    const n=840n,b=320n,c=n-b,unit=BigInt(doc.scale);
    const comb=(m,k)=>{
        if (k<0n || k>m) return 0n;
        let z=1n;
        for(let i=1n;i<=k;i++) z=z*(m-i+1n)/i;
        return z;
    };
    const H=comb(n,b);
    if(H.toString()!==doc.draws) throw Error('size');
    const round=(x,y)=>{
        const p=(x<0n?-x:x)*unit,k=p/y, r=p%y;
        return Number((x<0n?-1n:1n)*(k+BigInt(2n*r>y||(2n*r===y && k%2n===1n))));
    };
    const stats={};
    for (const [name,task] of Object.entries(doc.items)) {
        let freq=[1n], D=1n, acc=[0n,0n,0n,0n,0n,0n], visited=0, checked=0;
        for(let t=0;t<8;t++) {
            let newf=freq.map(()=>0n).concat(0n);
            const a=acc.map(()=>0n);
            for(let j=0;j<=t;j++) {
                const [w,l,u]=task.raw[t][j].map(BigInt),m=w+l,s=freq[j];
                let count=0n,pick=0n,gain=0n,mean=0n;
                for(let k=0n;k<=m;k++) {
                    const other=comb(n-m,b-k);
                    for(let i=0n;i<=k;i++) {
                        const mul=other*comb(w,i)*comb(l,k-i),z=2n*i-k;
                        count+=mul;
                        mean+=mul*z;
                        if(2n*i>k) {
                            pick+=mul;
                            gain+=mul*(w-l-z);
                        }
                        checked++;
                    }
                }
                if(count!==H||mean*n!==(w-l)*H*b) throw Error('mass');
                if(s) visited++;
                newf[t+1]+=s*pick;
                newf[j]=s*(H-pick);
                const base=c*u*H, share=c*(w-l)*pick, penalty=share-n*gain;
                const row=[base,share,penalty,n*pick,base+n*gain,c*(u+w-l)*H];
                if(penalty<0n) throw Error('negative covariance');
                for(let i=0;i<a.length;i++) a[i]+=s*row[i];
            }
            D*=H;
            if(newf.reduce((x,y)=>x+y)!==D) throw Error('transition');
            for(let i=0;i<a.length;i++){
                if(round(a[i],D*n)!==task.by[t][i]) throw Error('step');
                acc[i]=H*acc[i]+a[i];
            }
            freq=newf;
        }
        const totals=acc.map(x=>round(x,D*n));
        const dist=freq.map(x=>round(x,D));
        if(totals.join()!==task.total.join()||dist.join()!==task.final_distribution.join()) throw Error('totals');
        stats[name]={visited,checked,totals,dist};
    }
    return stats;
}

const fs = require('node:fs');
const source = JSON.parse(fs.readFileSync('reg129_repartition.json','utf8'));
process.stdout.write(JSON.stringify(repartition(source))+'\n');
