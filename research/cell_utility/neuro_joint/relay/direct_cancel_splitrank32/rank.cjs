"use strict";

// All payload arithmetic is nonnegative int32 or signed int32. No BigInt.
function check(p) {
    if (!p) throw new Error("invalid signed count frame");
}
function bits(bytes) {
    let pos=0;
    return {
        write(v,n) {
            check(Number.isInteger(v)&&n>=1&&n<=29&&v>=0&&v<(1<<n));
            while(n) {
                const r=pos&7, k=Math.min(n,8-r);
                bytes[pos>>3]|=(v&((1<<k)-1))<<r;
                pos+=k;v>>>=k;n-=k;
            }
        },
        read(n) {
            let v=0,shift=0;
            while(n) {
                const r=pos&7,k=Math.min(n,8-r);
                v|=((bytes[pos>>3]>>r)&((1<<k)-1))<<shift;
                pos+=k;n-=k;shift+=k;
            }
            return v;
        },
        done() {check(pos===8*bytes.length);}
    };
}
function table() {
    const t=new Int32Array(430);
    t[0]=1;
    for(let i=1;i<=42;i++) {
        t[i*10]=1;
        for(let j=1;j<=9;j++) t[10*i+j]=t[10*(i-1)+j]+t[10*(i-1)+j-1];
    }
    check(t[429]===445891810&&t[349]===52451256);
    return t;
}
function index(t,values,b) {
    let acc=0,k=0;
    for(let i=0;i<values.length;i++){
        k+=values[i];
        check(k<=b&&values[i]>=0);
        acc+=t[(k+i)*10+i+1];
    }
    return acc;
}
function split(t,rank,length,b) {
    check(rank>=0&&rank<t[(b+length)*10+length]);
    let hi=b+length-1;
    const x=new Int32Array(length);
    for(let i=length;i>0;i--) {
        let lo=i-1;
        while(lo<hi) {
            const mid=(lo+hi+1)>>1;
            if(t[10*mid+i]<=rank) lo=mid;
            else hi=mid-1;
        }
        x[i-1]=lo;
        rank-=t[10*lo+i];
        hi=lo-1;
    }
    for(let i=length-1;i>0;i--) x[i]-=x[i-1]+1;
    check(rank===0);
    return x;
}
function upward(n,t) {
    check(n===8||n===32);
    const low=n===8?10:17,rankBits=n===8?29:26;
    const byteCount=n===8?16:24,offset=-27734490;
    function radius(tag) {return n===8?34288:tag===0?3334308:2439646;}
    const maxQ=radius(0)>>low;
    function pack(v) {
        check(v.length===9);
        const bytes=new Uint8Array(byteCount);
        const p=bits(bytes);
        const large=v.findIndex(x=>x< -8388608);
        const tag=n===8?0:large+1;
        if(n===32)p.write(tag,4);
        let limit=radius(tag);
        const high=new Int32Array(9);
        for(let i=0;i<9;i++){
            check(Number.isInteger(v[i])&&Math.abs(v[i])<=30174136);
            const w=v[i]-(i+1===tag?offset:0);
            const a=Math.abs(w);
            limit-=a;check(limit>=0);
            high[i]=a>>low;
            p.write(((a&((1<<low)-1))<<1)+(w<0?1:0),low+1);
        }
        p.write(index(t,high,maxQ),rankBits);p.done();
        return bytes;
    }
    function unpack(v) {
        check(v instanceof Uint8Array&&v.length===byteCount);
        const p=bits(v);
        const tag=n===8?0:p.read(4);
        check(tag<=9);
        let limit=radius(tag);
        const row=new Int32Array(9);
        for(let i=0;i<9;i++) row[i]=p.read(low+1);
        const high=split(t,p.read(rankBits),9,maxQ);
        p.done();
        for(let i=0;i<9;i++){
            const a=(row[i]>>1)+(high[i]<<low);
            const negative=row[i]&1;
            check(!negative||a!==0);
            limit-=a;check(limit>=0);
            row[i]=(negative?-a:a)+(tag===i+1?offset:0);
        }
        return row;
    }
    return {pack,unpack,low,maxQ,rankBits,byteCount};
}
const downward={
    pack(row) {
        check(row.length===9);
        const data=new Uint8Array(14);
        const p=bits(data);
        for(const x of row){check(x<=3320);p.write(x,12);}
        p.write(0,4);p.done();return data;
    },
    unpack(data) {
        check(data instanceof Uint8Array&&data.length===14);
        const p=bits(data);
        const row=new Int32Array(9);
        for(let j=0;j<9;j++){row[j]=p.read(12);check(row[j]<=3320);}
        check(p.read(4)===0);p.done();return row;
    }
};
if(typeof module!=="undefined") module.exports={table,index,split,upward,downward};
