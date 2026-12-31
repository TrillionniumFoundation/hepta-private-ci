"use strict";
// A direct pair-distance oracle and an independent view of input folding without labels.
function distanceTest(sha){
    const rows=[];
    for(let origin=0;origin<64;origin++){
        let grid=Array(64).fill(15);grid[origin]=0;
        for(let r=0;r<3;r++){
            const previous=grid.slice();
            for(let j=0;j<64;j++){
                const x=j%8,y=Math.trunc(j/8);
                for(let a of [-1,0,1])for(let b of [-1,0,1]){
                    if(!a&&!b||a+x<0||a+x>=8||y+b<0||y+b>=8)continue;
                    grid[j]=Math.min(grid[j],previous[j+a+b*8]+(a&&b?7:5));
                }
            }
        }
        for(let j=0;j<64;j++){
            const dx=Math.abs(origin%8-j%8),dy=Math.abs(Math.trunc(origin/8)-Math.trunc(j/8));
            if(grid[j]!==Math.min(15,5*Math.max(dx,dy)+2*Math.min(dx,dy)))throw Error("metric");
        }
        rows.push(grid);
    }
    return {pairs:4096,distance:sha(JSON.stringify(rows))};
}
function fold(raw,mode,git,sha){
    if(!["--sem","--usps"].includes(mode))throw Error("mode");
    const sem=mode==="--sem";
    const expected=sem?"b0b2d77bfc1d82c1b127306dc5f917479c65bd4b":"23735506553880da7c509fbf31e833fcdb11f082";
    const n=sem?1593:2007,domain=sem?"semcard.v1/image/":"inkshift.v1/image/";
    if(git(raw)!==expected)throw Error("bytes");
    let s="";
    for(let j=0;j<raw.length;j+=8192)s+=String.fromCharCode(...raw.subarray(j,j+8192));
    const lines=s.trimEnd().split(/\r?\n/);
    if(lines.length!==n)throw Error("count");
    const order=lines.map((_,i)=>[sha(domain+i),i]).sort().map(x=>x[1]);
    const packet=new Uint8Array(n*64),distinct=new Set();
    for(const [index,i] of order.entries()){
        const row=lines[i].trim().split(/\s+/);
        if(row.length!==(sem?266:257))throw Error("columns");
        const ink=Array(64).fill(0);
        for(let k=0;k<256;k++){
            const v=Number(row[k+(sem?0:1)]);
            if(!Number.isFinite(v)||v< -1||v>1||sem&&(v!==0&&v!==1))throw Error("value");
            const million=Math.round(v*1e6);
            if(Math.abs(v*1e6-million)>.00001)throw Error("precision");
            ink[(k>>5)*8+((k&15)>>1)]+=sem?4*million:2*(million+1e6);
        }
        const result=ink.map(m=>{
            const i=Math.trunc(m/1e6),f=m%1e6;
            return i+Number(f>500000||f===500000&&i%2===1);
        });
        packet.set(result,index*64);distinct.add(result.join(","));
    }
    return {n,bytes:packet.length,distinct:distinct.size,signal:sha(packet)};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const git=x=>crypto.createHash("sha1").update("blob "+x.length+"\0").update(x).digest("hex");
    if(process.argv[2]==="--selftest")console.log(JSON.stringify(distanceTest(sha)));
    else console.log(JSON.stringify(fold(fs.readFileSync(0),process.argv[2],git,sha)));
}
