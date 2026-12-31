"use strict";
// Third implementation of the expected numerical evidence. No XLSX parsing or VM.
const K="947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f";
function ok(condition,reason){if(!condition)throw Error(reason)}
function decode(s){
    let val=0,t=0,out=[];
    for(const ch of s){
        const v="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".indexOf(ch);
        ok(v>=0,"symbols");val=val*64+v;t+=6;
        if(t>=8){t-=8;out.push(val>>>t);val&=(1<<t)-1}
    }
    ok(!t,"alignment");return out;
}
function calculate(raw,sha){
    ok(sha(raw)===K,"packet");
    const {old,patch,lex,queries}=JSON.parse(raw),stream=decode(old),p=decode(patch);
    for(let j=0;j<42;j+=14){
        const pos=p[j]+256*p[j+1];ok(pos===2+j/14,"patch id");
        stream.splice(12*(pos-1),12,...p.slice(j+2,j+14));
    }
    const trace=[],table=[],cities=[],labels=new Map(lex.map(([i,t,c])=>[i,[t,c]]));
    const data=new DataView(new ArrayBuffer(1017*27*4));
    for(let i=0;i<1017;i++){
        let u=0n;for(let j=11;j>=0;j--)u=256n*u+BigInt(stream[i*12+j]);
        const d=[],w=[];let a=0,b=0,c=0,q=0;
        for(let j=0;j<27;j++){
            const r=Number(u%11n);u/=11n;d.push(r);
            data.setFloat32((27*i+j)*4,r,true);
            if(j<24){
                const x=(j+1)%11,y=Math.floor((j+1)/11);
                a+=r;b+=x*r;c+=y*r;q+=(x*x+y*y)*r;
                if(j%3===2)w.push(d[j-2]+11*d[j-1]+121*r);
            }
        }
        ok(!u&&w[0]===i+1&&d[24]===a%11&&d[25]===b%11&&d[26]===c%11,"parity");
        table.push([w,[...d,q%11,(b+c)%11]]);
    }
    function visit(id){
        const [w,d]=table[id-1],j=trace.length%24,e=d.slice();
        e[j]=(e[j]+1)%11;
        trace.push([[id,...e],[j+1,10,...w.slice(1)]]);
        return w;
    }
    function name(id,t){const [kind,label]=labels.get(id);ok(kind===t,"type");return label}
    for(const [i,city] of queries){
        const country=visit(i)[2],row=visit(country);
        cities.push([city,name(country,"country"),name(row[3],"region"),name(row[4],"money")]);
    }
    const form=JSON.stringify,digest=x=>sha(form(x)),sum=row=>row.reduce((x,y)=>x+y,0);
    function plan(rows){
        return [...new Set(rows.map(r=>r[2]))].sort().map(k=>[k,100,100+10*rows.filter(r=>r[2]===k).length]);
    }
    const req=plan(cities),body=rows=>sha(rows.map(r=>r.join(",")+"\n").join(""));
    let detected=0,unknown=0;
    for(let i=0;i<cities.length;i++)for(let j=0;j<i;j++){
        const variant=cities.map(r=>r.slice());
        for(let c=1;c<4;c++)[variant[i][c],variant[j][c]]=[variant[j][c],variant[i][c]];
        ok(form(req)===form(plan(variant)),"total");
        if(body(variant)!==body(cities))detected++;else unknown++;
    }
    const inventory=[0,1,2].map(g=>req.map(([k,x,y])=>[k,x,g===1?y:x,g===1?y-x:0,g]));
    return {
        model:"520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f",
        offset:4*(1024*33+7*1024*1025+2*1024+7),
        weight:sha(new Uint8Array(data.buffer)),packet:K,
        program:"6ceb4e600ce0332e87dccf8f0cd374fbc69f8ebda1d760b833416ce914e4e424",
        trace:sha(trace.map(t=>form(t)+"\n").join("")),calls:trace.length,steps:420*trace.length,
        body:body(cities),plan:digest(req),cityRows:digest(cities),
        ledger:inventory.map(x=>digest(x)),sums:inventory.map(x=>sum(x.map(r=>r[2]))),
        request:req,detected,unknown
    };
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto"),path=require("node:path");
    const raw=fs.readFileSync(path.join(__dirname,"kroute_packet.json"),"ascii");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    console.log(JSON.stringify(calculate(raw,sha)));
}
