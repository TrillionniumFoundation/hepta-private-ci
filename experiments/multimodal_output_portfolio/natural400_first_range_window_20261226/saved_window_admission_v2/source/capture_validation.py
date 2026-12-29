"""Read complete already-saved graphs. No codec, video, audio, selector or model call."""
from fractions import Fraction
from hashlib import sha256
import math
from pathlib import Path
import re
import struct
from fresh_io import parse,stable,checked,canonical
from window_validation import need

def digest(raw):return sha256(raw).hexdigest()

class Reader:
    def __init__(self,root):
        self.root=root;self.nodes=0;self.byte_records={}
    def decode(self,value,depth=0):
        self.nodes+=1
        need(depth<=64 and self.nodes<=300000,"Bounded complete retained graph")
        if value is None or type(value) in (bool,str):return value
        if type(value) is int:
            need(value.bit_length()<=4096,"Stored integer range");return value
        need(type(value) is dict and type(value.get("type")) is str,"Exact tagged saved node")
        tag=value["type"]
        if tag=="bytes":
            need(set(value)=={"type","record"},"Exact saved bytes tag")
            record=value["record"];raw=checked(self.root,record,16*1024*1024)
            prior=self.byte_records.get(record["name"])
            need(prior is None or prior==record,"Same byte path has one identity")
            self.byte_records[record["name"]]=record
            return raw
        if tag=="float64":
            need(set(value)=={"type","word"} and type(value["word"]) is str,"Exact saved F64 tag")
            x=float.fromhex(value["word"])
            need(math.isfinite(x) and x.hex()==value["word"],"Canonical finite saved F64 word")
            return x
        if tag=="Fraction":
            need(set(value)=={"type","numerator","denominator"},"Exact saved Fraction")
            a,b=value["numerator"],value["denominator"]
            need(type(a) is str and type(b) is str and len(a)<=1235 and len(b)<=1235
                 and re.fullmatch(r"0|-?[1-9][0-9]*",a) and re.fullmatch(r"[1-9][0-9]*",b),
                 "Canonical rational integer text")
            n,d=int(a),int(b)
            need(n.bit_length()<=4096 and d.bit_length()<=4096 and math.gcd(n,d)==1,"Canonical rational range")
            return Fraction(n,d)
        if tag in ("tuple","list"):
            need(set(value)=={"type","items"} and type(value["items"]) is list,"Exact saved sequence")
            xs=[self.decode(v,depth+1) for v in value["items"]]
            return tuple(xs) if tag=="tuple" else xs
        if tag=="dict":
            need(set(value)=={"type","items"} and type(value["items"]) is dict
                 and all(type(k) is str for k in value["items"]),"Exact saved mapping")
            return {k:self.decode(v,depth+1) for k,v in value["items"].items()}
        raise ValueError("Unsupported saved node; no replacement or codec recomputation")

def timestamp(value):
    need(type(value) is str,"Saved publisher timestamp")
    h,m,s=value.split(":")
    return 3600*int(h)+60*int(m)+Fraction(s)

def validate(root):
    window=root/"window"
    prefix=parse(stable(window/"ACTUAL_PREFIX.json",8*1024*1024))
    result=parse(stable(window/"RESULT.json",8*1024*1024))
    private=parse(checked(window,result["private_targets"],8*1024*1024))
    public=parse(checked(window,result["public_observations"],8*1024*1024))
    index=prefix["capture_index"]
    need(len(index)==31 and [v["sequence"] for v in index]==list(range(1,32)),"31 complete original capture identities")
    reader=Reader(window);saved={}
    for item in index:
        event=parse(checked(window,item["record"],8*1024*1024))
        need(set(event)=={"sequence","name","value"} and event["sequence"]==item["sequence"]
             and event["name"]==item["name"] and item["name"] not in saved,"Complete capture-index identity")
        saved[item["name"]]=reader.decode(event["value"])
    names=["private_annotation_originals","original_private_windows_return",
           "original_fourth_block_completed_before_open","extract_request",
           "original_video_pixels_return","original_audio_samples_return"]
    for k in range(1,9):
        names+=["codec_decode_request_%02d"%k,"codec_decode_return_%02d"%k,
                ("original_target_pack_return_" if k<=4 else "original_observed_pack_return_")+str((k-1)%4)]
    names+=["complete_extract_return"]
    need(list(saved)==names,"Original call order: video before audio, returned bytes before assertions")
    original_input=parse(stable(root/"INPUT_BINDING.original.json",262144))["window_input"]
    ann=saved["private_annotation_originals"]
    need(set(ann)=={"train","validation"},"Both original CSV byte returns")
    for split,raw in ann.items():
        need(type(raw) is bytes and len(raw)==original_input["annotations"][split]["bytes"]
             and digest(raw)==original_input["annotations"][split]["sha256"],"Original CSV bytes, no selector reexecution")
    selected=saved["original_private_windows_return"]
    need(type(selected) is tuple and len(selected)==16,"Original tuple of sixteen selector rows")
    need(canonical(selected[0])==canonical(private["row"]),"Exact original row projected by the JSON writer")
    row=selected[0]
    need(row["id"]=="P25_05" and row["candidate_index"]==0 and row["source_url"]==result["source"]["url"],
         "No reselection or changed physical source")
    start,end=Fraction(row["window_start_seconds_exact"]),Fraction(row["window_end_seconds_exact"])
    low,high=timestamp(row["annotation"]["start_timestamp"]),timestamp(row["annotation"]["stop_timestamp"])
    need(end-start==1 and start==(low+high-1)/2 and low+Fraction(1,10)<=start<end<=high-Fraction(1,10),
         "Saved exact original action-centered window")
    need(saved["extract_request"]=={"virtual_path":"range-pinned:P25_05","row":row,"source":result["source"]},
         "Retained request and complete actual row")
    complete=saved["complete_extract_return"]
    need(type(complete) is tuple and len(complete)==3,"Original complete extract tuple")
    inputs,targets,trace=complete
    need(type(inputs) is list and type(targets) is list and len(inputs)==len(targets)==4
         and all(type(v) is bytes for v in inputs+targets),"Eight exact original payloads")
    need(canonical(trace)==canonical(private["trace"])
         and canonical(trace["video"])==canonical(result["video_audit"])
         and canonical(trace["audio"])==canonical(result["audio_audit"])
         and trace["window"]==[str(start),str(end)],
         "Same saved PTS/audio trace in complete return/private/result")
    for mode in range(4):
        need(inputs[mode]==checked(window,public["inputs"][mode],32768)
             and targets[mode]==checked(window,private["targets"][mode],32768)
             and inputs[mode]==saved["original_observed_pack_return_"+str(mode)]
             and targets[mode]==saved["original_target_pack_return_"+str(mode)],
             "Complete original public/private payload equality")
    decoded=[]
    for k,(raw,mode) in enumerate(zip(targets+inputs,list(range(4))*2),1):
        req=saved["codec_decode_request_%02d"%k];ret=saved["codec_decode_return_%02d"%k]
        need(req=={"mode":mode,"raw":raw} and type(ret) is tuple and len(ret)==3
             and ret[0] is True and ret[2]=="ok" and type(ret[1]) is tuple,"Actual saved codec request/return")
        vals=ret[1];need(all(type(v) is int for v in vals),"Saved codec scalar type")
        if mode==0:
            need(tuple(raw)==vals and 1<=len(raw)<=63,"Saved UTF8 decoded bytes")
        elif mode==2:
            need(len(vals)==16000 and all(-32768<=v<=32767 for v in vals),"Saved signed PCM output")
        else:
            need(len(vals)==(3072 if mode==1 else 12288) and all(0<=v<=255 for v in vals),"Saved RGB byte output")
        decoded.append(vals)
    image,video,vi=saved["original_video_pixels_return"]
    audio,au=saved["original_audio_samples_return"]
    need(vi==trace["video"] and au==trace["audio"] and type(image) is bytes and len(image)==3072
         and type(video) is bytes and len(video)==12288 and type(audio) is bytes and len(audio)==32000,
         "Actual raw video/audio return identities")
    need(bytes(decoded[1])==image and bytes(decoded[3])==video
         and struct.pack("<16000h",*decoded[2])==audio,"Stored decoded values agree with stored original pixels/PCM")
    v=trace["video"];a=trace["audio"]
    need(v["stream"]["start_time"]==0 and a["stream"]["start_time"]==0
         and v["stream"]["thread_count"]==a["stream"]["thread_count"]==1,
         "Original time origin and one-thread decoding")
    queries={"v0":start+Fraction(1,8),"v1":start+Fraction(3,8),"v2":start+Fraction(5,8),
             "v3":start+Fraction(7,8),"image":start+Fraction(1,2)}
    need(len(v["selected"])==5 and {z["role"] for z in v["selected"]}==set(queries),"Five original real-PTS samples")
    for z in v["selected"]:
        q=queries[z["role"]];t=Fraction(z["pts"])*Fraction(z["time_base"])
        declared=t+Fraction(z["duration_ticks"])*Fraction(z["time_base"])
        next_time=Fraction(z["next_pts"])*Fraction(z["next_time_base"])
        need(Fraction(z["query_seconds"])==q and Fraction(z["seconds"])==t
             and Fraction(z["next_seconds"])==next_time and Fraction(z["declared_coverage_end_seconds"])==declared
             and Fraction(z["effective_coverage_end_seconds"])==min(declared,next_time)
             and z["duration_ticks"]>0 and t<=q<min(declared,next_time),
             "Saved positive-duration PTS coverage; no hole")
        pixels=image if z["role"]=="image" else video[3072*int(z["role"][1:]):3072*(int(z["role"][1:])+1)]
        need(digest(pixels)==z["rgb32_sha256"],"Saved selected frame and real returned RGB words")
    rule=a["coordinate_rule"]
    need(a["interpolation_count"]==16000 and rule["query_count"]==16000
         and Fraction(rule["query_first"])==start+Fraction(1,32000)
         and Fraction(rule["query_step"])==Fraction(1,16000)
         and Fraction(a["decoded_support_end_seconds"])>=end
         and Fraction(a["maximum_bracket_span_seconds"])==Fraction(1,a["native_rate"]),
         "Original 16kHz midpoint and adjacent native-time bracket trace")
    return {"complete_saved_captures":31,"typed_graph_nodes_read":reader.nodes,"byte_objects_read":len(reader.byte_records),
            "actual_original_codec_returns_verified":8,"actual_video_pts_rows_checked":5,"original_window_seconds":[str(start),str(end)],
            "new_codec_calls":0,"new_container_opens":0,"new_window_selectors":0,"new_media_GETs":0,
            "public_payloads":[{"bytes":len(x),"sha256":digest(x)} for x in inputs],
            "private_payload_commitments":[{"bytes":len(x),"sha256":digest(x)} for x in targets],
            "scope":"Hash/identity and saved scalar/trace consistency; no pixel conversion or PCM interpolation recomputation"}
