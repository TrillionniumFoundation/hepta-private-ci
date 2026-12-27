"use strict";

function verify(lib) {
    const {table,index,split,upward,downward}=lib;
    const t=table();
    function expect(ok) {if(!ok) throw new Error("rank comparison");}
    function bad(f) {let rejected=false;try{f();}catch{rejected=true;}expect(rejected);}
    let subcases=0;
    for(let d=1;d<=6;d++) for(let b=0;b<=8;b++) {
        let count=0;
        function walk(row,room) {
            if(row.length===d) {
                const code=index(t,row,b);
                expect(String(split(t,code,d,b))===String(row));
                count++;return;
            }
            for(let j=0;j<=room;j++)walk([...row,j],room-j);
        }
        walk([],b);
        expect(count===t[(b+d)*10+d]);
        subcases+=count;
    }
    let state=19271;
    function random(n) {
        state=state*48271%2147483647; // Test data only.
        return state%n;
    }
    const rows={};
    for(const n of [8,32]) {
        const c=upward(n,t);
        const largest=t[(c.maxQ+9)*10+9]-1;
        expect(index(t,split(t,largest,9,c.maxQ),c.maxQ)===largest);
        const base=n===8?34288:3334308;
        let cases=0,spent=0;
        for(let tag=0;tag<=(n===8?0:9);tag++) {
            const radius=tag===0?base:2439646;
            for(let j=0;j<9;j++)for(const s of [1,-1]) {
                const v=new Int32Array(9);
                v[j]=s*radius;
                if(tag>0)v[tag-1]-=27734490;
                expect(String(c.unpack(c.pack(v)))===String(v));cases++;
            }
            for(let j=0;j<1024;j++) {
                let budget=radius;
                const x=new Int32Array(9);
                for(let i=0;i<9;i++){
                    const z=random(budget+1);
                    budget-=z;
                    x[i]=random(2)?z:-z;
                }
                if(tag)x[tag-1]-=27734490;
                const bytes=c.pack(x);
                const decoded=c.unpack(bytes);
                expect(String(x)===String(decoded));
                expect(String(bytes)===String(c.pack(decoded)));
                const y=decoded.map(v=>Math.min(3320,Math.max(0,v)));
                const packed=downward.pack(y);
                expect(String(y)===String(downward.unpack(packed)));
                spent+=bytes.length+packed.length+38;cases++;
            }
        }
        bad(()=>c.pack(Array(9).fill(base)));
        bad(()=>c.unpack(new Uint8Array(c.byteCount+1)));
        const negzero=new Uint8Array(c.byteCount);
        negzero[0]=n===8?1:16;
        bad(()=>c.unpack(negzero));
        const high=new Uint8Array(c.byteCount);
        high.fill(255,high.length-4);
        bad(()=>c.unpack(high));
        if(n===32) {const b=new Uint8Array(24);b[0]=10;bad(()=>c.unpack(b));}
        const size=(c.byteCount+14+38)*(n-1);
        expect(spent*(n-1)===size*1024*(n===8?1:10));
        rows[n]={cases,lowBits:c.low,quotientLimit:c.maxQ,ranks:largest+1,rankBits:c.rankBits,
                 up:c.byteCount,down:14,wire:size};
    }
    const invalid=new Uint8Array(14);
    invalid[13]=16;
    bad(()=>downward.unpack(invalid));
    bad(()=>downward.pack([3321,0,0,0,0,0,0,0,0]));
    return {subcases,tableBytes:t.byteLength,rows};
}
if(typeof module!=="undefined" && require.main===module)
    console.log(JSON.stringify(verify(require("./rank.cjs"))));
