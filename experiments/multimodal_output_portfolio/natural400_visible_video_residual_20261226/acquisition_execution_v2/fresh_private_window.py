"""Private-preparation role only. Run only after selected metadata and source freeze."""
import csv
from fractions import Fraction as Q
from hashlib import sha256
import io
import json
import re

PINS={"train":(8415872,"a3a7ef2e397bd8af12bd0496b09d61b1f2c1f3f6e1726fa86af50a27f4855e87"),
      "validation":(1184998,"35f7932ba0a1127a96cac215a98d35398946f343e3cea9ad6688ed17eee9d75d")}
FIELDS=("narration_id","participant_id","video_id","narration_timestamp","start_timestamp",
        "stop_timestamp","start_frame","stop_frame","narration","verb","verb_class","noun",
        "noun_class","all_nouns","all_noun_classes")

def timestamp(word):
    if type(word) is not str or not re.fullmatch(r"[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?",word):
        raise ValueError("Exact annotation timestamp")
    h,m,s=word.split(":")
    if not 0<=int(m)<60 or not 0<=Q(s)<60:raise ValueError("Timestamp range")
    return 3600*int(h)+60*int(m)+Q(s)

def private_windows(selected_raw,selected_sha,annotation_raws):
    """Never call in the encoder/generator. Whole annotation bytes stay private."""
    if type(selected_raw) is not bytes or sha256(selected_raw).hexdigest()!=selected_sha:
        raise ValueError("Actual pre-acquisition selected manifest pin")
    selected=json.loads(selected_raw)
    if selected["schema"]!="natural400.fresh-selected-metadata.v2" or len(selected["selected"])!=16:
        raise ValueError("Exactly sixteen frozen videos")
    if type(annotation_raws) is not dict or set(annotation_raws)!=set(PINS):
        raise ValueError("Two exact private annotation originals")
    by_video={r["episode_id"]:[] for r in selected["selected"]}
    for split,raw in annotation_raws.items():
        if type(raw) is not bytes or (len(raw),sha256(raw).hexdigest())!=PINS[split]:
            raise ValueError("Pinned complete annotation input")
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8","strict"),newline=""))
        # The original CSV may have a preserved numeric index column.
        names=reader.fieldnames
        if names is None or tuple(names[-len(FIELDS):])!=FIELDS:
            raise ValueError("Declared complete annotation columns")
        for line,row in enumerate(reader,2):
            video=row.get("video_id")
            if video in by_video:
                by_video[video].append((split,line,row))
    out=[]
    for ordinal,item in enumerate(selected["selected"]):
        eligible=[]
        for split,line,row in by_video[item["episode_id"]]:
            if split!=item["public_split"] or row["participant_id"]!=item["participant_id"]:
                raise ValueError("Private annotation/public group split mismatch")
            a,b=timestamp(row["start_timestamp"]),timestamp(row["stop_timestamp"])
            narration=row["narration"];raw=narration.encode("utf-8","strict")
            if (b-a<Q(6,5) or not 1<=len(raw)<=63 or any(c in narration for c in "\r\n\0")):continue
            t0=(a+b-1)/2;t1=t0+1
            if not (0<=a<t0<t1<b<=Q(item["duration_word"]) and min(t0-a,b-t1)>=Q(1,10)):continue
            eligible.append((a,row["narration_id"],line,row,t0,t1,raw))
        if not eligible:raise ValueError("Selected video lacks a legal fixed window; no replacement")
        a,nid,line,row,t0,t1,raw=min(eligible,key=lambda v:(v[0],v[1]))
        out.append({"id":item["episode_id"],"participant_id":item["participant_id"],
                    "experimental_split":"prospective","source_group":item["group_id"],"resolution":item["resolution_word"],
                    "candidate_index":ordinal,"annotation":dict(row),"annotation_source_line":line,
                    "annotation_source_split":item["public_split"],"window_start_seconds_exact":str(t0),
                    "window_end_seconds_exact":str(t1),"target_utf8_hex":raw.hex(),
                    "target_utf8_bytes":len(raw),"target_tokens_with_one_eos":list(raw)+[256],
                    "source_url":item["source_url"],"publisher_md5":item["publisher_md5"],
                    "video_query_offsets_seconds":("1/8","3/8","5/8","7/8"),
                    "image_query_offset_seconds":"1/2","window_seconds":"1",
                    "target_or_annotation_visible_to_generator":False})
    return tuple(out)

def public_observed_manifest(rows,selected_sha,preparation_identity):
    """rows contain only actual damaged payload descriptors, never target paths."""
    if type(rows) is not tuple or len(rows)!=16:raise ValueError("All prepared observed rows")
    required={"ordinal","episode_id","group_id","inputs","private_target_commitment"}
    for i,row in enumerate(rows):
        if type(row) is not dict or set(row)!=required or row["ordinal"]!=i or len(row["inputs"])!=4:
            raise ValueError("Observed-only exact manifest schema")
        for d in row["inputs"]:
            if type(d) is not dict or set(d)!={"name","bytes","sha256"} or type(d["name"]) is not str:
                raise ValueError("Observed payload descriptors only")
            if any(s in d["name"].split("/") for s in ("","..","targets","annotations")) or d["name"].startswith("/"):
                raise ValueError("Canonical observed-only relative path")
    return {"schema":"natural400.fresh-observed-media.v2","selected_manifest_sha256":selected_sha,
            "preparation_identity":preparation_identity,"rows":rows,"target_accesses_by_encoder":0,
            "target_path_or_annotation_in_manifest":False}
