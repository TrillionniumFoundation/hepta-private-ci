"""Complete original-word retention; no recursive or LP numerical evaluation."""
import os
from pathlib import Path
import stat
import zipfile

from profile_once_inputs import NEW_SHA,canonical,identity,need,parse,put,read
RAW_CAP=16*1024**2
FILE_CAP=128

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




CASES = ["current_terminal_numeric_profile","discounted_initial_risk_clock","constant_risk_with_discount_not_flat_terminal","affine_scale_effective_risk","running_cash_requires_physical_reward_augmentation","public_clock_merge_conflict_and_explicit_split","risk_neutral_and_mixed_profiles","implicit_affine_driver_and_interval_map","analytic_nonaffinity_and_information_resolution","exact_common_M48_and_ABI_limit","immutable_support_and_budget_rejections"]
REJECTIONS = ["mutable_nodes","mutable_action_menu","bool_scale","bool_cost","missing_conditional_action","unknown_action","unknown_successor","nonunit_root","bad_physical_budget","zero_nonterminal_discount"]

def child_completion(root, source_words, child_state, stdout_path, stderr_path, publication):
    need(type(child_state.get("actual_exit_code")) is int and child_state["actual_exit_code"]==0
         and child_state.get("leader_and_group_absent") is True
         and child_state.get("timed_out") is False
         and child_state.get("cleanup_wait_timed_out") is False,"One real successful stopped child")
    found=inventory(root,4*1024**2,32);files=found["files"]
    names={"source_"+n for n in source_words}|{"SOURCE_BEFORE.json","SOURCE_AFTER.json","QUALIFICATION.json"}
    names|={"CASE_%02d.json"%i for i in range(11)}
    need(len(files)==19 and set(files)==names,"Every one of nineteen prospective original child files")
    def document(name,cap=262144):
        raw,_=read(Path(root)/name,cap)
        need(identity(raw)==files[name],"Complete child document identity")
        return parse(raw)
    result=document("QUALIFICATION.json")
    need(result["schema"]=="recursive-profile-prospective-qualification-v1"
         and result["passed"] is True and result["failures"]==[]
         and result["case_count"]==11 and result["completed_cases"]==list(CASES)
         and result["source_manifest_sha256"]==NEW_SHA
         and result["preexecution_commit"]==publication
         and result["model_or_LP_executed"] is False
         and result["recursive_CE_backend_executed"] is False
         and result["mathematical_new_theorem_claimed"] is False,
         "All eleven declared groups, not a CE or neural experiment")
    before=document("SOURCE_BEFORE.json");after=document("SOURCE_AFTER.json")
    expected={n:identity(w) for n,w in source_words.items()}
    need(before==after==expected,"All five exact source words before and after")
    for n,pin in expected.items():
        need(files["source_"+n]==pin,"All five source snapshots retained")
    rows=[]
    for index,name in enumerate(CASES):
        row=document("CASE_%02d.json"%index)
        need(set(row)=={"name","passed","observations"} and row["name"]==name and row["passed"] is True,
             "Every original case passed under the fixed source")
        rows.append(row["observations"])
    need(rows[9]["HIA_executed"] is False and rows[9]["expected_rejection"]["type"]=="ValueError"
         and bool(rows[9]["expected_rejection"]["trace"])
         and "oversized_denominator_input" in rows[9],"Complete original common-M rejection")
    invalid=rows[10]
    need(type(invalid) is list and [x["name"] for x in invalid]==list(REJECTIONS),
         "Exactly ten declared invalid-input observations")
    for row in invalid:
        need(row["type"] in ("ValueError","TypeError") and type(row["trace"]) is str
             and bool(row["trace"]) and "input" in row,"Original invalid input and full trace")
    stdout,_=read(stdout_path,1048576);stderr,_=read(stderr_path,1048576)
    need(parse(stdout)==result and stderr==b"","Complete successful original stdout/stderr")
    return dict(passed=True,files=19,bytes=found["bytes"],cases=11,expected_rejections=11,
        source_files=5,all_original_case_observations_retained=True,
        completion_evidence_not_independent_mathematical_reproof=True,
        candidate_or_CE_reexecuted_by_outer=False,
        result=files["QUALIFICATION.json"],stdout=identity(stdout),stderr=identity(stderr))

def archive_all(root):
    excluded=('QUALIFICATION_ORIGINALS.private.zip','CONTROL_TERMINAL.json',
              'FINALIZATION_FAILURE.private.json','ARCHIVE_FAILURE.original.txt')
    current = inventory(root,excluded=excluded)
    raw = canonical(dict(schema='recursive-profile-once-original-files-v1',**current))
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
