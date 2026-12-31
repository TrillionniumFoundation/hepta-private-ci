"use strict";
// Metadata only. Do not copy paths, speaker IDs or input recordings to the model.
const WORDS="zero one two three four five six seven eight nine cancel no stop undo ok left rotate down".split(" ");
const CSV={
    train:"7815568647666a52f0788cf9afe0215e680caee07e981d3fdf5c2bae023355e7",
    val:"a09fe054d420050a3ea1d90bda7477f3ce599f9830d960542f98bee3de8c513c",
    test:"d1d401e2c99240ca254796e07fda9fdc948cf46ee98bf842972dbb12e7c28144"
};
const TREES={
    "cancel": "df02f9223fe6ea0795f05e16dd7a55eda9ecb74a",
    "eight": "7f94ea84bdf3bffdee436f31811e5e31b88da71b",
    "five": "86008eb2101a7e828c6f32be719d81e7ce839b19",
    "four": "9891c4cfaf29021b07eb290cf87247b6f8561dc9",
    "nine": "acffd113346546c0b428858f5f0b66e33bdf5a33",
    "no": "2541e51e7f39113bd8ef3d2b6bbc97ba5eda7982",
    "one": "37ec1a3c44426fdb3d9ba1b25c2c57e66cef1a00",
    "seven": "f510eaf9ec002f5529a1c8c5db0c29694885d34a",
    "six": "2a00e9a955babeaf57fd06add114f63fffee2d59",
    "stop": "84ebaf67d654746494805b95a57d55f13bc306eb",
    "three": "a5a667c5084ca8fbfc3e7d75eecea097f671142e",
    "two": "4c6d0d77afebe5e0003d966297d45d93f7c27d68",
    "undo": "e3659b1b4e01081f8b239d55c0d8d034358c0075",
    "zero": "c21203b783d2d4433566b5de94ff0c59d1ee7814",
    "down": "32cd108e7e78cd6d44c5da3383319a84fb820d07",
    "left": "6209cb5cf39da1cc10e2e8fc256d0d5d927f5c95",
    "ok": "130b89be188e66069fbf6044c6535c902cc425c0",
    "rotate": "e2fa58cbacc26f7b27328109e7c04c3f32e76aa4"
};
function check(b,why){if(!b)throw Error(why)}
function select(csv,byWord,old,sha){
    check(sha(old)==="68b22abc9596d4f9c4a77283fb65e5e93088a5967fe7aa5709edb9577c165942","reference");
    const indices={},all=new Set(),members=new Map(),entries=new Map();
    for(const word of WORDS){
        const t=byWord[word];
        check(!t.truncated&&t.sha===TREES[word]&&t.tree.length===300,"tree");
        for(const file of t.tree){
            check(file.size===32044&&file.type==="blob","recording");
            entries.set("dataset/"+word+"/"+file.path,file.sha);
        }
    }
    for(const split of ["train","val","test"]){
        check(sha(csv[split])===CSV[split],"CSV");
        const lines=csv[split].trimEnd().split(/\r?\n/);
        check(lines.shift()==="file,class","header");
        const speakers=new Set();
        for(const line of lines){
            const found=/^(dataset\/([a-z ]+)\/(\d{8})_NO_(\d\d)\.wav),\2$/.exec(line);
            check(found,"record");
            const [,path,word,person,take]=found;
            check(!all.has(path)&&+take>=1&&+take<=10,"duplicate row");
            all.add(path);
            speakers.add(person);
            if(!members.has(person))members.set(person,new Map());
            if(WORDS.includes(word)){
                check(entries.has(path),"membership");
                members.get(person).set(word+"-"+(+take),entries.get(path));
            }
        }
        check(speakers.size===(split==="train"?18:6)&&lines.length===400*speakers.size,"split");
        indices[split]=[...speakers].map(x=>[sha("sayroute.v1/group/"+x),x]).sort().map(x=>x[1]);
    }
    check(all.size===12000&&members.size===30&&[...members.values()].every(x=>x.size===180),"partition");
    const ref=JSON.parse(old),calibration=[],exam=[];
    const teachers=indices.train.slice(0,6);
    function add(list,person,identity,code,take,kind){
        const id=members.get(identity).get(WORDS[code]+"-"+take);
        list.push({kind,group:person,label:kind==="cal"||kind==="digit"?code:null,sha:id,size:32044});
    }
    for(const [j,i] of [[0,10],[10,14]])teachers.forEach((g,p)=>{
        for(let k=j;k<i;k++)for(const t of [2,7])add(calibration,p,g,k,t,"cal");
    });
    indices.val.forEach((g,p)=>{
        for(let k=0;k<18;k++)add(exam,p+6,g,k,4,k<10?"digit":k<14?"known":"novel");
    });
    const prior=new Set(ref.rows.map(r=>r.sha));
    const union=calibration.concat(exam);
    check(calibration.length===168&&exam.length===108&&new Set(union.map(r=>r.sha)).size===276,"size");
    check(union.every((r,i)=>i<60?r.sha===ref.rows[i].sha:!prior.has(r.sha)),"historical overlap");
    return {schema:"saycomp.1",repo:ref.repo,ref:ref.ref,order:"saycomp.v1/test/",calibration,exam};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=k=>fs.readFileSync(path.join(process.argv[2],k),"utf8");
    const trees=Object.fromEntries(WORDS.map(w=>[w,JSON.parse(read(w+".json"))]));
    const csv=Object.fromEntries(Object.keys(CSV).map(s=>[s,read(s+".csv")]));
    const old=fs.readFileSync(path.join(__dirname,"sayroute_panel.json"),"utf8");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    console.log(JSON.stringify(select(csv,trees,old,sha)));
}
