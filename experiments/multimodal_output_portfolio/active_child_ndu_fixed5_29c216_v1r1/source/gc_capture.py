"""Declared dispatch-return counts; values are first handed to the complete sink."""
class Capture:
    def __init__(self,store):
        self.store=store
        self.returned={};self.durable={}
        self.native_callbacks=0;self.native_commands={}
        self.labels={}
    def _keys(self,label,value):
        keys=[]
        direct={"gc.complete_row_index":"actual_rows",
          "active.forward.return":"actual_active_children",
          "modal.input:return":"actual_root_initializations",
          "modal.initial:return":"initial_forwards",
          "modal.actuator:return":"common_original_actuator_calls",
          "modal.composed:return":"actual_readout_head_pairs",
          "gc.kernel_features:return":"actual_actor_feature_calls",
          "gc.event_law:return":"actual_event_law_calls",
          "gc.visible_critic:return":"critic_forwards","gc.visible_policy:return":"policy_forwards",
          "gc.complete_case":"complete_N2_forwards"}
        if label in direct:keys.append(direct[label])
        if label.startswith("active.candidate.") and label.endswith(".return"):keys.append("active_candidate_calls")
        if label.startswith("gc.q_step.") and label.endswith(":return"):keys.append("actual_physical_ticks")
        if label.startswith("gc.terminal.") and label.endswith(".return"):keys.append("terminal_provider_calls")
        if label.startswith("gc.") and label.endswith((".raw.return",".zero.return")):keys.append("raw_CE_calls")
        if label.startswith("gc.") and label.endswith(".cell.return"):keys.append("CE_cells")
        if label.startswith("gc.event_log_words.") and label.endswith(".return"):keys.append("event_log_rows")
        if label=="gc.active_batch.complete":keys.append("center_active_contexts")
        if label.startswith("gc.active_batch.") and label.endswith(".candidate_raw.return"):keys.append("active_candidate_raw_pullbacks")
        if label.startswith("gc.active_batch.") and label.endswith(".once_child_readout.return"):keys.append("active_readout_pullbacks")
        if ".common_raw_candidate." in label and label.endswith(".return"):keys.append("common_candidate_raw_pullbacks")
        for suffix,key in ((".once_root_readout.return","root_readout_pullbacks"),
            (".actual_trace.return","physical_trace_pullbacks"),(".once_initial.return","initial_pullbacks"),
            (".once_input.return","input_pullbacks"),(".critic_vjp.return","critic_pullbacks")):
            if label.startswith("gc.") and label.endswith(suffix):keys.append(key)
        if label.startswith("gc.") and ".kernel_vjp." in label and label.endswith(".return"):keys.append("event_law_pullbacks")
        if label.startswith("gc.fixed_fd.") and label.endswith(".return"):keys.append("fixed_FD_comparisons")
        if label=="gc.native_callback":
            keys.append("native_callbacks")
            if value.get("operation")=="native_numeric" and value.get("phase")=="returned":
                keys.append("native_command_"+value["command"])
        return tuple(keys)
    def snapshot(self,label,value):
        keys=self._keys(label,value)
        for key in keys:self.returned[key]=self.returned.get(key,0)+1
        self.labels[label]=self.labels.get(label,0)+1
        ack=self.store.snapshot(label,value)
        for key in keys:self.durable[key]=self.durable.get(key,0)+1
        return ack
    def retain(self,envelope):return self.snapshot(envelope["label"],envelope["value"])
    def native(self,value):return self.snapshot("gc.native_callback",value)
    def set_phase(self,*args):return self.store.set_phase(*args)
    def gate(self):return self.store.gate()
    def record(self):
        return {"operator_returns_observed_before_ACK":dict(self.returned),
            "complete_durable_returns":dict(self.durable),"label_occurrences":dict(self.labels),
            "a_failed_ACK_is_not_a_successful_durable_return":True}
    def require_counts(self,expected):
        if self.returned!=self.durable:raise ValueError("Observed return missing its durable ACK")
        actual={k:self.durable.get(k,0) for k in expected}
        if actual!=expected:raise ValueError("Actual fixed-call count mismatch: "+repr(actual))
        return {"passed":True,"expected":expected,"actual":actual,
                "scope":"declared function returns and native command originals, not machine instructions"}

