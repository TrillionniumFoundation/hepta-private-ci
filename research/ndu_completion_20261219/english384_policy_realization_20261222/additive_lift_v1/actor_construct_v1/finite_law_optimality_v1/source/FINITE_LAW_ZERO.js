"use strict";
function auditZeroContinuations(A,G,g,z) {
  const {need,read,pack,cmp,zero}=A;
  need(z.complete&&z.first_error===null&&z.choice_rows.length===240&&z.choice_count===240,"zero-continuation saved scope");
  const checked=[],terminals=new Set(),seenChoices=new Set();let visits=0;
  const cap=read(["525","4096"]);
  function suffix(id,depth=0){
    need(++visits<=8192&&depth<=32,"zero continuation audit work");
    const n=g.nodes[id];
    if(n.kind==="terminal"){
      need(n.risk.every(x=>A.equal(read(x),zero)),"zero-risk legal continuation terminal");
      need(cmp(read(n.terminal_cost),cap)<=0,"zero continuation original total fee");
      terminals.add(id);return {end:n.state.t,cost:read(n.terminal_cost),services:0};
    }
    if(n.kind==="choice"){
      const h=n.state.history;
      const action=h.length===1?(h[0]===0?2:1):0;
      need(n.legal[action]===true&&Object.hasOwn(n.actions,String(action)),"legal zero continuation action");
      return suffix(n.actions[String(action)],depth+1);
    }
    const items=n.edges.map(([id])=>suffix(id,depth+1));
    return {end:Math.max(...items.map(x=>x.end)),cost:items.map(x=>x.cost).reduce(A.max),
      services:1+Math.max(...items.map(x=>x.services))};
  }
  for(const row of z.choice_rows){
    const n=g.nodes[row.audit_gid];need(n?.kind==="choice"&&!seenChoices.has(n.id),"unique zero continuation start");
    seenChoices.add(n.id);G.same(row.history,n.state.history,"zero continuation public history");
    need(row.start_t===n.state.t&&row.support_mass===n.support.length,"zero continuation start state");
    const action=n.state.history.length===1?(n.state.history[0]===0?2:1):0;
    need(row.selected_continuation_slot===action,"registered zero continuation selector");
    const result=suffix(n.id);
    need(result.end===row.end_t&&result.end<=9&&result.services===row.remaining_services,"full zero tail clock");
    need(A.equal(result.cost,read(row.maximum_total_terminal_cost)),"full zero tail cost");
    checked.push({gid:n.id,action,remaining_services:result.services,end_t:result.end,max_total_cost:pack(result.cost)});
  }
  G.setSame([...terminals],z.terminal_cells_checked,"all retained zero assessment terminals");
  G.same(z.episode_exponent_cap,["31","32"],"total prefix plus postprefix exponent");
  G.same(z.strict_separation,["473","4096"],"bad versus zero tail separation");
  G.same(z.single_endpoint_error_bound,["66","79228162514264337593543950336"],"registered finite-grid endpoint error");
  need(cmp(A.rat(66n,1n<<96n),read(z.strict_separation))<0,"numerical error below strict tail separation");
  return {visits,choice_count:checked.length,terminal_count:terminals.size,rows:checked,
    maximum_path_postprefix_duration:9,common_prefix_duration:2,
    scope:"Every positive-mass phase-graph cell has at most two atoms; global mixing root has 64."};
}
return {auditZeroContinuations};
