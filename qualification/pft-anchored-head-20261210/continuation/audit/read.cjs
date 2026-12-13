"use strict";
// Read fixed public observations only. No network or model call.
const fixtureHashes = {
  "gate": "b9b009eea5bed8c444a2ef064ac2455d16b7e3f051319d96be0d2f36f58c2eda",
  "start": "b5d5287d22e4bdf02fe6edaa90209f66caef3d171cdb0960cd619c4c13594c2d",
  "next0": "e2acffb1cbed06efb3981cabfa795eb651f509d8b7dd586fefe28d4802c199ea",
  "next1": "bc83f5485c5209ef490c1ba1edb6e38f382d5cc430d5088f56cb87397ec0272a",
  "preprocess": "d0ec555b5bdf3f2d2663f5762d44a08d7abce5ea644ca376eece5ae929b59d60",
  "start_alt": "2882dab10eb91a3167e3bffd04da7e3dd5490a5f7de2164824297c165c84861c"
};
const base = "inverse_observations_61a4/endpoint_margin_20261202/";
const auxiliary = [
  ["boundary_study_6c8f/head_inverse/verification/panel.npz",
    "6a684588d3fdc70e4a7d09ba65b3de63c1813e6e50ae3bde40530dab65952aad",
    [["H",768,"81433bdc6c53615a973aa12e0181bf97d7b5d2ee5c4e6623e375bb76bd3874ba"]]],
  ["sampled_2a50/continued_c1ed/head_fiber/70m/hidden.npz",
    "3bc45c22d14830ebe3d3af5c4c9e85e795c049615a44f67450e0dec9525fd93c",
    [["h",17,"316115d958a8db06fd85f3f59db52947678c77f13704c477bf212af1320d0994"],
     ["probe",1,"c9c85057a9cd85d282b215133a5d18d902149d9b344dfb35f9c73633caaf386f"]]],
  ["boundary_study_6c8f/natural_probe/regression_panel.npz",
    "d06846a9da45a8080c4e6868445e5c444ab28319c6e04782e43dc564f3320e21",
    [["H",4608,"d2c0cc6784002bebaabb064c706189a3034fbc216874e5ac780868e6e4d959b0"]]]
];

function check(ok, why) { if (!ok) throw Error(why); }

function panels(read, unzip, sha) {
  return auxiliary.flatMap(([path, hash, members]) => {
    const b = read(path);
    check(sha(b) === hash, path);
    const files = unzip(b);
    return members.map(([name, n, digest]) => {
      const file = files[name + ".npy"];
      const view = new DataView(file.buffer, file.byteOffset, file.byteLength);
      const offset = 10 + view.getUint16(8, true);
      const hdr = String.fromCharCode(...file.slice(0, offset));
      const shape = n === 1 ? "(512,)" : "(" + n + ", 512)";
      check(file[6] === 1 && hdr.includes("'<f4'") && hdr.includes(shape) &&
        hdr.includes("'fortran_order': False") && file.length === offset + 2048 * n, "shape");
      check(sha(file.subarray(offset)) === digest, "hidden digest");
      return Array.from({length:n}, (_, i) => {
        const h = new Float32Array(512);
        for (let j=0; j<512; ++j) h[j] = view.getFloat32(offset+2048*i+4*j, true);
        check(h.every(Number.isFinite), "non-finite hidden state");
        return h;
      });
    });
  });
}

function combine(a, g, meta, old, ext, json, sha) {
  let p=0;
  const groups = meta.targets.map(tokens => tokens.map(() => p++));
  const first = groups.map(x => x[0]);
  check(p===61 && groups.length===16 && g.h.length===207 && a.h.length===85, "endpoints");
  check(a.h.slice(0,61).every((x,i) => x.every((v,j) => v===g.h[i][j])), "source overlap");
  const fixtures = ["gate","start","next0","next1","start_alt"].map(k=>json[k]);
  const pre = json.preprocess;
  const blocks = fixtures.map(h => {
    const bytes=new Uint8Array(8*h.weights.length), d=new DataView(bytes.buffer);
    h.weights.forEach((v,j)=>d.setBigInt64(8*j, BigInt(v), false));
    check(sha(bytes)===h.sha && h.scale===1 && h.cols===512 &&
      h.weights.length===(h.actions+2)*513 && h.weights.slice(512*h.actions).every(v=>v===0) &&
      h.weights.every(v => Number.isSafeInteger(v) && Math.abs(v)<=2**27), "Q24 block");
    return Array.from({length:h.actions},(_,j)=>h.weights.slice(512*j,512*(j+1)));
  });
  const heads = [[0],[1],[2,3],[4]].map((ix,k)=>{
    const labels=ix.flatMap(i=>fixtures[i].labels), ref=pre[k===3?1:k];
    check(labels.length===ref.labels.length && labels.every((v,j)=>v===ref.labels[j]), "action order");
    return {W:ix.flatMap(i=>blocks[i]),labels,mu:ref.mu,s:ref.s};
  });
  return {a,g,groups,first,old,ext,heads,fixtures};
}

function load(root) {
  const fs=require("node:fs"), path=require("node:path");
  const {sha256,unzip}=require("../arrays.cjs");
  const read=file=>Uint8Array.from(fs.readFileSync(path.join(root,file)));
  const dirs=[base+"data/",base+"generalization/data/"];
  const [,a,g,meta]=require("../cached.cjs").inputs(
    ...dirs.map(x=>read(x+"cache.npz")),
    ...dirs.map(x=>fs.readFileSync(path.join(root,x+"acquisition.json"),"utf8")));
  const old=require("../hidden.cjs").readNeg(read("endpoint_decisions_dacb/peers/field-states.npz"));
  const json={};
  for (const [key,digest] of Object.entries(fixtureHashes)) {
    const b=fs.readFileSync(path.join(__dirname,"../hepta-parity",key+".json"));
    check(sha256(b)===digest, key);
    json[key]=JSON.parse(b.toString("utf8"));
  }
  return combine(a,g,meta,old,panels(read,unzip,sha256),json,sha256);
}
module.exports={load,combine,panels,fixtureHashes};
