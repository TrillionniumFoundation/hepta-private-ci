function createFullHistoryOracle(A,ports) {
  "use strict";
  const zero=A.integer(0),one=A.integer(1),four=A.integer(4),minusFour=A.integer(-4);
  const counts={calls:0,returns:0,created_nodes:0,transport_calls:0};
  function need(value,code) { if (!value) throw Error("history_oracle:"+code); }
  function transport(E,value) {
    counts.transport_calls++;
    need(A.cmp(E,one)>=0 && A.cmp(value,minusFour)>=0 && A.cmp(value,zero)<=0,"transport_domain");
    const magnitude=A.neg(value);
    return A.neg(A.div(A.mul(A.mul(four,E),magnitude),
      A.add(four,A.mul(A.sub(E,one),magnitude))));
  }
  function evaluate(text,pin,history) {
    counts.calls++;
    need(typeof text==="string" && text.length<=65536,"input_size");
    A.pulse(Math.ceil(text.length/64)+1);
    need(ports.utf8_bytes(text)<=65536,"input_size");
    A.pulse(Math.ceil(ports.utf8_bytes(text)/64)+1);
    need(ports.utf8_bytes(text)===pin.bytes && ports.hash_utf8(text)===pin.sha256,"input_pin");
    const law=JSON.parse(text);
    need(law.schema==="hepta.ndu.survival-joint-reference.v1","schema");
    need(Array.isArray(law.atoms) && law.atoms.length>=1 && law.atoms.length<=16,"atom_count");
    need(Number.isSafeInteger(law.horizon_ticks) && law.horizon_ticks>=1 && law.horizon_ticks<=4,"horizon");
    const e=A.read(law.tick_E,true),initial=A.read(law.initial_cost,true);
    need(A.cmp(e,one)>=0 && A.cmp(e,A.integer(2))<=0,"tick_parameter");
    const selected=[],allIds=new Set();
    for (let i=0;i<law.atoms.length;i++) {
      A.pulse();
      const atom=law.atoms[i];
      need(!allIds.has(atom.evidence_id) && atom.source_id===law.source_id,"source_evidence");
      allIds.add(atom.evidence_id);
      need(atom.status==="complete","incomplete_atom");
      need(Number.isSafeInteger(atom.duration_tick) && atom.duration_tick>=1 &&
        atom.duration_tick<=law.horizon_ticks,"duration");
      if (atom.history_id===history) selected.push(i);
    }
    if (selected.length===0) {
      counts.returns++;
      return {status:"unreachable_history",history_id:history,conditional_mass:0,conditional_value:null,
        mass_contribution:"0",history_nodes:[],done_decisions:[]};
    }
    const nodes=[],evaluated=[],doneDecisions=[];
    const active={stage:"history_expansion",node_index:null,action_id:null,returned_actions:[]};
    function make(kind,tick,path,publicFields=null) {
      A.pulse();
      need(nodes.length<256,"node_budget");
      const node={index:nodes.length,kind,tick,path:path.slice(),publicFields,indices:[],children:new Map()};
      nodes.push(node); counts.created_nodes++; return node;
    }
    const root=make("pending",0,[]);
    try {
    for (const index of selected) {
      const atom=law.atoms[index];
      let node=root;
      for (let tick=1;tick<=atom.duration_tick;tick++) {
        A.pulse();
        node.indices.push(index);
        if (tick<atom.duration_tick) {
          const token="StillPending:"+tick;
          if (!node.children.has(token)) node.children.set(token,make("pending",tick,node.path.concat([token])));
          node=node.children.get(token);
        } else {
          const paid=A.add(initial,A.read(atom.cost,true));
          const fields={history_id:history,completion_tick:tick,public_mark:atom.public_mark,
            paid_cost:A.show(paid),next_state:atom.next_state,source_id:law.source_id,tick_E:law.tick_E};
          const token="Done:"+JSON.stringify([history,tick,atom.public_mark,A.show(paid),
            atom.next_state,law.source_id,law.tick_E]);
          if (!node.children.has(token)) node.children.set(token,make("done",tick,node.path.concat([token]),fields));
          node=node.children.get(token); node.indices.push(index);
        }
      }
    }
    } catch (error) {
      error.oracle_prefix={stage:"history_expansion",history_id:history,created_nodes:nodes.length,
        nodes:nodes.map(node=>({node_index:node.index,kind:node.kind,tick:node.tick,
          path:node.path,mass:node.indices.length,evidence_refs:node.indices.map(i=>law.atoms[i].evidence_id)}))};
      throw error;
    }
    function backward(node) {
      active.stage="backward"; active.node_index=node.index; active.action_id=null; active.returned_actions=[];
      A.pulse();
      need(node.indices.length>0,"zero_conditional_mass");
      let value;
      if (node.kind==="done") {
        const state=law.next_states.find(s=>s.id===node.publicFields.next_state);
        need(state && Number.isSafeInteger(state.post_ticks) && state.post_ticks>=0 && state.post_ticks<=2,"post_state");
        need(Array.isArray(state.actions) && state.actions.length>=1 && state.actions.length<=3,"menu");
        const rows=[];
        active.returned_actions=rows;
        let chosen=null;
        value=null;
        for (const action of state.actions) {
          active.stage="done_action"; active.action_id=action.id;
          let mean=zero;
          for (const index of node.indices) {
            A.pulse();
            const atom=law.atoms[index];
            const gross=A.add(A.mul(A.integer(action.multiplier),A.read(atom.terminal_value,true)),
              A.read(action.offset,true));
            const net=A.sub(gross,A.add(initial,A.read(atom.cost,true)));
            need(A.cmp(net,minusFour)>=0 && A.cmp(net,zero)<=0,"net_terminal_domain");
            mean=A.add(mean,net);
          }
          mean=A.div(mean,A.integer(node.indices.length));
          let candidate=mean;
          for (let tick=0;tick<state.post_ticks;tick++) candidate=transport(e,candidate);
          rows.push({action_id:action.id,net_mean:A.show(mean),value:A.show(candidate)});
          if (value===null || A.cmp(candidate,value)>0) { value=candidate; chosen=action.id; }
        }
        doneDecisions.push({public_fields:node.publicFields,mass:node.indices.length,
          evidence_refs:node.indices.map(i=>law.atoms[i].evidence_id),actions:rows,
          selected_action:chosen,value:A.show(value)});
      } else {
        let childMass=0,contribution=zero;
        const children=[];
        for (const child of node.children.values()) {
          const childValue=backward(child);
          childMass+=child.indices.length;
          contribution=A.add(contribution,A.mul(A.integer(child.indices.length),childValue));
          children.push({node_index:child.index,mass:child.indices.length,value:A.show(childValue)});
        }
        active.stage="pending_transport"; active.node_index=node.index; active.action_id=null; active.returned_actions=[];
        need(childMass===node.indices.length,"history_partition");
        const mean=A.div(contribution,A.integer(node.indices.length));
        value=transport(e,mean);
        node.mean=A.show(mean); node.child_records=children;
      }
      evaluated.push({node_index:node.index,kind:node.kind,tick:node.tick,path:node.path,
        mass:node.indices.length,evidence_refs:node.indices.map(i=>law.atoms[i].evidence_id),
        conditional_value:A.show(value),mean:node.mean===undefined?null:node.mean,
        children:node.child_records===undefined?[]:node.child_records});
      return value;
    }
    try {
      const answer=backward(root);
      counts.returns++;
      return {status:"complete",history_id:history,conditional_mass:selected.length,
        conditional_value:A.show(answer),source_atom_count:law.atoms.length,
        full_history_node_count:nodes.length,history_nodes:evaluated,done_decisions:doneDecisions};
    } catch (error) {
      error.oracle_prefix={history_id:history,created_nodes:nodes.length,
        active:{...active,returned_actions:active.returned_actions.slice()},
        evaluated_nodes:evaluated.slice(),done_decisions:doneDecisions.slice()};
      throw error;
    }
  }
  return Object.freeze({evaluate,statistics:()=>Object.freeze({...counts})});
}
return {createFullHistoryOracle};
