"""Complete synthetic original-word retention; no optimizer or probability replay."""
from collections import Counter
import os
from pathlib import Path
import stat
import zipfile

from lp_once_inputs import NEW_SHA,canonical,identity,need,parse,put,read

RAW_CAP=128*1024**2
FILE_CAP=768

def inventory(root,byte_cap=RAW_CAP,file_cap=FILE_CAP,excluded=()):
    root = Path(root)
    need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'Canonical inventory root')
    result,total,dirs = {},0,0
    def fail(error):
        raise error
    for parent,children,names in os.walk(root,followlinks=False,onerror=fail):
        parent = Path(parent);dirs += 1
        need(dirs<=file_cap and stat.S_ISDIR(parent.lstat().st_mode),'Bounded regular directories')
        for child in children:
            need(stat.S_ISDIR((parent/child).lstat().st_mode),'No symbolic or special directory')
        for name in names:
            path = parent/name
            relative = path.relative_to(root).as_posix()
            if relative in excluded:
                continue
            raw,_ = read(path,byte_cap)
            result[relative] = identity(raw);total += len(raw)
            need(len(result)<=file_cap and total<=byte_cap,'Complete inventory bound; no truncation')
    return dict(files=result,bytes=total,file_count=len(result))



CASES = ("shared_public_child_path_mass", "globally_coupled_noncount16_optimum",
         "conflicting_globals_farkas", "positive_stop_hard_completion_infeasible",
         "unconstrained_floor_vertex_count16", "resource_limit_is_not_proof",
         "seal_actor_and_type_rejections", "complete_matrix_binding_rejections",
         "witness_and_flow_mutation_rejections", "positive_lower_and_epsilon_width")
REJECTIONS = {1: ("automatic_count16",),
              6: ("wrong_seal", "unknown_public_history", "wrong_actor_model",
                  "mutable_rows", "bool_probability", "missing_public_state"),
              7: ("changed_rhs", "changed_matrix", "changed_objective",
                  "changed_coefficient", "missing_action"),
              8: ("primal", "dual", "farkas", "terminal_mass", "occupation", "saved_objective")}

def case_names(index):
    names = {"COMPLETE"}
    if index == 0:
        names |= {"model", "full_path_projection"}
    if index in (1, 2, 3, 4, 5):
        names |= {"model", "baseline", "typed_lp", "result"}
        for end in ("lower", "upper"):
            names |= {end+"_reduction", end+"_solver_original", end+"_lift"}
            if index in (1, 4):
                names.add(end+"_continuous_policy")
    if index == 1:
        names.add("hand_expectation")
    if index == 3:
        names.add("support_obstruction")
    if index == 4:
        names |= {"lower_existing_floor_DP_crosscheck", "upper_existing_floor_DP_crosscheck"}
    if index == 9:
        names.add("positive_bridge")
    for tag in REJECTIONS.get(index, ()):
        names |= {tag+"_input", tag+"_rejection"}
    prefix = "cases/%02d_%s/" % (index, CASES[index])
    return {prefix+n+".json" for n in names}

def child_completion(root, source_words, child_state, stdout_path, stderr_path, publication):
    need(type(child_state.get("actual_exit_code")) is int and child_state["actual_exit_code"] == 0
         and child_state.get("leader_and_group_absent") is True
         and child_state.get("timed_out") is False
         and child_state.get("cleanup_wait_timed_out") is False, "One actual successful stopped child")
    found = inventory(root, 64*1024**2, 512)
    files = found["files"]
    need(len(files) == 230 and "FINALIZATION_FAILURE.json" not in files, "Complete230 original child files")
    def document(name, cap=8*1024**2):
        raw, _ = read(Path(root)/name, cap)
        need(identity(raw) == files[name], "Full original child document identity")
        return parse(raw)
    terminal = document("TERMINAL.json", 65536)
    content = document("QUALIFICATION_CONTENT.json", 65536)
    listing = document("OUTPUT_MANIFEST.json", 262144)
    need(terminal["schema"] == "a16-constrained-LP-qualification-terminal-v1"
         and terminal["passed"] is True and terminal["finalization_complete"] is True
         and terminal["source_manifest_sha256"] == NEW_SHA
         and terminal["actual_native_exit0_required"] is True
         and terminal["failure_override_must_be_absent"] == "FINALIZATION_FAILURE.json",
         "Full child terminal, no pending or false completion")
    for key, name in (("content", "QUALIFICATION_CONTENT.json"), ("manifest", "OUTPUT_MANIFEST.json")):
        need(terminal[key] == dict(name=name, **files[name]), "Exact content/manifest binding")
    need(listing["schema"] == "a16-constrained-LP-complete-prefix-v1"
         and listing["files"] == {n:v for n,v in files.items() if n not in ("OUTPUT_MANIFEST.json","TERMINAL.json")}
         and listing["bytes"] == sum(v["bytes"] for v in listing["files"].values()), "Whole child manifest")
    need(content["schema"] == "a16-constrained-LP-synthetic-content-v1"
         and content["passed"] is False and content["finalization_pending"] is True
         and content["all_cases_passed"] is True and content["completed_cases"] == list(CASES)
         and content["failures"] == [] and content["source_manifest_sha256"] == NEW_SHA
         and content["preexecution_commit"] == publication and content["real_graphs_solved"] == 0
         and content["model_training_codec_or_rng_executed"] is False,
         "All10 fixed groups, no actual model or graph computation")
    before = document("SOURCE_IDENTITIES_BEFORE.json", 262144)
    after = document("SOURCE_IDENTITIES_AFTER.json", 262144)
    need(before == after and len(before) == 117, "All117 logical source records unchanged")
    expected_identities = [identity(word) for word in source_words.values()]
    prefix = "ndu_natural_portfolio_solver_20261223/"
    expected_identities += [identity(source_words[prefix+n]) for n in ("SOURCE_MANIFEST.json","solver.py","solver_types.py")]
    signature = lambda row: (row["bytes"], row["sha256"])
    need(Counter(signature(row) for row in before.values()) == Counter(map(signature, expected_identities)),
         "All114 physical words plus exactly three declared shared-source aliases")
    expected_names = {"SOURCE_IDENTITIES_BEFORE.json","SOURCE_IDENTITIES_AFTER.json","REQUEST.json",
                      "QUALIFICATION_CONTENT.json","OUTPUT_MANIFEST.json","TERMINAL.json"}
    for name, row in before.items():
        need(type(name) is str and not name.startswith("/") and chr(92) not in name
             and all(p not in ("",".","..") for p in name.split("/")), "Logical source key")
        member = "source_before/" + name
        expected_names.add(member)
        need(files[member] == {k:row[k] for k in ("bytes","sha256")}, "Complete saved source words")
    rejected = 0
    statuses = {}
    for index, name in enumerate(CASES):
        expected_names |= case_names(index)
        prefix = "cases/%02d_%s/" % (index, name)
        complete = document(prefix+"COMPLETE.json")
        need(complete["name"] == name and complete["passed"] is True, "Every original case completion")
        for tag in REJECTIONS.get(index, ()):
            row = document(prefix+tag+"_rejection.json")
            need(row["rejected"] is True and row["type"] in ("ValueError","TypeError")
                 and type(row["trace"]) is str and bool(row["trace"]), "Original rejected-input trace")
            rejected += 1
        if index in (1,2,3,4,5):
            expected = {1:"optimal",2:"infeasible",3:"infeasible",4:"optimal",5:"resource_limit"}[index]
            for end in ("lower","upper"):
                row = document(prefix+end+"_solver_original.json")
                need(row["status"] == expected and row["arithmetic"] == "exact_reduced_fractions"
                     and row["count16_integrality_or_neural_optimum_claimed"] is False
                     and set(row["execution"]) == {"phase","basis","rhs","tableau","row_transform",
                         "completed_pivots","pivot_trace","removed_row_dependencies"},
                     "Complete original endpoint result/tableau, no selected subset")
                if expected == "resource_limit":
                    need(row["mathematical_feasibility_or_optimality_claimed"] is False,
                         "Resource exhaustion remains nonproof")
                statuses[name+"/"+end] = row["status"]
    need(rejected == 18 and set(files) == expected_names, "Exact complete230-file success namespace")
    request = document("REQUEST.json",65536)
    need(request["source_manifest_sha256"] == NEW_SHA and request["preexecution_commit"] == publication
         and request["automatic_retry"] is False and request["actual_graph_model_media_or_training_inputs"] is False,
         "Original one-time source-only mathematical request")
    stdout, _ = read(stdout_path,1048576)
    stderr, _ = read(stderr_path,1048576)
    need(parse(stdout) == terminal and stderr == b"", "Complete original stdout and empty success stderr")
    return dict(passed=True,files=len(files),bytes=found["bytes"],cases=10,expected_rejections=18,
        physical_source_files=114,logical_source_records=117,endpoint_results=statuses,
        original_cases_tableaux_and_witnesses_preserved=True,
        optimizer_or_probability_arithmetic_reexecuted_by_outer=False,
        completion_evidence_not_independent_mathematical_reproof=True,
        terminal=files["TERMINAL.json"],stdout=identity(stdout),stderr=identity(stderr))

def archive_all(root):
    excluded=('QUALIFICATION_ORIGINALS.private.zip','CONTROL_TERMINAL.json',
              'FINALIZATION_FAILURE.private.json','ARCHIVE_FAILURE.original.txt')
    current = inventory(root,excluded=excluded)
    raw = canonical(dict(schema='a16-constrained-LP-once-original-files-v1',**current))
    item = put(root,'CONTROL_FILE_MANIFEST.json',raw)
    to_archive = dict(current['files'])
    to_archive['CONTROL_FILE_MANIFEST.json'] = {k:item[k] for k in ('bytes','sha256')}
    need(len(to_archive)<=FILE_CAP and sum(v['bytes'] for v in to_archive.values())<=RAW_CAP,
         'Final whole archive includes its manifest within the outer bound')
    path = root/'QUALIFICATION_ORIGINALS.private.zip'
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,expected in sorted(to_archive.items()):
            word,_ = read(root/name,RAW_CAP)
            need(identity(word)==expected,'Every complete original unchanged during packaging')
            archive.writestr(name,word)
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    need(path.stat().st_size<=RAW_CAP,'Complete compressed outer artifact bound')
    with zipfile.ZipFile(path,'r') as archive:
        need(len(archive.namelist())==len(set(archive.namelist()))==len(to_archive)
             and set(archive.namelist())==set(to_archive) and archive.testzip() is None,
             'Complete original archive namespace and CRC')
        for name,expected in sorted(to_archive.items()):
            need(identity(archive.read(name))==expected,'Every complete original archived word')
    for name,expected in sorted(to_archive.items()):
        need(identity(read(root/name,RAW_CAP)[0])==expected,'All current raw originals remain identical after ZIP')
    final_inventory = inventory(root,excluded=excluded)
    need(final_inventory['files']==to_archive,
         'Entire final raw namespace equals the complete archived original set')
    return dict(archive=dict(name=path.name,**identity(read(path,RAW_CAP)[0])),
        manifest=item,files=len(to_archive),raw_bytes=sum(v['bytes'] for v in to_archive.values()),
        complete_CRC_and_every_member_SHA_checked=True,archive_fd_fsync_completed=True,
        entire_final_raw_namespace_reenumerated=True,
        input_directory_originals_retained=True,native_outer_process_logs_retained_separately=True)
