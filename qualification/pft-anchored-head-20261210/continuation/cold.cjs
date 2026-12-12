"use strict";
const {sha256,utf8}=require("./arrays.cjs");
function requireTrue(ok,where){if(!ok)throw Error(where)}
function audit(read){
 const file=k=>JSON.parse(read(k,false)),digest=k=>sha256(utf8(read(k,false)));
 const fits=[0,1].map(i=>file("peer"+i+"-fit.json")),colds=[0,1].map(i=>file("peer"+i+"-cold.json"));
 const all=file("verified.json"),judge=file("posthoc/judge.json"),fresh=file("fresh_judge.json");
 const b=read("posthoc/delta.npy",true),archive=sha256(b),v=new DataView(b.buffer,b.byteOffset,b.byteLength);
 const size=512*2048*4;
 const header=String.fromCharCode(...b.slice(0,128));
 requireTrue(archive==="86c7f5b8d8ce1bd25ccffc408493101b089c8d303a1f98655610b10c36f334ba"&&
    b.length===size+128&&header.includes("(512, 2048)")&&header.includes("'<f4'")&&header.includes("False"),"source archive");
 const data=b.slice(128),raw=sha256(data),delta=new Float64Array(size/4);
 for(let i=0;i<delta.length;i++)delta[i]=v.getFloat32(128+i*4,true);
 const tx=[];
 for(const pair of [fits,colds]){
   requireTrue(pair[0].hostname!==pair[1].hostname&&pair[0].boot_id_sha256!==pair[1].boot_id_sha256,"receipts");
   for(let i=0;i<2;i++){
     const a=pair[i].wire,z=pair[1-i].wire;
     requireTrue(a.sha_sent===z.sha_received&&a.sent_frame_bytes===z.received_frame_bytes&&
        a.frames.length===z.frames.length&&a.frames.reduce((s,x)=>s+x.sent_frame,0)===a.sent_frame_bytes,"totals");
     a.frames.forEach((x,j)=>{
       const y=z.frames[j];
       requireTrue(x.name===y.name&&x.sent_frame===y.received_frame&&x.sent_payload_sha256===y.received_payload_sha256,"frame");
     });
   }
   tx.push(pair[0].wire.sent_frame_bytes+pair[1].wire.sent_frame_bytes);
 }
 const peer=digest("peer.py"),shards=[];
 for(let i=0;i<2;i++){
   const f=fits[i],c=colds[i];
   requireTrue(c.fitted_process_pid===f.pid&&f.pid!==c.pid&&f.source_sha256===peer&&c.source_sha256===peer,"process");
   requireTrue(f.row_information.count===1536&&f.row_information.first===1536*i&&f.scale_count_positive===3072&&
       f.scale_equation_relative_residual<1e-12&&f.local_archive_sha256===all.source_acquisition.local_npz_sha256[i],"fit");
   requireTrue(c.full_npy_sha256===archive&&c.full_array_sha256===raw&&f.own_shard_input_columns.join()===[1024*i,1024*(i+1)].join(),"array");
   const out=new Uint8Array(128+size/2);
   out.set(b.slice(0,128));
   const at=header.indexOf("2048");
   out.set(utf8("1024"),at);
   for(let j=0;j<512;j++){
     const start=(j*2048+i*1024)*4;
     out.set(data.subarray(start,start+4096),128+j*4096);
   }
   const shard=sha256(out);
   requireTrue(shard===f.own_npy_sha256&&shard===c.own_file_sha256,"local cold bytes");
   requireTrue(sha256(out.slice(128))===c.wire.frames[0].sent_payload_sha256,"raw exchange");
   shards.push(shard);
 }
 requireTrue(fits[0].local_candidate_sha256_raw!==fits[1].local_candidate_sha256_raw&&
    all.fit_sent_bytes_sum===tx[0]&&all.cold_sent_bytes_sum===tx[1]&&all.assembled_peer_npy_sha256===archive,"independent");
 requireTrue(judge.delta_sha256===archive&&JSON.stringify(judge.held)===JSON.stringify(all.judged.held)&&
    fresh.assembled_delta_sha256===archive&&fresh.source_sha256===digest("fresh_judge.py")&&fresh.vocab===50304,"judge");
 return {delta,evidence:{raw,archive,shards,tx,independentFitsHaveDifferentHashes:true,
    archivedJudge:{centered:judge.centered_field_relative,raw:judge.raw_field_relative,held:judge.held,fresh:fresh.metrics.all},
    newModelForwards:0}};
}
module.exports=audit;
if(require.main===module){
 const fs=require("fs");
 const x=audit((s,b)=>b?Uint8Array.from(fs.readFileSync(process.argv[2]+"/"+s)):fs.readFileSync(process.argv[2]+"/"+s,"utf8"));
 console.log(JSON.stringify(x.evidence,null,2));
}
