"use strict";
function loop(P,donor) {
    const assert=(v,m)=>{if(!v)throw Error(m)};
    const blank=()=>Array.from({length:32},()=>[0,0,0]);
    function verify(v) {
        assert(v.length===32,"shape");
        let total=0;
        for(const row of v){
            const [n,x,y]=row;
            assert(row.length===3&&row.every(Number.isSafeInteger)&&n>=x&&x>=y&&y>=0,"count");
            total+=n;
        }
        assert(total<=65536,"capacity");
        return v;
    }
    function build(events) {
        const v=blank();
        for(const rows of events)for(const {past,c,x,y} of rows){
            assert(Number.isSafeInteger(past)&&past>=0&&Number.isInteger(c)&&c>=0&&c<8,"address");
            assert([0,1].includes(x)&&[0,1].includes(y)&&x>=y,"labels");
            const b=Number(past>=2)+Number(past>=5)+Number(past>=8);
            const z=v[4*c+b];z[0]++;z[1]+=x;z[2]+=y;
        }
        return verify(v);
    }
    function merge(v,f,theta) {
        verify(v);verify(f);assert([0,1,2].includes(theta),"theta");
        return verify(v.map((row,j)=>row.map((t,i)=>f[j][i]+Math.floor(t*theta/2))));
    }
    function vector(v) {
        const arr=[];
        for(let b=0;b<4;b++)for(let c=0;c<8;c++){
            const [n,x,y]=v[4*c+b];
            for(const a of [n-x,x-y,y])for(let j=0;j<5;j++)arr.push(Math.floor(a/13**j)%13);
        }
        return arr;
    }
    function edit(v,f,theta) {
        const w=merge(v,f,theta), source=vector(v),child=vector(w),delta=[];
        for(let i=0;i<child.length;i++)if(source[i]!==child[i])delta.push([i,source[i],child[i]]);
        const replay=source.slice();
        for(const [i,a,b] of delta){assert(replay[i]===a,"base");replay[i]=b}
        assert(replay.join()===child.join(),"replay");
        for(const [i,a,b] of delta.slice().reverse()){assert(replay[i]===b,"undo");replay[i]=a}
        assert(replay.join()===source.join(),"restore");
        return {w,changed:delta.length};
    }
    const active=Object.freeze(P.verify(donor.slice()));
    function table(v) {
        verify(v);
        return v.map(([m,x,y],j)=>{
            const c=j>>2,group=v.slice(4*c,4*c+4);
            const n=group.reduce((a,r)=>a+r[0],0);
            return [x,y].map((r,h)=>{
                const s=group.reduce((a,t)=>a+t[h+1],0);
                const i=16*h+2*c,a=BigInt(P.prior[i]+active[i]),d=BigInt(12+active[i]+active[i+1]);
                const D=d*BigInt(16+n)*BigInt(24+m);
                const N=24n*(16n*a+d*BigInt(s))+BigInt(r)*d*BigInt(16+n);
                assert(N>0n&&N<D,"mass");
                return Math.max(1,Number((N<<32n)/D));
            });
        });
    }
    function measure(q,v) {
        return [0,1].map(h=>{
            let n=0,yes=0,brier=0,nll=0,miss=0;
            const bins=Array(10).fill(0);
            let cond=0,mean=0;
            for(let i=0;i<32;i++){
                const p=q[i][h]/4294967296,t=v[i][0],x=v[i][h+1];
                n+=t;yes+=x;miss+=p>=.5?t-x:x;
                nll-=x*Math.log(p)+(t-x)*Math.log1p(-p);
                brier+=x*(1-p)**2+(t-x)*p*p;
                cond+=Math.abs(t*p-x);mean+=t*p-x;
                bins[Math.floor(10*p)]+=t*p-x;
            }
            assert(n>0,"empty");
            const avg=a=>Number((a/n).toFixed(12));
            return {n,yes,nll:avg(nll),brier:avg(brier),ece:avg(bins.reduce((a,x)=>a+Math.abs(x),0)),
                miss,context:avg(cond),bias:avg(mean)};
        });
    }
    return {blank,verify,build,merge,edit,table,measure,vector};
}
if(typeof module!=="undefined")module.exports=loop;
