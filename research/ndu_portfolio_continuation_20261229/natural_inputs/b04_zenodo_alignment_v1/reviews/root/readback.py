"""Independent readback of the fixed alignment metadata; no author module import."""
import collections
import hashlib
import io
import json
import os
import re
import time
import zipfile
from fractions import Fraction
from pathlib import Path, PurePosixPath

ROOT = Path("/workspace/scratch/ca8ebade3ce1/natural_persistent/b04_zenodo_alignment_audit_v1")
OUT = Path("/workspace/scratch/ca8ebade3ce1/root_reviews/b04_alignment_v1")
ALIGN = Path("/workspace/shared/b04_zenodo_alignment_acquisition_v1/lombardgrid_alignment.zip")
META = Path("/workspace/shared/b04_zenodo_metadata_acquisition_v1/lombardgrid_json.zip")
SPLITS = {"train":("s2","s3","s6","s7"),"dev":("s4","s8"),"test":("s5","s10")}
START = time.monotonic()
CHECKS = []
BEFORE = {}
def ck(name, ok):
    CHECKS.append({"name":name,"pass":bool(ok)})
    if not ok:
        raise AssertionError(name)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def read(p):
    raw = p.read_bytes()
    BEFORE[str(p)] = {"bytes":len(raw),"sha256":sha(raw)}
    return raw
def unique(pairs):
    d = {}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k] = v
    return d
class Num(str):
    pass
def loads(b, numeric=False):
    kwargs = {"object_pairs_hook":unique,"parse_constant":lambda x:(_ for _ in ()).throw(ValueError(x))}
    if numeric:
        kwargs.update(parse_int=Num,parse_float=Num)
    return json.loads(b.decode("utf-8"),**kwargs)
manifest_raw=read(ROOT/"MANIFEST_V1.json")
ck("manifest_sha",sha(manifest_raw)=="0d62f72ad73b59bbcaa8bbb940e6dd65bdeabc327c881f6ae3dd2750ec22f094")
manifest=loads(manifest_raw)
ck("payload16",len(manifest["files"])==16 and len({r["relative_path"] for r in manifest["files"]})==16)
loaded={}
total=0
for row in manifest["files"]:
    b=read(ROOT/row["relative_path"])
    ck("payload:"+row["relative_path"],len(b)==row["bytes"] and sha(b)==row["sha256"] and len(b.decode().splitlines())==row["lines"])
    total+=len(b)
    if row["relative_path"].endswith(".json"):
        loaded[row["relative_path"]]=loads(b)
ck("payload_total",total==4411233==manifest["payload_bytes"])
ab=read(ALIGN); mb=read(META)
ck("alignment_pin",len(ab)==2532345 and sha(ab)=="2205fa509c74c9d5d74ece299af7da530d76f651e38391d2b364a7417b0d6309")
ck("metadata_pin",len(mb)==64938 and sha(mb)=="1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6")
ck("official_md5",hashlib.md5(ab).hexdigest()=="0cd68f258d1dbf15f05c3681f8715bab")
for row in loaded["SOURCE_INPUT_FREEZE_V1.json"]["files"]:
    b=read(Path(row["path"]))
    ck("preexecution_pin:"+row["path"],len(b)==row["bytes"] and sha(b)==row["sha256"])
records=loaded["results/ALIGNMENT_RECORDS_V1.json"]["rows"]
record_map={r["member"]:r for r in records}
ck("record788",len(records)==788==len(record_map))
rows=[]; member_ids=[]
with zipfile.ZipFile(io.BytesIO(mb)) as z:
    for split,speakers in SPLITS.items():
        for speaker in speakers:
            name="lombardgrid/json/"+speaker+".json"
            inf=z.getinfo(name); b=z.read(inf); data=loads(b)
            ck("metadata100:"+speaker,len(data)==100)
            member_ids.append({"member":name,"bytes":len(b),"sha256":sha(b),"crc32":format(inf.CRC,"08x")})
            for i,d in enumerate(data):
                ck("row_fields:"+speaker+":"+str(i),set(d)=={"SPKR","BLOCK","INDEX","SUBINDEX","COND","UTTERANCE","STATUS","TRANSCRIPTION"} and all(type(x) is str for x in d.values()) and d["SPKR"]==speaker)
                rows.append({"split":split,"metadata_member":name,"row_index_zero_based":i,"raw":d})
ck("metadata_member_identities",member_ids==loaded["results/SOURCE_IDENTITIES_V1.json"]["metadata_members"])
phones=collections.Counter(); first_phones=collections.Counter(); last_phones=collections.Counter()
styles=collections.Counter(); gaps=collections.Counter(); segment_counts=[]; end_values=[]; first_values=[]
on_grid=0; numeric_count=0; body_bytes=0; rawsegments=0
shapes={"all_offsets_nonnegative":0,"all_durations_positive":0,"offsets_strictly_increasing":0}
selected=[]
with zipfile.ZipFile(io.BytesIO(ab)) as z:
    infos=z.infolist()
    central=[]
    ck("central5362",len(infos)==5362 and len({i.filename for i in infos})==5362)
    for i in infos:
        path=PurePosixPath(i.filename)
        ck("central_safe:"+i.filename,not path.is_absolute() and ".." not in path.parts and "\\" not in i.filename and not i.flag_bits&1 and ((i.external_attr>>16)&0o170000)!=0o120000 and i.compress_type in (0,8))
        central.append({"name":i.filename,"bytes":i.file_size,"compressed_bytes":i.compress_size,"crc32":format(i.CRC,"08x"),"directory":i.is_dir(),"compression_method":i.compress_type,"header_offset":i.header_offset})
    ck("central_exact",central==loaded["results/ZIP_DIRECTORY_V1.json"]["rows"])
    ck("central_sizes",sum(i.file_size for i in infos)==7574471 and max(i.file_size for i in infos)==1836)
    speakers={s for group in SPLITS.values() for s in group}
    selected=[i for i in infos if not i.is_dir() and PurePosixPath(i.filename).name.split("_")[0] in speakers]
    ck("selected_names",len(selected)==788 and {i.filename for i in selected}==set(record_map))
    for inf in selected:
        b=z.read(inf); body_bytes+=len(b); val=loads(b,True); stem=PurePosixPath(inf.filename).stem
        rec=record_map[inf.filename]
        ck("body_identity:"+inf.filename,len(b)==rec["bytes"] and sha(b)==rec["sha256"] and format(inf.CRC,"08x")==rec["crc32"])
        ck("single_top_key:"+inf.filename,list(val)==[stem] and rec["top_key"]==stem)
        segments=val[stem]; segment_counts.append(len(segments)); rawsegments+=len(segments)
        offsets=[]; durations=[]; expected_segments=[]
        for s in segments:
            if set(s)!={"duration","offset","phone"} or type(s["phone"]) is not str or not all(type(s[k]) is Num for k in ("duration","offset")):
                raise AssertionError("segment schema")
            expected_segments.append({"offset_literal":str(s["offset"]),"duration_literal":str(s["duration"]),"phone":s["phone"]})
            offsets.append(Fraction(s["offset"])); durations.append(Fraction(s["duration"]))
            phones[s["phone"]]+=1
            for key in ("duration","offset"):
                numeric_count+=1
                on_grid+=(Fraction(s[key])*100).denominator==1
                styles["decimal_or_exponent" if any(c in s[key] for c in ".eE") else "integer"]+=1
        first_phones[segments[0]["phone"]]+=1; last_phones[segments[-1]["phone"]]+=1
        gs=[offsets[k+1]-offsets[k]-durations[k] for k in range(len(segments)-1)]
        gc={"zero":sum(x==0 for x in gs),"positive":sum(x>0 for x in gs),"negative":sum(x<0 for x in gs)}
        gaps.update(gc)
        first_values.append(offsets[0]); end_values.append(offsets[-1]+durations[-1])
        properties={"all_offsets_nonnegative":all(x>=0 for x in offsets),"all_durations_positive":all(x>0 for x in durations),"offsets_strictly_increasing":all(offsets[k+1]>offsets[k] for k in range(len(offsets)-1))}
        for k,v in properties.items(): shapes[k]+=v
        ck("record_fields:"+inf.filename,expected_segments==rec["segments"] and rec["segment_count"]==len(segments)
           and Fraction(rec["first_offset"])==offsets[0] and Fraction(rec["last_end"])==end_values[-1]
           and Fraction(rec["duration_min"])==min(durations) and all(rec[k]==v for k,v in properties.items())
           and rec["exact_decimal_gap_counts"]==gc and rec["nonzero_gaps"]==[]
           and rec["explicit_time_units"] is None and rec["explicit_time_origin"] is None and rec["media_sync_verified"] is False)
linked=[]
for item in rows:
    d=item["raw"]
    expected="lombardgrid/alignment/"+d["SPKR"]+"_"+d["COND"]+"_"+d["UTTERANCE"]+".json"
    diagnostic=None
    if d["STATUS"]=="WRONG" and re.fullmatch("[a-z0-9]{6}",d["TRANSCRIPTION"]):
        name="lombardgrid/alignment/"+d["SPKR"]+"_"+d["COND"]+"_"+d["TRANSCRIPTION"]+".json"
        diagnostic={"name":name,"exists":name in record_map,"same_as_expected":name==expected,"used_for_match":False}
    linked.append({**item,"expected_member":expected,"exact_literal_match":expected in record_map,
                   "alignment_sha256":record_map[expected]["sha256"] if expected in record_map else None,
                   "transcription_name_diagnostic_only":diagnostic,"physical_media_identity_verified":False})
ck("all800_literal_links",linked==loaded["results/ROW_MATCHES_V1.json"]["rows"])
summary=loaded["results/ALIGNMENT_SUMMARY_V1.json"]
missing=[x for x in linked if not x["exact_literal_match"]]
wrongmatched=[x for x in linked if x["raw"]["STATUS"]=="WRONG" and x["exact_literal_match"]]
extras=sorted(set(record_map)-{x["expected_member"] for x in linked})
ck("785_matches",sum(x["exact_literal_match"] for x in linked)==785==summary["exact_matched_rows"])
ck("15_missing",len(missing)==15 and missing==summary["missing_rows"] and all(x["raw"]["STATUS"]=="WRONG" for x in missing))
ck("wrong4_same_name",len(wrongmatched)==4 and wrongmatched==summary["wrong_rows_with_exact_alignment"])
ck("extras3",len(extras)==3 and extras==summary["extra_selected_alignment_members"])
ck("all781_correct",sum(x["raw"]["STATUS"]=="CORRECT" and x["exact_literal_match"] for x in linked)==781)
groups={}
for name in [s for ss in SPLITS.values() for s in ss]+list(SPLITS):
    gr=[x for x in linked if x["raw"]["SPKR"]==name or x["split"]==name]
    groups[name]={"records":len(gr),"matched":sum(x["exact_literal_match"] for x in gr),
                  "missing":sum(not x["exact_literal_match"] for x in gr),
                  "status_by_match":dict(collections.Counter(x["raw"]["STATUS"]+("_matched" if x["exact_literal_match"] else "_missing") for x in gr))}
ck("all_group_counts",groups==summary["by_group"])
pairs=collections.defaultdict(list)
for x in linked: pairs[(x["raw"]["SPKR"],x["raw"]["UTTERANCE"])].append(x)
complete=[a for a in pairs.values() if len(a)==2 and {x["raw"]["COND"] for x in a}=={"p","l"}]
pair_counts={"exact_p_l_pairs":len(complete),
             "both_exact_alignment":sum(all(x["exact_literal_match"] for x in a) for a in complete),
             "both_CORRECT_and_exact_alignment":sum(all(x["exact_literal_match"] and x["raw"]["STATUS"]=="CORRECT" for x in a) for a in complete)}
ck("pair399_386_382",pair_counts=={"exact_p_l_pairs":399,"both_exact_alignment":386,"both_CORRECT_and_exact_alignment":382}==summary["pair_counts"])
metric=summary["time_and_phone_metrics"]
ck("16361_segments",rawsegments==16361 and (min(segment_counts),max(segment_counts))==(15,26))
ck("all_numeric_tokens",numeric_count==32722==on_grid==metric["time_values_total"]==metric["time_values_on_exact_0_01_grid"])
ck("all_gap_counts",dict(gaps)=={"zero":15573,"positive":0,"negative":0}==metric["gap_counts"] and Fraction(metric["max_absolute_gap"])==0)
ck("phone_frequencies",dict(phones)==metric["phone_counts"] and len(phones)==62)
ck("first_end_and_shape",set(first_values)=={Fraction(0)} and summary["first_offset_counts"]=={"0":788}
   and min(end_values)==Fraction(149,100)==Fraction(summary["last_end_min"])
   and max(end_values)==Fraction(386,100)==Fraction(summary["last_end_max"])
   and shapes==summary["shape_checks"]=={k:788 for k in shapes})
ck("unknown_units_preserved",all(summary[k] is None for k in ("explicit_time_units","explicit_time_origin","physical_audio_video_sync")) and summary["normalization_or_transcription_replacement"] is False and summary["row_selection_changed"] is False)
owners=collections.defaultdict(list)
for x in linked: owners[x["expected_member"]].append(x)
def rowref(x):
    r=x["raw"]
    return {"speaker":r["SPKR"],"row_index_zero_based":x["row_index_zero_based"],"STATUS":r["STATUS"],
            "UTTERANCE":r["UTTERANCE"],"TRANSCRIPTION":r["TRANSCRIPTION"],"COND":r["COND"]}
diagnostics=[]
for x in linked:
    d=x["transcription_name_diagnostic_only"]
    if d is None: continue
    os_=owners.get(d["name"],[])
    other=[y for y in os_ if (y["metadata_member"],y["row_index_zero_based"])!=(x["metadata_member"],x["row_index_zero_based"])]
    diagnostics.append({"source_row":rowref(x),"candidate_member":d["name"],"candidate_exists":d["exists"],
                        "same_as_prompt_member":d["same_as_expected"],"prompt_name_owners":[rowref(y) for y in os_],
                        "other_prompt_name_owners":[rowref(y) for y in other],"binding_was_changed":False})
ambiguity=loaded["results/FILENAME_AMBIGUITIES_V1.json"]
ck("all_name_ownership",diagnostics==ambiguity["diagnostics"] and len(diagnostics)==15)
ck("diagnostic_counts",sum(d["candidate_exists"] for d in diagnostics)==15==ambiguity["transcription_candidates_exist"]
   and sum(d["same_as_prompt_member"] for d in diagnostics)==2==ambiguity["candidates_same_as_original_prompt"]
   and sum(bool(d["other_prompt_name_owners"]) for d in diagnostics)==10==ambiguity["candidates_owned_by_another_prompt_row"]
   and sum(not d["prompt_name_owners"] for d in diagnostics)==3==ambiguity["candidates_without_original_prompt_owner"])
ck("phone_end_and_lexical_counts",dict(first_phones)==ambiguity["first_phone_counts"] and dict(last_phones)==ambiguity["last_phone_counts"]
   and dict(styles)==ambiguity["number_literal_style_counts"]=={"integer":900,"decimal_or_exponent":31822})
ck("no_take_resolution",ambiguity["physical_take_resolution"] is None and ambiguity["time_units"] is None and ambiguity["new_zip_body_reads"]==0)
work={"alignment_bytes_read":body_bytes,"alignment_members_read":788,"media_reads":0,
      "metadata_bytes_read":sum(x["bytes"] for x in member_ids),"metadata_members_read":8,
      "model_calls":0,"network_requests":0,"segments_inspected":rawsegments}
ck("work_from_original_bodies",work==summary["work"]==loaded["results/AUDIT_RUN_RECEIPT_V1.json"]["work"])
ck("body_totals",body_bytes==1118338 and sum(x["bytes"] for x in member_ids)==171553)
history=loaded["INSPECTION_HISTORY_V1.json"]
events=[e for e in history["events"] if e["phase"]=="canonical_metadata_audit"]
ck("recorded_author_exit",len(events)==1 and events[0]["exit_code"]==0)
ck("prior_inspection_not_hidden",history["total_alignment_body_reads_in_this_alignment_task"]==789)
for path,expected in BEFORE.items():
    b=Path(path).read_bytes()
    ck("original_unchanged:"+path,len(b)==expected["bytes"] and sha(b)==expected["sha256"])
report={
    "schema":"b04.alignment.root-independent-readback.v1","status":"PASS_FIXED_METADATA_SCOPE",
    "reviewer":"root","source_root":str(ROOT),"manifest_sha256":sha(manifest_raw),
    "full_source_read":{"audit_alignment_py_lines":283,"derive_filename_ambiguities_py_lines":72,"report_lines":141},
    "originals_before_after":[{"path":p,**r} for p,r in sorted(BEFORE.items())],
    "checks":CHECKS,"checks_count":len(CHECKS),"all_checks_pass":all(r["pass"] for r in CHECKS),
    "independent_root_work":work,"auditor_imports":0,"auditor_reexecutions":0,
    "ast_calls":0,"candidate_reference_calls":0,"media_decode_calls":0,"models":0,"training":0,
    "root_elapsed_seconds":time.monotonic()-START,
    "findings":{"matched":785,"missing_wrong":15,"same_name_wrong":4,"extra_selected_files":3,
                "other_prompt_name_reuse":10,"pairs":pair_counts,"segments":16361,
                "time_units":None,"time_origin":None,"physical_sync":None,"physical_take_resolution":None},
    "source_primary_paper":{"url":"https://eprints.whiterose.ac.uk/id/eprint/131924/1/jasa-el-slash-8.pdf",
                            "root_web_ref":"turn848767530view1","basis":"Author collection/post-processing description only; per-media clocks unmeasured."},
    "observation_limits":["Only788 selected alignment bodies read; other4573 bodies were not parsed or CRC-qualified",
                          "Author exit0 is retained in its inspection history; this root run has its own authoritative exit",
                          "No source time-unit or physical-take substitution was made",
                          "No acceptance of natural IID calibration, model quality, or full physical cost"]
}
OUT.mkdir(parents=True,exist_ok=True)
b=(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode()
path=OUT/"ROOT_ALIGNMENT_METADATA_REVIEW_V1.json"
with path.open("xb") as f:
    f.write(b); f.flush(); os.fsync(f.fileno())
assert path.read_bytes()==b
print(json.dumps({"path":str(path),"bytes":len(b),"sha256":sha(b),"status":report["status"],"checks":len(CHECKS),"alignment_bodies":788,"metadata_bodies":8,"models":0}))
