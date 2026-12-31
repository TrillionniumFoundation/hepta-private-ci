"use strict";
const fs=require("node:fs"),a=require("node:assert/strict"),c=require("node:crypto");
function check(r,p,chosen){
  a.equal(r.parent,require("./timed_cell.json").output);
  a.equal(r.protected,1017*1024);
  a.equal(r.points,p.trainEvents);
  a.equal(r.restored,17);
  a.equal(r.steps.length,17);
  a.equal(r.steps.reduce((s,v)=>s+v.writes,0),r.wrote);
  a.equal(new Set(r.steps.map(s=>s.pin)).size,17);
  for(const s of r.steps)a.ok(s.err<.25 && /^[a-f0-9]{64}$/.test(s.pin));
  const sha=z=>c.createHash("sha256").update(JSON.stringify(z)).digest("hex");
  const fields=["adaptive","carry","fixed8","fixed24","fixed72"];
  for(const k of fields)a.equal(sha(p.forecasts[k]),r.forecasts[k],k);
  a.equal(sha(p.trace.map(z=>({weights:z.weights,picks:z.picks}))),r.trace);
  a.equal(sha(p.forecasts[chosen]),r.readout);
  a.equal(r.controller.good,1104);
  a.equal(r.controller.denied,12);
  a.equal(r.policy.success,128);
  return {points:r.points,versions:r.steps.length,written:r.wrote,tables:fields.length,returned:chosen};
}
module.exports={check};
if(require.main===module){
  const z=require("./abc_fit_plan.json");
  a.equal(z.accepted,false);
  console.log(JSON.stringify(check(require("./abc_transfer.json"),z,"U")));
}
