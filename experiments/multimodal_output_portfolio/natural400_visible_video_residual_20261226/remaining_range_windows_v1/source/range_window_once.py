"""One private original window and the original PTS/codec arithmetic, with durable returns."""
from fractions import Fraction as F
from hashlib import sha256
import math
from pathlib import Path
from fresh_io import parse, canonical
from range_file import AvRangeProxy, error
from range_resumable import ResumableRangeCache as RangeCache
import fresh_private_window as windows
import epic_media_windows as extraction

SELECTED_SHA="7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"
FIRST_SHA="7ca0296666547d196e7bb6d9627394fc17c9205a92bb7e062ed368fb86e4b53a"
FIRST_URL="https://data.bris.ac.uk/datasets/3h91syskeag572hl6tvuovwv4d/videos/train/P25/P25_05.MP4"
FIRST_ETAG='"59e0dc51-14ead9918"'
FIRST_SIZE=5614967064

class Captures:
    def __init__(self,output):
        self.output=output;self.serial=0;self.blobs={};self.index=[]
    def capture(self,name,value):
        self.serial+=1
        sequence=self.serial
        def walk(v):
            if type(v) is bytes:
                key=sha256(v).hexdigest()
                if key not in self.blobs:
                    self.blobs[key]=self.output.put("private/bytes/"+key+".bin",v)
                return {"type":"bytes","record":self.blobs[key]}
            if v is None or type(v) in (bool,int,str):return v
            if type(v) is float:
                if not math.isfinite(v):return {"type":"nonfinite_float","word":v.hex()}
                return {"type":"float64","word":v.hex()}
            if type(v) is F:return {"type":"Fraction","numerator":str(v.numerator),"denominator":str(v.denominator)}
            if type(v) in (list,tuple):
                return {"type":type(v).__name__,"items":[walk(x) for x in v]}
            if type(v) is dict:
                if not all(type(k) is str for k in v):raise TypeError("String-key original graph")
                return {"type":"dict","items":{k:walk(x) for k,x in v.items()}}
            raise TypeError("Unsupported complete return: "+type(v).__name__)
        graph=walk(value)
        record=self.output.record("capture",{"sequence":sequence,"name":name,"value":graph})
        self.index.append({"sequence":sequence,"name":name,"record":record})
        return record

class CodecRecorder:
    def __init__(self,codec,captures):
        self.codec=codec;self.captures=captures;self.attempts=0;self.returns=[]
    def __getattr__(self,name):return getattr(self.codec,name)
    def decode(self,mode,raw):
        self.attempts+=1;number=self.attempts
        self.captures.capture("codec_decode_request_%02d"%number,{"mode":mode,"raw":raw})
        value=self.codec.decode(mode,raw)
        self.captures.capture("codec_decode_return_%02d"%number,value)
        self.returns.append({"mode":mode,"raw_sha256":sha256(raw).hexdigest(),"value":value})
        return value

def admit(selected_raw,first_raw):
    if (type(selected_raw) is not bytes or len(selected_raw)!=8351 or sha256(selected_raw).hexdigest()!=SELECTED_SHA
        or type(first_raw) is not bytes or len(first_raw)!=480 or sha256(first_raw).hexdigest()!=FIRST_SHA):
        raise ValueError("Original fixed selection and paid first HEAD")
    selected=parse(selected_raw);first=parse(first_raw)
    if selected["schema"]!="natural400.fresh-selected-metadata.v2" or len(selected["selected"])!=16:
        raise ValueError("Original sixteen-source selection")
    row=selected["selected"][0]
    if (row["episode_id"]!="P25_05" or row["source_url"]!=FIRST_URL or first["index"]!=0
        or first["episode_id"]!="P25_05" or first["url"]!=FIRST_URL or first["final_url"]!=FIRST_URL
        or first["status"]!=200 or first["headers"]["Content-Length"]!=[str(FIRST_SIZE)]
        or first["headers"]["ETag"]!=[FIRST_ETAG] or FIRST_ETAG.startswith("W/")):
        raise ValueError("Same first source and strong validator; no reselection")
    return {"episode_id":"P25_05","url":FIRST_URL,"bytes":FIRST_SIZE,"etag":FIRST_ETAG,
            "publisher_md5":row["publisher_md5"],"selection_sha256":SELECTED_SHA,"HEAD_sha256":FIRST_SHA,
            "Accept_Ranges_originally_unknown":True,"full_media_MD5_verified":False}

def extract_retained(path,row,av,np,codec,check,keep):
    # Same guards/arithmetic/order as the retained original extract(); only captures added.
    start,end=F(row["window_start_seconds_exact"]),F(row["window_end_seconds_exact"])
    low,high=extraction.timestamp(row["annotation"]["start_timestamp"]),extraction.timestamp(row["annotation"]["stop_timestamp"])
    extraction.need(end-start==1 and low+F(1,10)<=start<end<=high-F(1,10),"fixed narration window")
    text=bytes.fromhex(row["target_utf8_hex"])
    extraction.need(text==row["annotation"]["narration"].encode("utf8") and 1<=len(text)<=63,
                    "unchanged bounded publisher narration")
    returned=extraction.video_pixels(path,row,av,np,check)
    keep.capture("original_video_pixels_return",returned)
    image,video,vi=returned
    returned=extraction.audio_samples(path,row,av,np,check)
    keep.capture("original_audio_samples_return",returned)
    audio,au=returned
    original=[text,image,audio,video]
    damaged=[b"",bytearray(image),bytearray(audio),bytearray(video)]
    damaged[0]="".join(c if c.isspace() or j%2==0 else "_" for j,c in enumerate(text.decode("utf8"))).encode("utf8")
    for y in range(8,24):
        for x in range(8,24):
            damaged[1][96*y+3*x:96*y+3*x+3]=bytes([128])*3
    damaged[2][8000:24000]=bytes(16000)
    damaged[3][3072:9216]=bytes([128])*6144
    targets=[];inputs=[]
    for mode,value in enumerate(original):
        raw=extraction.pack(mode,value,codec)
        keep.capture("original_target_pack_return_%d"%mode,raw);targets.append(raw)
    for mode,value in enumerate(damaged):
        raw=extraction.pack(mode,bytes(value),codec)
        keep.capture("original_observed_pack_return_%d"%mode,raw);inputs.append(raw)
    result=(inputs,targets,{"video":vi,"audio":au,"window":[str(start),str(end)],
        "semantic_caption_truth_validated":False,"resampling_is_bandlimited":False,
        "video_serialized_timebase":"1/4","video_serialized_pts":[0,1,2,3],
        "source_queries_equal_serialized_frame_times":False})
    keep.capture("complete_extract_return",result)
    return result

def run(selected_raw,first_raw,annotation_raws,*,av,np,codec,output,producer_identity,recovery_seed):
    required={"source_profile","source_manifest_sha256","source_commit","publication_sha256","input_binding_sha256"}
    if type(producer_identity) is not dict or set(producer_identity)!=required:
        raise ValueError("Actual separate Range producer identity")
    if producer_identity["source_profile"]!="natural400.single-range-window-source.v2":
        raise ValueError("New producer profile, never the old full-GET manifest")
    for key in ("source_manifest_sha256","publication_sha256","input_binding_sha256","source_commit"):
        value=producer_identity[key];length=40 if key=="source_commit" else 64
        if type(value) is not str or len(value)!=length or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Actual source/publication/input SHA binding")
    source=admit(selected_raw,first_raw)
    output.put("SELECTED_METADATA.original.json",selected_raw)
    output.put("PRIOR_HEAD.original.json",first_raw)
    keep=Captures(output);cache=None;proxy=None;recorded_codec=CodecRecorder(codec,keep)
    failed=None;returned=None
    try:
        # Private-preparation role only: complete old CSV originals, not generator inputs.
        keep.capture("private_annotation_originals",annotation_raws)
        selected_windows=windows.private_windows(selected_raw,SELECTED_SHA,annotation_raws)
        keep.capture("original_private_windows_return",selected_windows)
        row=selected_windows[0]
        if row["id"]!="P25_05" or row["candidate_index"]!=0 or row["source_url"]!=FIRST_URL:
            raise ValueError("Original first window")
        output.json("private/SELECTED_FIRST_WINDOW.json",row)
        cache=RangeCache(source,output,seed=recovery_seed)
        # Finish the one already-paid block prefix before the unchanged decoder opens.
        resumed_raw,resumed_block=cache.block(5354)
        keep.capture("original_fourth_block_completed_before_open",{
            "block":resumed_block,"raw_sha256":sha256(resumed_raw).hexdigest()})
        proxy=AvRangeProxy(av,cache)
        keep.capture("extract_request",{"virtual_path":"range-pinned:P25_05","row":row,"source":source})
        returned=extract_retained("range-pinned:P25_05",row,proxy,np,recorded_codec,output.check,keep)
        # Complete returned payloads already durable before these postconditions.
        inputs,targets,trace=returned
        if len(inputs)!=4 or len(targets)!=4 or any(type(v) is not bytes for v in (*inputs,*targets)):
            raise ValueError("All four observed and target payloads")
        if proxy.open_attempts!=2 or proxy.open_returns!=2:
            raise ValueError("One original video and one original audio container")
        if recorded_codec.attempts!=8 or len(recorded_codec.returns)!=8:
            raise ValueError("Original eight pack/decode calls")
        expected_modes=list(range(4))*2
        for item,mode,raw in zip(recorded_codec.returns,expected_modes,targets+inputs):
            if item["mode"]!=mode or item["raw_sha256"]!=sha256(raw).hexdigest() or item["value"][0] is not True:
                raise ValueError("Actual complete codec return/payload binding")
        input_records=[output.put("public/observed/%d.raw"%m,raw) for m,raw in enumerate(inputs)]
        target_records=[output.put("private/targets/%d.raw"%m,raw) for m,raw in enumerate(targets)]
        private={"row":row,"source":source,"targets":target_records,"trace":trace,"partial_source":cache.state()}
        private_raw=canonical(private)
        private_record=output.put("private/TARGET_RETURN.json",private_raw)
        public={"schema":"natural400.single-ranged-observation.v2","episode_id":"P25_05",
                "inputs":input_records,"private_target_commitment":sha256(private_raw).hexdigest(),
                "preparation_identity":dict(producer_identity),
                "original_window_and_codec_source_commit":"2d8e6e5cf45015a10f863017a2c2326cb463ebae",
                "transport_scope":"HTTPS/strong ETag/206 fragment consistency; full publisher MD5 unverified",
                "source_selection_sha256":SELECTED_SHA,"new_foundation_forwards":0,
                "annotations_or_target_paths_in_manifest":False}
        public_record=output.json("public/OBSERVED_MANIFEST.json",public)
        result={"schema":"natural400.single-range-window-result.v2","complete":True,"episode_id":"P25_05",
                "source":source,"producer_identity":dict(producer_identity),"public_observations":public_record,"private_targets":private_record,
                "container_opens_attempted":proxy.open_attempts,"container_opens_returned":proxy.open_returns,
                "codec_decode_attempted":recorded_codec.attempts,"codec_decode_returned":len(recorded_codec.returns),
                "original_private_windows_returned":16,"actual_media_windows_extracted":1,
                "video_audit":trace["video"],"audio_audit":trace["audio"],"cache":cache.state(),
                "old_full_source_GET_profile_not_executed":True,"whole_source_MD5_unverified":True,
                "new_encoder_calls":0,"model_or_training_calls":0,"reselection":False}
        output.json("RESULT.json",result)
        return result
    except BaseException as exc:
        failed=exc;raise
    finally:
        if proxy is not None:
            try:proxy.close_all()
            except BaseException as exc:
                if failed is None:failed=exc
                else:failed.add_note("Additional virtual-file finalization: "+repr(exc))
        prefix={"capture_index":keep.index,"source":source,
                "cache":None if cache is None else cache.state(),
                "container_opens_attempted":None if proxy is None else proxy.open_attempts,
                "container_opens_returned":None if proxy is None else proxy.open_returns,
                "codec_decode_attempted":recorded_codec.attempts,"codec_decode_returned":len(recorded_codec.returns),
                "extract_returned":returned is not None,
                "partial_decoder_packet_frame_counts_unknown":returned is None,
                "error":None if failed is None else error(failed)}
        try:output.json("ACTUAL_PREFIX.json",prefix)
        except BaseException as exc:
            if failed is None:failed=exc
            else:failed.add_note("Additional prefix finalization: "+repr(exc))
        if failed is not None:raise failed
