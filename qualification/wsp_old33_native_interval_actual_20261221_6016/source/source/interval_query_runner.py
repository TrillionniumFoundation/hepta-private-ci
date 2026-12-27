"""Complete saved-H head queries; no implicit body, DP, or candidate selection."""
import hashlib, time
from exact_words import need,u64,first_legal
from rank_checkpoint_probes import write_probe,canonical
from native_rank_head import NativeProbe
from aggregate_rank_interval import LOWER,UPPER,STATES

class RankQueryRunner:
    def __init__(self,protocol,protocol_sha,blobs,base,masks,out,counters,profile,budget):
        self.p=protocol;self.blobs=blobs;self.base=base;self.masks=masks
        self.out=out;self.c=counters;self.budget=budget
        self.first_competitors=None;self.query_reports=[];self.stage_costs=[]
        self.attempted=set();self.completed=0
        rows=[];saved_scores=[];original_argmax=[]
        before_argmax=self.c["host_argmax_rows"];before_cmp=self.c["host_score_comparisons"]
        for s in range(STATES):
            budget()
            h=blobs["H48"][384*s:384*(s+1)]
            f=blobs["forward50"][400*s:400*(s+1)]
            need(len(h)==384 and len(f)==400,"complete original H/forward row")
            words=[u64(f[8*a:8*a+8]) for a in range(6)]
            a=first_legal(words,masks[s],counters)
            need(a==blobs["actions"][s],"original saved q6/action integer identity")
            saved_scores.append(tuple(words));original_argmax.append(a)
            rows.append(h+(0x3ff0000000000000).to_bytes(8,"little")+
                        f[0:8]+f[32:40]+f[40:48]+masks[s].to_bytes(8,"little"))
        self.c["saved_q6_argmax_rows_bound"]=self.c["host_argmax_rows"]-before_argmax
        self.c["saved_q6_score_comparisons_bound"]=self.c["host_score_comparisons"]-before_cmp
        self.rows=b"".join(rows);self.saved_scores=tuple(saved_scores)
        self.saved_actions=tuple(original_argmax)
        row_pin=out.save("FIXED_COMPLETE319_ROWS.bin",self.rows)
        row_identity={"case":protocol["case_id"],"ordinal":8,"states":319,"row_bytes":424,
            "original_state_order":"world.states list index 0..318",
            "world":protocol["inputs"]["world_gzip"],"H48":protocol["inputs"]["H48"],
            "original_forward50":protocol["inputs"]["forward50"],"rows":row_pin,
            "bias_word":"3ff0000000000000","row_field_layout":"H48,bias,STOP,Call,Put,mask",
            "new_H_or_terminal_evaluations":0}
        self.rows_commit=hashlib.sha256(canonical(row_identity)).hexdigest()
        out.json("ROW_AXIS_IDENTITY.json",dict(row_identity,commitment=self.rows_commit))
        # The body/preprocess commitment is independently built from the fixed
        # actual H provenance, source identities, and newly observed native profile.
        body_identity={"e6_frozen_checkpoint":protocol["inputs"]["checkpoint"],
            "all_nonQ_fields_bound_to_R3":True,"coordinate56_only_family":True,
            "H48_identity":protocol["inputs"]["H48_identity"],
            "original_actor":protocol["inputs"]["original_actor_source"],
            "original_deploy":protocol["inputs"]["original_actor_core"],
            "original_capture":protocol["inputs"]["original_capture_source"],
            "numeric_profile_for_this_readout":profile,
            "literal_seq48_ELF":protocol["inputs"]["native_elf"],
            "new_NumPy_Actor_parity_claimed":False}
        self.body_commit=hashlib.sha256(canonical(body_identity)).hexdigest()
        out.json("BODY_PREPROCESS_PROFILE_IDENTITY.json",
                 dict(body_identity,commitment=self.body_commit))
        problem={"key":protocol["scientific_key"],"protocol_sha256":protocol_sha,
            "case":protocol["case_id"],"states":319,"coordinate":56,
            "rank_lower":LOWER,"rank_upper":UPPER,"baseline_floor":"original saved R3",
            "family_results":protocol["inputs"]["family_results"],
            "family_parent":protocol["inputs"]["family_base_checkpoint"],
            "qualified_common_safe_actions":protocol["inputs"]["catalog_common"],
            "world":protocol["inputs"]["world_gzip"],
            "scope":"complete preimage of one sufficient Bellman action set"}
        self.problem_commit=hashlib.sha256(canonical(problem)).hexdigest()
        self.owner_commit=hashlib.sha256(canonical({"schema":"research.probe-owner.v1",
            "scientific_key":protocol["scientific_key"],"protocol_sha256":protocol_sha})).hexdigest()
        out.json("PROBLEM_IDENTITY.json",dict(problem,commitment=self.problem_commit,
                                            owner_commitment=self.owner_commit))
        from pathlib import Path
        self.native=NativeProbe(Path(protocol["inputs"]["native_elf"]["path"]),
                                protocol["runtime_pins"]["libm"]["path"],out,counters)

    def _stage(self,name,rank,start_cpu,start_wall,completed):
        self.stage_costs.append({"stage":name,"rank":rank,"completed":completed,
            "worker_cpu_seconds":time.process_time()-start_cpu,
            "elapsed_wall_seconds":time.monotonic()-start_wall,
            "scope":"includes this Python phase and its byte/validation work"})
        self.out.event({"kind":"QUERY_STAGE_COST",**self.stage_costs[-1]})

    def __call__(self,*,rank,ordinal,phase):
        need(rank not in self.attempted and ordinal==len(self.attempted)
             and len(self.attempted)<28,"one bounded attempt per rank")
        self.attempted.add(rank);self.budget()
        ok=False;c=time.process_time();w=time.monotonic()
        try:
            q,probe=write_probe(self.base,rank,ordinal,self.out,self.c)
            ok=True
        finally:self._stage("complete_probe_serializer_and_readback",rank,c,w,ok)
        commitments={"owner":self.owner_commit,
                     "checkpoint":probe["complete_checkpoint"]["sha256"],
                     "body_preprocess_profile":self.body_commit,
                     "rows":self.rows_commit,"problem":self.problem_commit}
        ok=False;c=time.process_time();w=time.monotonic()
        try:
            parsed,native_report=self.native.run(rank,ordinal,q,self.rows,STATES,commitments,
                                                self.p["native_generation"],self.budget)
            ok=True
        finally:self._stage("native_wire_and_full_return_qualification",rank,c,w,ok)
        competitors=tuple(tuple(row["score_words"][a] for a in (0,1,3,4,5))
                          for row in parsed)
        if self.first_competitors is None:
            self.first_competitors=competitors
        else:
            bad=[]
            for s in range(STATES):
                for j,a in enumerate((0,1,3,4,5)):
                    self.c["fixed_nonREAD_word_comparisons"]+=1
                    if competitors[s][j]!=self.first_competitors[s][j]:bad.append([s,a])
            if bad:
                self.out.json("FIXED_NONREAD_MISMATCH.json",
                              {"rank":rank,"locations":bad,"full_native_raw_retained":True})
                raise ValueError("fixed five competing scores changed across ranks")
        before_rows=self.c["host_argmax_rows"];before_cmp=self.c["host_score_comparisons"]
        policy=tuple(first_legal(row["score_words"],row["mask"],self.c) for row in parsed)
        self.c["query_argmax_rows_completed"]+=self.c["host_argmax_rows"]-before_rows
        self.c["query_score_comparisons_completed"]+=self.c["host_score_comparisons"]-before_cmp
        label=f"{ordinal:02d}_rank_{rank:010d}"
        policy_pin=self.out.save("policies/"+label+".u8",bytes(policy))
        baseline_report=None
        if rank==LOWER:
            need(q==self.blobs["q147_lift"],"lower probe is the exact e6 Q147 base")
            pairs=[];different=[]
            for s in range(STATES):
                for j,a in enumerate((1,2,3)):
                    original=self.saved_scores[s][a];actual=parsed[s]["score_words"][a]
                    pairs.extend((original.to_bytes(8,"little"),actual.to_bytes(8,"little")))
                    if original!=actual:different.append(3*s+j)
            pair_pin=self.out.save("LOWER_NUMPY_VS_SEQ48_Q_PAIRS.f64le",b"".join(pairs))
            action_pin=self.out.save("LOWER_NUMPY_VS_SEQ48_ACTION_PAIRS.u8",
                                    bytes(x for s in range(STATES)
                                          for x in (self.saved_actions[s],policy[s])))
            baseline_report={"rank":rank,"compared_Q_words":957,
                "different_pair_positions":different,"complete_Q_pairs":pair_pin,
                "complete_action_pairs":action_pin,
                "action_difference_states":[s for s in range(STATES)
                                            if self.saved_actions[s]!=policy[s]],
                "finite_single_point_readout_comparison_only":True,
                "full_family_NumPy_Actor_parity_claimed":False}
            self.out.json("LOWER_NUMPY_VS_SEQ48_COMPARISON.json",baseline_report)
        report={"rank":rank,"ordinal":ordinal,"phase":phase,
            "complete_checkpoint":probe["complete_checkpoint"],"probe_readback":probe,
            "native_output":native_report["output"],"policy":policy_pin,
            "baseline_comparison_performed":baseline_report is not None,
            "all_five_other_scores_equal_first_query":True,
            "value_DP_or_Bellman_backup_calls":0,"native_argmax_calls":0,
            "optimized_or_deployment_candidate":False}
        self.out.json("queries/"+label+".json",report)
        self.query_reports.append(report);self.completed+=1
        self.c["complete_rank_policy_queries"]+=1
        self.budget()
        return policy
