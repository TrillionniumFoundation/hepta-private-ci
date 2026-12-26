"""Fixed public-metadata selection. No media, annotation or model is read here."""
import csv
from fractions import Fraction as Q
from hashlib import sha256
import io
import json
import re

SEED="b771424066aaf088314793cdd15471ae9925292f0612f66767ff68e8c91149f2"
PINS={
 "video_info":(27721,"75fd040f6662cb407b4ca2eed4811ca94df280a1aba00b6bf8a5cd286deff382"),
 "splits":(58813,"7f03f09311ebe28d9a4b4b825041dd476fdee8b828d725de2e0bd89d253593f8"),
 "publisher":(236630,"3f9c31899ff5807c8f0fed5d26a8fe62300f3f4c40dc3eea767345212c2e83c7"),
 "old_candidates":(37741,"0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed"),
 "old_bank":(61803,"c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc")}
BASES={"55":"https://data.bris.ac.uk/datasets/3h91syskeag572hl6tvuovwv4d/",
       "100":"https://data.bris.ac.uk/datasets/2g1n6qdydwa9u22shpxqzp0t8m/"}
OLD_GROUPS=("P02","P03","P04","P06","P07","P08","P09","P11","P12","P14","P15","P16","P22","P26","P28","P32")

def exact_bytes(name,raw):
    if type(raw) is not bytes or (len(raw),sha256(raw).hexdigest())!=PINS[name]:
        raise ValueError("Exact published metadata bytes: "+name)
    return raw.decode("utf-8","strict")

def table(text,fields):
    reader=csv.DictReader(io.StringIO(text,newline=""))
    if reader.fieldnames!=list(fields):raise ValueError("Exact metadata columns")
    rows=list(reader)
    if any(set(r)!=set(fields) or any(v is None for v in r.values()) for r in rows):
        raise ValueError("Complete metadata row")
    return rows

def registry(raws):
    if type(raws) is not dict or set(raws)!=set(PINS):raise ValueError("Five pinned metadata inputs")
    texts={name:exact_bytes(name,raws[name]) for name in PINS}
    info=table(texts["video_info"],("video_id","duration","fps","resolution"))
    splits=list(csv.DictReader(io.StringIO(texts["splits"],newline="")))
    publishers=table(texts["publisher"],("md5","file_remote_path","version"))
    old=json.loads(texts["old_candidates"]);bank=json.loads(texts["old_bank"])
    if (old["schema"]!="epic-kitchens-natural-candidate16-metadata-v1"
        or bank["schema"]!="epic16-neural-media-bank-v1" or len(old["selected"])!=16
        or len(bank["packets"])!=16 or bank["actual_forward_count"]!=64):
        raise ValueError("Original exposed cohort identity")
    old_groups=[]
    for a,b in zip(old["selected"],bank["packets"]):
        if (a["id"]!=b["video_id"] or a["participant_id"]!=b["participant_id"]
            or a["source_group"]!="participant:"+b["participant_id"]):
            raise ValueError("Original participant grouping differs")
        old_groups.append(a["participant_id"])
    if tuple(sorted(old_groups))!=OLD_GROUPS:raise ValueError("All sixteen exposed participants excluded")
    split_map={r["video_id"]:r for r in splits}
    if len(split_map)!=len(splits):raise ValueError("Duplicate public split")
    published={}
    for row in publishers:
        path=row["file_remote_path"]
        match=re.fullmatch(r"(?:videos/(?:train|test)/)?(P[0-9]{2})/(?:videos/)?(P[0-9]{2}_[0-9]+)\.MP4",path)
        if not match:continue
        participant,video=match.groups()
        if video.split("_")[0]!=participant or video in published:
            raise ValueError("Unique publisher MP4 and participant")
        if row["version"] not in BASES or not re.fullmatch(r"[0-9a-f]{32}",row["md5"]):
            raise ValueError("Exact publisher version and MD5")
        published[video]=dict(row)
    if len(info)!=700 or len(split_map)!=700 or len(published)!=700:
        raise ValueError("Frozen full metadata extents")
    records=[];seen=set()
    for row in info:
        video=row["video_id"]
        if not re.fullmatch(r"P[0-9]{2}_[0-9]+",video) or video in seen:
            raise ValueError("Unique canonical video ID")
        seen.add(video);participant=video.split("_")[0]
        duration=Q(row["duration"]);fps=Q(row["fps"])
        if duration<=0 or fps<=0 or not re.fullmatch(r"[0-9]+x[0-9]+",row["resolution"]):
            raise ValueError("Positive published duration/fps and resolution")
        sp=split_map[video]
        if any(sp.get(k) not in ("TRUE","FALSE") for k in ("ar_train","ar_val","ar_test")):
            raise ValueError("Exact public split booleans")
        if sum(sp[k]=="TRUE" for k in ("ar_train","ar_val","ar_test"))!=1:
            raise ValueError("Unique original action-recognition split")
        if participant in old_groups or sp["ar_test"]=="TRUE" or duration<Q(6,5):continue
        pub=published[video]
        records.append({"episode_id":video,"participant_id":participant,
            "group_id":"participant:"+participant,"public_split":"train" if sp["ar_train"]=="TRUE" else "validation",
            "duration_word":row["duration"],"fps_word":row["fps"],"resolution_word":row["resolution"],
            "source_url":BASES[pub["version"]]+pub["file_remote_path"],
            "publisher_md5":pub["md5"],"publisher_version":pub["version"],
            "rank":sha256((SEED+"\0rank\0"+video).encode()).hexdigest(),
            "media_size_bytes":None,"media_sha256":None,"frame_count":None})
    if len(records)>4096:raise ValueError("Registry metadata cap")
    return tuple(records)

def freeze_selection(raws):
    registry_rows=registry(raws)
    selected=[];groups=set()
    for row in sorted(registry_rows,key=lambda r:(r["rank"],r["episode_id"])):
        if row["group_id"] in groups:continue
        groups.add(row["group_id"]);selected.append(dict(row))
        if len(selected)==16:break
    if len(selected)!=16:raise ValueError("Sixteen distinct unexposed participant groups; no fallback")
    body={"schema":"natural400.fresh-selected-metadata.v2","selection_seed":SEED,
          "old_bank_sha256":PINS["old_bank"][1],"selected":selected,
          "new_annotation_or_media_read":False,"automatic_substitution":False,
          "frame_count_unknown_not_duration_times_fps":True}
    raw=(json.dumps(body,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    return raw,sha256(raw).hexdigest()
