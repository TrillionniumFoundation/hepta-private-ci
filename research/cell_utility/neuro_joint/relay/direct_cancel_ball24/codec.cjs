"use strict";

// Exact, deterministic packing of nine signed aggregate categories.
function execute(raw) {
    const proof = JSON.parse(raw);
    function check(value,msg="codec check") { if (!value) throw Error(msg); }
    function throws(f) { let bad=false; try {f();} catch {bad=true;} check(bad,"must reject"); }
    function binom(n,k) {
        if (k<0 || n<k) return 0n;
        let z = 1n;
        for (let j=1;j<=k;j++) z = z*BigInt(n+1-j)/BigInt(j);
        return z;
    }
    function pop(v) { let s=0; while(v) {s+=v%2;v>>=1;} return s; }
    function ball(d,b) {
        const start=[0n],masks=[],rad=[];
        for (let i=0;i<=d;i++) {
            masks[i]=[];
            for(let j=0;j<1<<d;j++) if(pop(j)===i) masks[i].push(j);
            rad.push(binom(b,i));
            start.push(start[i]+rad[i]*binom(d,i)*(1n<<BigInt(i)));
        }
        const count=start[d+1];
        function rank(v) {
            check(v.length===d);
            let k=0,j=0,sum=0,mask=0,sign=0,mag=0n;
            for (const t of v) {
                check(Number.isSafeInteger(t) && Math.abs(t)<=b);
                if (t!==0) {
                    mask|=1<<j;
                    if (t<0) sign|=1<<k;
                    sum+=Math.abs(t); check(sum<=b,"l1 budget");
                    mag+=binom(sum-1,++k);
                }
                j++;
            }
            const code=start[k]+BigInt((masks[k].indexOf(mask)<<k)+sign)*rad[k]+mag;
            check(code<count);return code;
        }
        function unrank(code) {
            check(code>=0n && code<count,"ball index");
            let k=0;
            while(code>=start[k+1]) k++;
            const height=Number((code-start[k])/rad[k]);
            const sign=height%2**k,mask=masks[k][height>>k];
            let z=(code-start[k])%rad[k],s=[0],last=b;
            for(let j=k;j>0;j--) {
                let lo=j-1,hi=last-1;
                while(lo<hi) {
                    const mid=Math.floor((lo+hi+1)/2);
                    if(binom(mid,j)<=z) lo=mid;
                    else hi=mid-1;
                }
                s[j]=lo+1;
                z-=binom(lo,j);
                last=lo;
            }
            check(z===0n);
            let result=[],i=0;
            for(let j=0;j<d;j++) {
                if(mask&(1<<j)) {
                    result.push((s[i+1]-s[i])*(sign&(1<<i)?-1:1));i++;
                } else result.push(0);
            }
            return result;
        }
        return {rank,unrank,count};
    }
    function bytes(v,width) {
        const b=Array(width);
        for(let j=width-1;j>=0;j--) {b[j]=Number(v&255n);v>>=8n;}
        check(v===0n,"out of range");return b;
    }
    const number=a=>a.reduce((s,v)=>(s<<8n)+BigInt(v),0n);
    function union(n) {
        const info=proof.rows[n], max=Number(info.bounds.full), offset=Number(info.coefficients.at(-1));
        const ordinary=ball(9,n===8 ? max : Number(info.bounds.split));
        const residual=ball(9,n===8 ? 0 : max-Math.abs(offset));
        const count=ordinary.count+(n===8?0n:9n*residual.count);
        const width=n===8?16:24;
        check(count<=1n<<BigInt(8*width));
        function pack(v) {
            let i=n===32 ? v.findIndex(x=>x<-(1<<23)) : -1;
            if (i===-1) return bytes(ordinary.rank(v),width);
            const adjusted=v.slice();
            adjusted[i]-=offset;
            return bytes(ordinary.count+BigInt(i)*residual.count+residual.rank(adjusted),width);
        }
        function unpack(row) {
            check(row.length===width);
            let c=number(row);
            check(c<count,"padding");
            if(c<ordinary.count) return ordinary.unrank(c);
            c-=ordinary.count;
            const i=Number(c/residual.count);
            const v=residual.unrank(c%residual.count);
            v[i]+=offset;return v;
        }
        return {pack,unpack,width,count};
    }
    const down={
        width:14,
        pack(v) {
            check(v.length===9 && v.every(a=>Number.isInteger(a)&&a>=0&&a<=3320));
            return bytes(v.reduce((c,a)=>c*3321n+BigInt(a),0n),14);
        },
        unpack(v) {
            check(v.length===14);
            let a=number(v),w=[];
            for(let j=0;j<9;j++){w.unshift(Number(a%3321n));a/=3321n;}
            check(a===0n);return w;
        }
    };
    function frame(codec,n,downward,field,index) {
        const token=bytes(BigInt(index),4);
        const header=[2,n,downward?1:0,0,codec.width,0,0];
        const reply=[...token,...header,...codec.pack(field)];
        const receipt=reply.slice(0,4);
        check(String(token)===String(receipt));
        check(reply.slice(4,11).every((x,i)=>x===header[i]));
        const recovered=codec.unpack(reply.slice(11));
        check(String(field)===String(recovered));
        return [recovered,token.length+reply.length+receipt.length];
    }
    const zero=()=>Array(9).fill(0);
    let small=0;
    for(let d=1;d<=4;d++) for(let b=0;b<=6;b++) {
        const c=ball(d,b),seen=new Set();
        function walk(v,s) {
            if(v.length===d) {
                const k=c.rank(v);
                check(String(c.unrank(k))===String(v)&&!seen.has(k));
                seen.add(k);small++;return;
            }
            for(let z=-s;z<=s;z++) walk(v.concat(z),s-Math.abs(z));
        }
        walk([],b);
        check(BigInt(seen.size)===c.count);
        throws(()=>c.unrank(c.count));
    }
    const rows={};
    const hist=proof.histogram.map(Number);
    for(const n of [8,32]) {
        const up=union(n);
        throws(()=>up.unpack(bytes(up.count,up.width)));
        throws(()=>up.unpack(up.pack(zero()).slice(1)));
        throws(()=>up.pack([50000000,...zero().slice(1)]));
        throws(()=>down.unpack(bytes(3321n**9n,14)));
        throws(()=>down.pack([3321,...zero().slice(1)]));
        for(const c of [0n,1n,up.count-1n])
            check(number(up.pack(up.unpack(bytes(c,up.width))))===c);
        const coeff=proof.rows[n].coefficients.map(Number);
        let peak=0,total=0,count=0,frames=0;
        function placement(root) {
            // IDs 0..5 jointly observe the six-observer key. The rest span the full tree.
            const local=Array.from({length:n},zero);
            let cursor=0;
            for(let i=0;i<hist.length;i++) for(let rep=0;rep<hist[i];rep++) {
                const counts=Array(n).fill(0);
                for(let j=0;j<=i;j++) {
                    const id=i===5?j:6+(cursor++%327);
                    const cell=root<0?id%n:(id<6?root:(id+root)%n);
                    counts[cell]++;
                }
                const category=i===5 ? root<0?0:root%9 : (rep+2*i)%9;
                for(let k=0;k<n;k++) local[k][category]+=coeff[counts[k]];
            }
            const expected=zero().map((z,i)=>local.reduce((sum,row)=>sum+row[i],0));
            const work=local.map(t=>t.slice());
            let wire=0,wide=0;
            for(let i=n-1;i>=1;i--) {
                const [v,cost]=frame(up,n,false,work[i],i);
                wire+=cost;frames++;
                if(v.some(x=>x<-(1<<23)||x>=(1<<23))) wide+=9;
                const parent=(i-1)>>1;
                for(let j=0;j<9;j++) work[parent][j]+=v[j];
            }
            check(String(work[0])===String(expected));
            const broadcast=[work[0].map(x=>Math.min(3320,Math.max(0,x)))];
            for(let i=1;i<n;i++) {
                const [v,cost]=frame(down,n,true,broadcast[(i-1)>>1],n+i);
                wire+=cost;frames++;
                check(String(v)===String(broadcast[0]));
                broadcast.push(v);
            }
            check(wire===(n-1)*(38+up.width+down.width));
            let depth=0;
            for(let u=root;u>0;u=(u-1)>>1) depth++;
            check(wide===(n===32?9*depth:0),"prior width");
            peak=Math.max(wide,peak);total+=wire;count++;
        }
        for(let i=-1;i<n;i++) placement(i);
        check(peak===proof.rows[n].bounds.maximumExtraBytes);
        rows[n]={patterns:count,frames,alphabet:String(up.count),bits:(up.count-1n).toString(2).length,
                 up:up.width,down:down.width,bytes:total/count,previousMinimum:92*(n-1),
                 previousExtra:peak};
    }
    return {small,rows};
}
if(typeof module!=="undefined" && require.main===module) {
    const path=require("path").join(__dirname,"../direct_cancel_repeat_cov24/results.json");
    console.log(JSON.stringify(execute(require("fs").readFileSync(path,"utf8"))));
}
