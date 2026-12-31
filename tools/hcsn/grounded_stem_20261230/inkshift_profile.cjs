"use strict";
// Post-score descriptive audit. It creates no training split, prediction, parameter or action.
function corpus(raw,mode,git,sha){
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
    const labels=order.map(j=>{const values=lines[j].trim().split(/\s+/);return sem?values.slice(256).map(Number).indexOf(1):Number(values[0])});
    return {n,packet,labels,signal:sha(packet)};
}

function gallery(p,a,b){
    const rows=[],labels=[],seen=new Set();
    for(const [k,forms] of p.styles.entries()){
        const styles=[[a.points[k]]];
        if(b.strokes[k])styles.push(b.strokes[k]);
        for(const line of forms)styles.push(line.split("/").map(s=>s.split(" ").map(v=>[+v[0]/9,+v[1]/9])));
        for(const style of styles){
            const all=style.flat(),xs=all.map(v=>v[0]),ys=all.map(v=>v[1]),left=Math.min(...xs),low=Math.min(...ys);
            const width=Math.max(...xs)-left,height=Math.max(...ys)-low;
            const normal=([x,y])=>[(x-left-.5*width)/(width||1),(y-low-.5*height)/height];
            const lines=style.map(s=>s.map(normal));
            for(const w of p.widths)for(const slant of p.slants)for(const rad of p.radii)for(const skew of p.row_skew){
                const bits=new Uint8Array(1024),row=new Uint8Array(64);
                for(const segment of lines){
                    const z=segment.map(([x,y])=>[4+(w*x+slant*y)*(8.2-2*rad),4-(y+skew*x)*(8.2-2*rad)]);
                    for(let i=1;i<z.length;i++){
                        const [u,v]=z[i-1],[r,s]=z[i],dx=r-u,dy=s-v,den=dx*dx+dy*dy;
                        for(let y=0;y<32;y++){
                            const oy=(y+.5)/4-v;
                            if(oy<Math.min(0,dy)-rad||oy>Math.max(0,dy)+rad)continue;
                            for(let x=0;x<32;x++){
                                const pos=y*32+x;
                                if(bits[pos])continue;
                                const ox=(x+.5)/4-u,t=Math.max(0,Math.min(1,(ox*dx+oy*dy)/den));
                                if((ox-t*dx)**2+(oy-t*dy)**2<=rad*rad){
                                    bits[pos]=1;row[(y>>2)*8+(x>>2)]++;
                                }
                            }
                        }
                    }
                }
                const key=k+"_"+row.join(",");
                if(!seen.has(key)){seen.add(key);labels.push(k);rows.push(...row)}
            }
        }
    }
    if(labels.length!==2648)throw Error("gallery");
    return {packet:Uint8Array.from(rows),labels,n:labels.length};
}

function neighbors(a,b){
    // Auxiliary L1 diagnostic, evaluated only after the original programs have been scored.
    // For each query, compare the nearest same-label and nearest different-label image.
    const x=a.packet,y=b.packet,p=a.labels,q=b.labels,rows=[];
    for(let i=0;i<p.length;i++){
        const u=i*64;
        let match=2048,alternative=2048;
        for(let j=0;j<q.length;j++){
            if(a===b&&i===j)continue;
            const v=j*64,same=p[i]===q[j],limit=same?match:alternative;
            let d=0;
            for(let z=0;z<64&&d<limit;z+=4){
                const m=u+z,n=v+z;
                d+=Math.abs(x[m]-y[n])+Math.abs(x[m+1]-y[n+1])+Math.abs(x[m+2]-y[n+2])+Math.abs(x[m+3]-y[n+3]);
            }
            if(same)match=Math.min(match,d);
            else alternative=Math.min(alternative,d);
        }
        rows.push([match,alternative]);
    }
    return rows;
}

function describe(row){
    let area=0,xx=0,yy=0,x=0,y=0,xy=0,solid=0;
    for(let i=0;i<64;i++){
        const u=i%8,v=i>>3,w=row[i];
        x+=w*u;y+=w*v;xx+=w*u*u;yy+=w*v*v;xy+=w*u*v;area+=w;solid+=Number(w>=8);
    }
    if(area===0)throw Error("blank");
    const cx=x/area,cy=y/area,vx=xx/area-cx*cx,vy=yy/area-cy*cy,cov=xy/area-cx*cy;
    const clip=(v,a,b)=>Math.max(a,Math.min(v,b)),shear=clip(.5*cov/Math.max(vy,.25),-.25,.25);
    const xs=Math.sqrt(Math.max(0,vx-2*shear*cov+shear*shear*vy)),ys=Math.sqrt(vy);
    const sx=clip(1.6/Math.max(xs,.25),.72,1.12),sy=clip(2.15/Math.max(ys,.25),.90,1.12);
    const at=(u,v)=>u<0||v<0||u>7||v>7?0:row[v*8+u];
    const adjusted=[];
    for(let i=0;i<64;i++){
        const dy=((i>>3)-3.5)/sy,v=cy+dy,u=cx+(i%8-3.5)/sx+shear*dy;
        const a=Math.floor(u),b=Math.floor(v),f=u-a,g=v-b;
        adjusted.push((1-g)*((1-f)*at(a,b)+f*at(a+1,b))+g*((1-f)*at(a,b+1)+f*at(a+1,b+1)));
    }
    const massAfter=adjusted.reduce((u,v)=>u+v,0);
    const mask=arr=>Array.from(arr,v=>+(v>=8)).join("");
    const occupancy=row=>Array.from({length:8},(_,j)=>{
        let horizontal=0,vertical=0;
        for(let k=0;k<8;k++){horizontal+=+(row[j*8+k]>=8);vertical+=+(row[k*8+j]>=8)}
        return ""+horizontal+vertical;
    }).join("");
    return {uncertain:adjusted.some(v=>Math.abs(v-8)<1e-8),codes:{pixels:row.join(","),mask:mask(row),projection:occupancy(row),
                   moments:[area,x,y,xx,yy,xy].join(","),registeredMask:mask(adjusted)},
            value:{mass:area/16,solid,cx,cy,centerOffset:Math.hypot(cx-3.5,cy-3.5),width:xs,height:ys,
                   absoluteShear:Math.abs(shear),sx,sy,massRatio:massAfter/area},
            conditions:{compressedX:sx<1,stretchedX:sx>1,clampedX:sx===.72||sx===1.12,
                        compressedY:sy<1,stretchedY:sy>1,clampedY:sy===.90||sy===1.12,clampedShear:Math.abs(shear)===.25}};
}
function describeAll(x){
    return x.labels.map((_,i)=>describe(x.packet.subarray(i*64,(i+1)*64)));
}
function bound(codes,labels){
    const groups=new Map();
    codes.forEach((code,i)=>{
        if(!groups.has(code))groups.set(code,Array(10).fill(0));
        groups.get(code)[labels[i]]++;
    });
    let mixed=0,best=0;
    for(const counts of groups.values()){
        best+=Math.max(...counts);
        mixed+=Number(counts.filter(x=>x).length>1);
    }
    return {classes:groups.size,mixed,best};
}

function summary(values){
    const low=values.slice().sort((x,y)=>x-y);
    if(!low.length)return null;
    return {mean:Number((low.reduce((a,b)=>a+b,0)/low.length).toFixed(6)),
            quantiles:[.1,.5,.9].map(p=>Number(low[Math.floor((low.length-1)*p)].toFixed(6)))};
}
function featureStats(rows,labels){
    const stats={n:rows.length,bounds:{},columns:{},counts:{}};
    for(const k in rows[0].codes)stats.bounds[k]=bound(rows.map(r=>r.codes[k]),labels);
    stats.uncertain=rows.filter(r=>r.uncertain).length;
    const safer=rows.map((r,i)=>r.uncertain?"uncertain-"+i:r.codes.registeredMask);
    stats.bounds.thresholdConservative=bound(safer,labels);
    for(const k in rows[0].value)stats.columns[k]=summary(rows.map(r=>r.value[k]));
    for(const k in rows[0].conditions)stats.counts[k]=rows.filter(r=>r.conditions[k]).length;
    return stats;
}
function scores(data,labels){
    const a=data.profiles.always;
    const compare=(x,y,indices)=>{
        const first=new Set(a[x].failure_positions),second=new Set(a[y].failure_positions);
        if(a[x].refused||a[y].refused)throw Error("always is not fully covered");
        let won=0,lost=0;
        for(const j of indices){won+=Number(first.has(j)&&!second.has(j));lost+=Number(!first.has(j)&&second.has(j))}
        return [won,lost];
    };
    const indices=labels.map((_,i)=>i),table={};
    for(const [k,r] of Object.entries(a)){
        let ceiling=0,macro=0;const hits=[],columns=[];
        const errors=new Set(r.failure_positions);
        const yes=Array(10).fill(0),count=Array(10).fill(0);
        for(let i=0;i<labels.length;i++){
            if(!errors.has(i))yes[labels[i]]++;
            count[labels[i]]++;
        }
        for(let d=0;d<10;d++){
            const row=r.confusion[d],n=row.reduce((s,x)=>s+x,0);
            if(row[d]!==yes[d]||n!==count[d]||row[10]!==0)throw Error("class");
            hits.push(row[d]);macro+=row[d]/(10*n);
            const maximum=Math.max(...r.confusion.map(z=>z[d]));
            columns.push(maximum);
            ceiling+=maximum;
        }
        const gain=indices.filter(i=>a.base.failure_positions.includes(i)&&!errors.has(i));
        const loss=indices.filter(i=>!a.base.failure_positions.includes(i)&&errors.has(i));
        if(JSON.stringify([gain,loss])!==JSON.stringify([r.gains,r.losses])||
           yes.reduce((x,y)=>x+y)!==r.correct||r.correct+r.errors!==labels.length)throw Error("transition");
        table[k]={n:r.correct,macro:Number(macro.toFixed(8)),ceiling,hits,columns,contrast:compare("base",k,indices)};
    }
    return {compare,table};
}
function inspectInputs(corpus,gallery,other,raw,anchors,sha,ready){
    const rows=describeAll(corpus),labels=corpus.labels;
    if(corpus.signal!==raw.signal||corpus.signal!==anchors.signal||anchors.prediction!==raw.anchor||
       raw.n!==corpus.n||anchors.vm.rank!==4*corpus.n||anchors.gallery!==gallery.n)throw Error("receipt");
    const {compare,table}=scores(raw,labels),fail=new Set(raw.profiles.always.base.failure_positions);
    const inputs=featureStats(rows,labels);
    const matrix=ready||{manual:neighbors(corpus,gallery),local:neighbors(corpus,corpus),external:neighbors(corpus,other)};
    function section(idx){
        let ambiguous=0,gap=0,covered=0,unresolved=0,nearer=0,errors=0;
        for(const i of idx){
            const [m,r]=matrix.manual[i],[s,t]=matrix.local[i],[u,v]=matrix.external[i];
            const e=fail.has(i);
            errors+=Number(e);nearer+=Number(u<m);
            if(e){
                if(s>=t)ambiguous++;
                else if(m>=r&&s<m)gap++;
                else if(m<r)covered++;
                else unresolved++;
            }
        }
        if(ambiguous+gap+covered+unresolved!==errors)throw Error("partition");
        const pairs={};
        for(const k of ["manual","external","local"]){
            const v=matrix[k];
            pairs[k]={same:summary(idx.map(i=>v[i][0])),other:summary(idx.map(i=>v[i][1])),
                     margin:summary(idx.map(i=>v[i][1]-v[i][0]))};
        }
        return {n:idx.length,errors,ambiguous,gap,covered,unresolved,nearer,pairs,
                align:compare("base","align",idx),morph:compare("base","morph",idx),
                alignWithMorph:compare("morph","joint",idx),joint:compare("base","joint",idx)};
    }
    const ids=labels.map((_,i)=>i),all=section(ids),byDigit=[],geometry={};
    for(let d=0;d<10;d++){
        const keys=ids.filter(i=>labels[i]===d);
        byDigit.push({...section(keys),width:summary(keys.map(i=>rows[i].value.width)),
                      height:summary(keys.map(i=>rows[i].value.height)),
                      offset:summary(keys.map(i=>rows[i].value.centerOffset))});
    }
    for(const name of Object.keys(rows[0].conditions)){
        const group=ids.filter(i=>rows[i].conditions[name]);
        geometry[name]={n:group.length,align:compare("base","align",group),
                        alignWithMorph:compare("morph","joint",group)};
    }
    return {inputs,table,all,byDigit,geometry};
}

function analyze(sem,usps,styles,base,extra,rated,seals,sha,git){
    const hand=gallery(styles,base,extra);
    const a=corpus(sem,"--sem",git,sha),b=corpus(usps,"--usps",git,sha);
    if(sha(hand.packet)!=="6c53fe47da27854c7ef661509b1240a20d406f5a7d670d25987aac5ee852e464")throw Error("manual bank");
    const rows=describeAll(hand),raw=new Set();
    for(const data of [a,b])for(let i=0;i<data.n;i++)raw.add(data.packet.subarray(i*64,i*64+64).join(","));
    if(raw.size!==a.n+b.n)throw Error("expected distinct original images");
    return {hand:featureStats(rows,hand.labels),
            sem:inspectInputs(a,hand,b,rated.sem,seals.sem,sha),
            usps:inspectInputs(b,hand,a,rated.usps,seals.usps,sha)};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const git=x=>crypto.createHash("sha1").update("blob "+x.length+"\0").update(x).digest("hex");
    const json=file=>JSON.parse(fs.readFileSync(path.join(__dirname,file),"utf8"));
    if(process.argv.length!==4)throw Error("expected semeion.data (CRLF) and zip.test");
    const [x,y]=process.argv.slice(2).map(file=>new Uint8Array(fs.readFileSync(file)));
    const result=analyze(x,y,json("optical_weights.json"),json("pen_motion_weights.json"),
                         json("pen_motion_v2_weights.json"),json("inkshift_rated.json"),
                         json("inkshift_seal.json"),sha,git);
    console.log(JSON.stringify(result));
}
