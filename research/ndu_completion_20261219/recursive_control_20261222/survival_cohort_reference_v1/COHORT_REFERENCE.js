function createCohortReference(A,ports) {
  "use strict";
  const bounds=Object.freeze({atoms:16,ticks:4,states:4,actions:3,post_ticks:2,input_bytes:65536});
  const zero=A.integer(0),one=A.integer(1),four=A.integer(4),minusFour=A.integer(-4),two=A.integer(2);
  const counters={compile_attempts:0,compiled_laws:0,solve_attempts:0,solve_returns:0,flow_calls:0};
  function reject(kind,code) {
    const error=new Error(code); error.kind=kind; error.code=code; throw error;
  }
  function need(condition,code) { if (!condition) reject("invalid_input",code); }
  function id(value) { return typeof value==="string" && /^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$/.test(value); }
  function exactKeys(value,keys) {
    need(value!==null && typeof value==="object" && !Array.isArray(value),"object");
    const got=Object.keys(value).sort(),want=keys.slice().sort();
    need(JSON.stringify(got)===JSON.stringify(want),"object_fields");
  }
  function natural(value,max) { return Number.isSafeInteger(value) && value>=0 && value<=max; }
  function flow(E,y) {
    counters.flow_calls++;
    need(A.cmp(E,one)>=0 && A.cmp(y,minusFour)>=0 && A.cmp(y,zero)<=0,"flow_domain");
    const denominator=A.add(four,A.mul(A.sub(one,E),y));
    need(A.cmp(denominator,zero)>0,"flow_denominator");
    return A.div(A.mul(A.mul(four,E),y),denominator);
  }
  function compile(text,pin) {
    counters.compile_attempts++;
    const prefix={stage:"source_binding",validated_atoms:0,source_id:null};
    try {
      need(typeof text==="string" && text.length<=65536,"source_text");
      A.pulse(Math.ceil(text.length/64)+1);
      const bytes=ports.utf8_bytes(text);
      need(bytes<=bounds.input_bytes,"source_byte_cap");
      A.pulse(Math.ceil(bytes/64)+1);
      need(pin && pin.bytes===bytes && typeof pin.sha256==="string" &&
        /^[0-9a-f]{64}$/.test(pin.sha256) && ports.hash_utf8(text)===pin.sha256,"source_pin");
      const data=JSON.parse(text);
      need(JSON.stringify(data,null,2)+"\n"===text,"canonical_source_json");
      exactKeys(data,["schema","source_id","claim","tick_E","horizon_ticks","initial_cost","next_states","atoms"]);
      need(data.schema==="hepta.ndu.survival-joint-reference.v1" &&
        data.claim==="declared_mathematical_law_only" && id(data.source_id),"source_schema");
      prefix.source_id=data.source_id; prefix.stage="profile";
      need(natural(data.horizon_ticks,bounds.ticks) && data.horizon_ticks>=1,"horizon");
      const E=A.read(data.tick_E,true),initialCost=A.read(data.initial_cost,true);
      need(A.cmp(E,one)>=0 && A.cmp(E,two)<=0,"tick_parameter");
      need(A.cmp(initialCost,zero)>=0 && A.cmp(initialCost,four)<=0,"initial_cost");
      need(Array.isArray(data.next_states) && data.next_states.length>=1 &&
        data.next_states.length<=bounds.states,"state_count");
      const states=new Map();
      for (const rawState of data.next_states) {
        A.pulse();
        exactKeys(rawState,["id","post_ticks","actions"]);
        need(id(rawState.id) && !states.has(rawState.id),"state_id");
        need(natural(rawState.post_ticks,bounds.post_ticks),"post_ticks");
        need(Array.isArray(rawState.actions) && rawState.actions.length>=1 &&
          rawState.actions.length<=bounds.actions,"action_count");
        const actionIds=new Set(),actions=[];
        for (const action of rawState.actions) {
          A.pulse();
          exactKeys(action,["id","multiplier","offset"]);
          need(id(action.id) && !actionIds.has(action.id),"action_id");
          need(Number.isSafeInteger(action.multiplier) && Math.abs(action.multiplier)<=1,"action_multiplier");
          actionIds.add(action.id);
          actions.push(Object.freeze({id:action.id,multiplier:A.integer(action.multiplier),offset:A.read(action.offset,true)}));
        }
        states.set(rawState.id,Object.freeze({id:rawState.id,post_ticks:rawState.post_ticks,actions:Object.freeze(actions)}));
      }
      prefix.stage="joint_atoms";
      need(Array.isArray(data.atoms) && data.atoms.length>=1 && data.atoms.length<=bounds.atoms,"atom_count");
      A.pulse(data.atoms.length);
      const atoms=[],evidence=new Set(),histories=new Set();
      for (const item of data.atoms) {
        A.pulse();
        exactKeys(item,["source_id","evidence_id","history_id","status","duration_tick",
          "public_mark","cost","next_state","terminal_value"]);
        need(item.source_id===data.source_id && id(item.evidence_id) && id(item.history_id),"atom_identity");
        need(!evidence.has(item.evidence_id),"duplicate_evidence");
        evidence.add(item.evidence_id);
        if (item.status==="right_censored") reject("unresolved_law","right_censored_tail");
        if (item.status==="unknown") reject("unresolved_law","unknown_completion");
        need(item.status==="complete","completion_status");
        need(natural(item.duration_tick,data.horizon_ticks) && item.duration_tick>=1,"duration_tick");
        need(id(item.public_mark) && states.has(item.next_state),"completion_public_state");
        const cost=A.read(item.cost,true),terminal=A.read(item.terminal_value,true),state=states.get(item.next_state);
        need(A.cmp(cost,zero)>=0 && A.cmp(cost,four)<=0,"completion_cost");
        need(A.cmp(terminal,minusFour)>=0 && A.cmp(terminal,zero)<=0,"gross_terminal_domain");
        const paid=A.add(initialCost,cost);
        for (const action of state.actions) {
          const net=A.sub(A.add(A.mul(action.multiplier,terminal),action.offset),paid);
          need(A.cmp(net,minusFour)>=0 && A.cmp(net,zero)<=0,"net_terminal_domain");
        }
        atoms.push(Object.freeze({source_id:item.source_id,evidence_id:item.evidence_id,history_id:item.history_id,
          duration_tick:item.duration_tick,public_mark:item.public_mark,cost,paid,next_state:state,terminal}));
        histories.add(item.history_id); prefix.validated_atoms++;
      }
      Object.freeze(atoms);
      const sourcePin=Object.freeze({bytes:pin.bytes,sha256:pin.sha256,source_id:data.source_id});
      const sourceSummary=Object.freeze({source_pin:sourcePin,source_atom_count:atoms.length,
        unique_evidence_count:evidence.size,evidence_ids:Object.freeze([...evidence]),
        histories:Object.freeze([...histories]),horizon_ticks:data.horizon_ticks,tick_E:data.tick_E,
        initial_cost:data.initial_cost,physical_observations_claimed:0});
      counters.compiled_laws++;
      function publicKey(atom) {
        return JSON.stringify({history_id:atom.history_id,completion_tick:atom.duration_tick,
          public_mark:atom.public_mark,paid_cost:A.show(atom.paid),next_state:atom.next_state.id,
          source_id:data.source_id,tick_E:data.tick_E});
      }
      function solve(history) {
        counters.solve_attempts++;
        need(id(history),"history_id");
        A.pulse(atoms.length);
        const selected=atoms.filter(atom=>atom.history_id===history);
        if (selected.length===0) {
          counters.solve_returns++;
          return {status:"unreachable_history",source_pin:sourcePin,history_id:history,
            conditional_mass:0,conditional_value:null,mass_contribution:"0",ages:[],done_groups:[]};
        }
        const values=Array(data.horizon_ticks+1).fill(null),ages=Array(data.horizon_ticks+1),groups=[];
        let cohortReferences=0,conditionalDivisions=0;
        const progress={stage:"cohort",age:null,public_key:null,active_action:null,completed_actions:[]};
        try {
        for (let k=data.horizon_ticks;k>=0;k--) {
          progress.stage="cohort"; progress.age=k; progress.public_key=null;
          progress.active_action=null; progress.completed_actions=[];
          A.pulse(selected.length+1);
          const cohort=selected.filter(atom=>atom.duration_tick>k);
          cohortReferences+=cohort.length;
          if (cohort.length===0) {
            ages[k]={age:k,status:"unreachable",mass:0,conditional_value:null,
              mass_contribution:"0",cohort_evidence_refs:[],survival_mass:0,done_groups:[]};
            continue;
          }
          need(k<data.horizon_ticks,"unresolved_horizon_tail");
          const survivors=cohort.filter(atom=>atom.duration_tick>k+1);
          const completed=cohort.filter(atom=>atom.duration_tick===k+1);
          const byKey=new Map();
          for (const atom of completed) {
            A.pulse();
            const key=publicKey(atom);
            if (!byKey.has(key)) byKey.set(key,[]);
            byKey.get(key).push(atom);
          }
          let numerator=zero;
          const atAge=[];
          for (const [key,members] of byKey) {
            progress.stage="done_group"; progress.public_key=key; progress.active_action=null;
            A.pulse(members.length);
            const state=members[0].next_state,actionRows=[];
            progress.completed_actions=actionRows;
            let factor=one;
            for (let j=0;j<state.post_ticks;j++) factor=A.mul(factor,E);
            let best=null,bestAction=null;
            for (const action of state.actions) {
              progress.stage="done_action"; progress.active_action=action.id;
              let netSum=zero;
              for (const atom of members)
                netSum=A.add(netSum,A.sub(A.add(A.mul(action.multiplier,atom.terminal),action.offset),atom.paid));
              const mean=A.div(netSum,A.integer(members.length)); conditionalDivisions++;
              const value=state.post_ticks===0?mean:flow(factor,mean);
              actionRows.push({action_id:action.id,net_mean:A.show(mean),value:A.show(value)});
              if (best===null || A.cmp(value,best)>0) { best=value; bestAction=action.id; }
            }
            const row={public_key:key,mass:members.length,evidence_refs:members.map(atom=>atom.evidence_id),
              next_state:state.id,post_ticks:state.post_ticks,post_E:A.show(factor),
              actions:actionRows,selected_action:bestAction,value:A.show(best)};
            atAge.push(row); groups.push(row);
            numerator=A.add(numerator,A.mul(A.integer(members.length),best));
          }
          progress.stage="pending_mean"; progress.active_action=null; progress.public_key=null;
          progress.completed_actions=[];
          need(survivors.length+completed.length===cohort.length,"cohort_partition");
          if (survivors.length>0) {
            need(values[k+1]!==null,"survival_value_missing");
            numerator=A.add(numerator,A.mul(A.integer(survivors.length),values[k+1]));
          }
          const mean=A.div(numerator,A.integer(cohort.length)); conditionalDivisions++;
          values[k]=flow(E,mean);
          ages[k]={age:k,status:"reachable",mass:cohort.length,cohort_evidence_refs:cohort.map(atom=>atom.evidence_id),
            survival_mass:survivors.length,survival_evidence_refs:survivors.map(atom=>atom.evidence_id),
            done_mass:completed.length,done_groups:atAge.map(row=>row.public_key),
            mean:A.show(mean),conditional_value:A.show(values[k]),
            mass_contribution:A.show(A.mul(A.integer(cohort.length),values[k]))};
        }
        counters.solve_returns++;
        return {status:"complete",source_pin:sourcePin,history_id:history,conditional_mass:selected.length,
          conditional_value:A.show(values[0]),source_atom_count:atoms.length,
          unique_conditional_evidence_count:new Set(selected.map(atom=>atom.evidence_id)).size,
          cohort_reference_count:cohortReferences,conditional_divisions:conditionalDivisions,
          evidence_reuse_is_not_new_sampling:true,ages,done_groups:groups};
        } catch (error) {
          error.solve_prefix={source_pin:sourcePin,history_id:history,conditional_mass:selected.length,
            progress:{...progress,completed_actions:progress.completed_actions.slice()},
            ages:ages.filter(row=>row!==undefined),done_groups:groups.slice(),
            cohort_reference_count:cohortReferences,conditional_divisions:conditionalDivisions};
          throw error;
        }
      }
      return Object.freeze({summary:()=>sourceSummary,solve});
    } catch (error) {
      error.prefix={...prefix};
      throw error;
    }
  }
  return Object.freeze({bounds,compile,statistics:()=>Object.freeze({...counters})});
}
return {createCohortReference};
