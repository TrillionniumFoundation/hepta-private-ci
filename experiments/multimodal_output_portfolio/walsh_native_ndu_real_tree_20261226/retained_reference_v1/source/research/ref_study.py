"""One bounded retained-tree study. Four originals first, then four references."""
from collections import Counter
from pathlib import Path
from n4_meter import Meter as OriginalMeter
from ref_contract import EXPECTED_ROLES,TOTAL_CALLS,INTERNAL,REF,NATIVE_SOURCE
from ref_admission import admit
from ref_tables import Tables
from ref_math import coefficient_gate,replay
from ref_comparisons import moment_diagnostic,original_comparison,paired,cross_endpoint_summary
from native_c0_client import NativeClient

class Meter(OriginalMeter):
    def __init__(self,store):
        super().__init__(store)
        self.native_requested=Counter();self.native_returned=Counter()
        self.native_terminal=None

    def native(self,row):
        self.snapshot("native_original",row)
        if row.get("operation")=="native_numeric":
            target=self.native_requested if row["phase"]=="request" else self.native_returned
            target[row["command"]]+=1
        if row.get("operation")=="native_worker_terminal":self.native_terminal=row

    def record(self):
        result=super().record()
        result.update(native_requested=dict(self.native_requested),
            native_returned=dict(self.native_returned),native_terminal=self.native_terminal)
        return result

def _actual(meter):
    rows={}
    for key,row in meter.calls.items():
        role=key.split(":",1)[1]
        if role in rows:raise ValueError("A role was assigned to multiple phases")
        rows[role]=dict(row)
    errors=[]
    for role,n in EXPECTED_ROLES.items():
        r=rows.get(role)
        if r is None or any(r[k]!=n for k in ("requested","attempted","returned")) or any(
                r[k] for k in ("failed","refused_before_call")):
            errors.append(role)
        if meter.retained_by_role.get("retained_reference:"+role)!=n:errors.append("retained:"+role)
    if set(rows)!=set(EXPECTED_ROLES):errors.append("role_set")
    native={"HELLO":1,"LINEARIZE":160,"QUIT":1}
    if dict(meter.native_requested)!=native or dict(meter.native_returned)!=native:
        errors.append("native_protocol")
    terminal=meter.native_terminal
    if (terminal is None or terminal["exit_code"]!=0 or terminal["failed"]
        or terminal["terminated_on_failure"] or terminal["stdout_tail_hex"]
        or terminal["commands"]!=162 or terminal["contexts"]!=160):
        errors.append("native_terminal")
    if meter.logging_errors or meter.stack:errors.append("recording")
    return {"passed":not errors,"errors":errors,"actual":rows,"expected":EXPECTED_ROLES,
        "total_expected":TOTAL_CALLS,"total_actual_returns":sum(x["returned"] for x in rows.values()),
        "native_requested":dict(meter.native_requested),"native_returned":dict(meter.native_returned),
        "native_terminal":terminal,"last_call_id_is_only_identifier":meter.serial,
        "CE_reductions":184,"C0_cubic_calls":160,"new_model_VJP_FD_compile":0}

def run(meter,binding,build,source,output,source_sha):
    meter.phase="retained_reference";meter.case="fixed_base_plus_three"
    retention=lambda tag,data:meter.snapshot(tag,data)
    admission=meter.call("input_admission",
        lambda b,s,o:admit(b,s,o,retention),binding,str(source),str(output))
    tables=[]
    for group_name in ("baseline","endpoints"):
        group=binding[group_name]
        reader=Tables(group,retention)
        try:
            for index,expected in zip(group["selected_indices"],group["expected"]):
                table=meter.call("retained_table",reader.extract,index,expected,
                                 tuple(binding["base_setup_copy"]))
                tables.append(table)
        finally:reader.close()
    if len(tables)!=4:raise ValueError("Exactly four frozen tables")
    for table in tables:
        for p in table["nodes"]:
            if table["nodes"][p]["moment"].tobytes()!=tables[0]["nodes"][p]["moment"].tobytes():
                raise ValueError("Fixed independent M changed between endpoint owners")
    all_gates=[]
    for table in tables:
        gates={}
        for p in INTERNAL:
            for action in (1,2):
                for i,row in enumerate(table["nodes"][p]["steps"][action]):
                    gates[p,action,i]=meter.call("coefficient_gate",coefficient_gate,row)
        all_gates.append(gates)
    originals=[];references=[];moments=[];comparisons=[]
    client=None
    try:
        client=NativeClient(build,retain=meter.native,before_compute=meter.store.gate)
        for table in tables:
            returned=meter.call("profile_replay",lambda t,p:replay(t,p,client,meter),
                                table,"original")
            original=returned
            moment=moment_diagnostic(table,meter)
            check=meter.call("original_numeric_comparison",original_comparison,table,original,moment)
            if not check["within_prefrozen_numeric_tolerance"]:
                raise ValueError("Original coefficients failed retained numerical reproduction")
            originals.append(original);moments.append(moment);comparisons.append(check)
        for table in tables:
            references.append(meter.call("profile_replay",
                lambda t,p:replay(t,p,client,meter),table,"reference"))
        client.close()
    except BaseException:
        if client is not None:client.abort()
        raise
    diagnostics=[]
    for table,original,reference,gates in zip(tables,originals,references,all_gates):
        diagnostics.append(meter.call("paired_diagnostic",paired,table,original,reference,gates,tables[0]))
    counts=_actual(meter)
    result={"schema":"ndu.retained-reference.result.v1","passed":counts["passed"],
        "source_manifest_sha256":source_sha,"reference_coefficients":REF,
        "input_admission":admission,"original_menu_unchanged":binding["original_menu"],
        "original_reproduction":tuple(comparisons),"paired_results":tuple(diagnostics),
        "cross_endpoint_diagnostics":cross_endpoint_summary(diagnostics),
        "independent_fixed_moment_roots":tuple(m["root"] for m in moments),
        "complete_counts":counts,"scope":{
            "new_native_LINEARIZE":160,"new_cubic":160,"new_CE_reductions":184,
            "new_coefficient_map_calls":0,"new_encoder_QVI_head_codec_target_eval":0,
            "new_VJP_FD_compile":0,"new_owner_or_policy_selection":0,
            "all_original_policy_words_retained":True,"source_of_pi":"Each owner's original retained log_policy; never uniform or replaced by baseline",
            "coefficient_map_retraining":False,"reference_is_not_calibrated_preference":True,
            "numeric_vs_saved_word_reproduction_not_real_or_IEEE_global_proof":True,
            "common_box_guards_separately_reported":True,"hard_quality_gain_claimed":False,
            "automatic_adoption":False,"authority":"DENY_ALL"}}
    meter.snapshot("complete_reference_study_return",result)
    return result
