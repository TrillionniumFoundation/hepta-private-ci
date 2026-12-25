"""Fresh-pair exp cache, exact saved-moment equality, then common-key root/vertex folding."""
from exact_cost import need
from moment_coefficients import (NAMES,RAW_POWER,coefficients,contract,combine_global,
    vertex,records,original_moment,grid_pair)
ROLES=("baseline","candidate")


class MomentFold:
    def __init__(self,seed,k,ids,work,checkpoint):
        need(len(ids)==512 and len(set(ids))==512,"fixed_full_external_ID_order")
        self.seed,self.k,self.ids,self.work,self.checkpoint=seed,k,ids,work,checkpoint
        self.rows=[];self.global_table={};self.global_cache={}
        self.old_moment_sums={role:[0,0] for role in ROLES}
        self.total_keys=0

    def add(self,index,identifier,packet,prior_row,prior_moment):
        w=self.work
        need(index==len(self.rows)<512 and identifier==self.ids[index],
             "moment_original_full_row_order")
        need(prior_row["schema"]=="hepta.new-saved-NPZ.CE-pair.v1"
             and prior_row["seed"]==self.seed and prior_row["k"]==self.k
             and prior_row["input_index"]==prior_moment["input_index"]==index
             and prior_row["identifier"]==prior_moment["identifier"]==identifier
             and prior_row["complete"] is prior_row["fresh_pair_cache"] is True,
             "same_closed_posthoc_pair_and_moment_row")
        expected=prior_row["new_exp_keys"]
        cache={};keys={};by_role={};certificate=[]
        with w.pair(self.seed,index,expected) as event:
            for role in ROLES:
                self.checkpoint()
                keys[role]=tuple(w.convert(v) for v in packet[role]["rewards"])
                before=len(cache)
                for key in keys[role]:
                    if key not in cache:cache[key]=w.exponential(key)
                by_role[role]=len(cache)-before
                old=prior_row["endpoints"][role]
                need(old["payload"]==packet[role]["payload"]
                     and old["new_exp_keys"]==by_role[role]
                     and old["original_COUNTS_delta"].get("exp_interval_calls",0)==by_role[role],
                     "same_payload_and_per_endpoint_fresh_exp_keys")
            table,common=coefficients(packet["baseline"]["n"],packet["candidate"]["n"],
                                     keys["baseline"],keys["candidate"],w)
            total,endpoints,_=contract(table,cache,w)
            reproduced={role:original_moment(endpoints[role],w) for role in ROLES}
            for role in ROLES:
                old=prior_row["endpoints"][role]["root_mixture_row_moment"]
                need(reproduced[role]==old==prior_moment[role],
                     "same_original_160bit_endpoint_moment_not_only_overlap")
                pair=grid_pair(old,w)
                self.old_moment_sums[role]=[w.add(self.old_moment_sums[role][j],pair[j]) for j in (0,1)]
            need(len(cache)==len(table)==expected
                 and prior_row["original_COUNTS_delta"].get("exp_interval_calls")==expected,
                 "same_complete_pair_exp_key_count")
            for ordinal,(key,values) in enumerate(table.items()):
                certificate.append([index,ordinal,hex(key.numerator),key.denominator.bit_length()-1,
                    hex(cache[key][0]),hex(cache[key][1]),*(hex(v) for v in values)])
            combine_global(self.global_table,self.global_cache,table,cache,w)
            result=dict(schema="ndu.external-moment-decomposition.row.v1",
                seed=self.seed,k=self.k,input_index=index,identifier=identifier,
                fresh_pair_cache=True,new_exp_keys=expected,new_exp_keys_by_endpoint=by_role,
                saved_endpoint_moment_exactly_reproduced=reproduced,
                components=records(total,RAW_POWER,w),
                exact_identity="c_reward+c_law=2*(n1_by_key-n0_by_key), for every exact reward key",
                all_key_identities_verified=True,key_certificate_records=len(certificate),
                I_group_masses_hex=[hex(v) for v in common],
                first_210_leaf_masses_equal=True,all_10_I_group_masses_equal=True,
                component_sign_is_not_unique_mechanistic_cause=True,new_log_CE_calls=0)
        result["new_interval_COUNTS_delta"]=event["delta"]
        self.rows.append(table);self.total_keys+=expected
        return result,certificate

    def finish(self,prior_summary,emit_vertex):
        w=self.work
        need(len(self.rows)==512 and prior_summary["seed"]==self.seed
             and prior_summary["k"]==self.k and prior_summary["rows"]==512
             and prior_summary["input_ids"]==self.ids,"all_512_rows_before_root_decomposition")
        old_root={}
        for role in ROLES:
            lo,hi=self.old_moment_sums[role]
            old_root[role]=dict(lo=str(w.floor(lo,512)),hi=str(w.ceil(hi,512)),denominator_power=160)
        need(old_root==prior_summary["root_moment"],"same_original_root_moment_grid_order")
        global_total,_,global_terms=contract(self.global_table,self.global_cache,w)
        uniform=records(global_total,RAW_POWER+9,w)
        counts={name:{} for name in NAMES}
        extremal={name:dict(min_lower=None,max_upper=None,min_index=None,max_index=None) for name in NAMES}
        for index,row_table in enumerate(self.rows):
            self.checkpoint()
            total=vertex(self.global_table,self.global_cache,global_total,global_terms,row_table,w)
            components=records(total,RAW_POWER+18,w)
            for name in NAMES:
                sign=components[name]["sign"];counts[name][sign]=counts[name].get(sign,0)+1
                lo,hi=total[name];entry=extremal[name]
                if entry["min_lower"] is None or lo<entry["min_lower"]:
                    entry.update(min_lower=lo,min_index=index)
                if entry["max_upper"] is None or hi>entry["max_upper"]:
                    entry.update(max_upper=hi,max_index=index)
            emit_vertex(dict(schema="ndu.external-moment-decomposition.vertex.v1",
                seed=self.seed,k=self.k,input_index=index,identifier=self.ids[index],
                components=components,same_mu=True,all_key_identities_verified=True))
        for entry in extremal.values():
            entry["min_lower"]=str(entry["min_lower"]);entry["max_upper"]=str(entry["max_upper"])
        return dict(schema="ndu.external-moment-decomposition.trial.v1",
            seed=self.seed,k=self.k,rows=512,input_ids=self.ids,eta=5,
            epsilon=dict(numerator=1,denominator=512),
            context_set="(511/512)*uniform_512+(1/512)*simplex_512",
            original_root_moment_exactly_reproduced=old_root,uniform_components=uniform,
            vertex_count=512,vertex_sign_counts=counts,vertex_component_extrema=extremal,
            extrema_denominator_power=RAW_POWER+18,
            extrema_scope="Separate component extrema are descriptive only; do not add them. Each vertex file contains the three SAME-mu components.",
            distinct_root_reward_keys=len(self.global_table),fresh_pair_exp_keys=self.total_keys,
            global_common_key_cancellation_before_interval_contraction=True,
            exact_identity_preserved_at_every_row_root_vertex=True,
            moment_positive_delta_means_CE_decrease_for_that_same_mu=True,
            maximum_moment_delta_is_not_maximum_moment_ratio=True,
            prior_posthoc_CE_classification=prior_summary["uniform_gain_classification"],
            original_CE_status="not_evaluated",original_gates_changed=False,
            new_model_AD_log_CE_LP_selection_calls=0,production_adopted=False)
