"""Closed synthetic controls; no original inputs, model, fit, or NDU root."""
from copy import deepcopy
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from alpha_input_binding import Meter, TRAIN_ROWS, identity
from exact_output_rays import construct_output_rays, scaled_output_integer
from oof_input_binding import RIDGES, validate_metadata


def main():
    if len(sys.argv)!=2:raise ValueError("one fresh control output directory")
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
    start=time.monotonic();out=Path(sys.argv[1])
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    checks=[]
    def check(name,condition):
        checks.append({"name":name,"passed":bool(condition)})
        if not condition:raise AssertionError(name)
    def reject(name,call):
        try:call()
        except (ValueError,TypeError):check(name,True)
        else:check(name,False)
    decoded=[(0,0),(1<<63,0),(1,1),((1<<63)|1,-1),
             (0x000fffffffffffff,(1<<52)-1),(0x0010000000000000,1<<52),
             (0x3ff0000000000000,1<<1074),(0xbff0000000000000,-(1<<1074))]
    word_work={}
    check("independent_fixed_dyadic_words",all(scaled_output_integer(w,word_work)==n for w,n in decoded))
    for name,word in (("bool",True),("nan",0x7ff8000000000001),
                      ("infinite",0x7ff0000000000000),
                      ("above_unit",0x3ff0000000000001),("above_uint64",1<<64)):
        reject(name,lambda word=word:scaled_output_integer(word,{}))
    pcm=((8192,)+(0,)*4095)*64;lengths=(1,)*64
    outputs=tuple((w,)*262144 for w in (0x3fe0000000000000,0xbfe0000000000000,0,1))
    work={};beats=[0]
    def beat():beats[0]+=1
    rays,summary=construct_output_rays(outputs,pcm,lengths,work,beat)
    ea=(Q(1,8),Q(-1,8),Q(0),Q(1,1<<1076))
    eq=(Q(1,4),Q(1,4),Q(0),Q(1,1<<2148))
    check("four_exact_polynomials",all(
        r["mse_C"]==(Q(1,16),)*64 and r["mse_A"]==(ea[k],)*64
        and r["mse_Q"]==(eq[k],)*64 and r["speech_y_zero"]==(-Q(9,32),)*64
        and r["speech_dy_zero"]==(ea[k],)*64 for k,r in enumerate(rays)))
    check("independent_three_points",all(
        rays[k]["mse_C"][0]-2*t*rays[k]["mse_A"][0]+t*t*rays[k]["mse_Q"][0]
        ==(t*v-Q(1,4))**2
        for k,v in enumerate((Q(1,2),Q(-1,2),Q(0),Q(1,1<<1074)))
        for t in (Q(0),Q(1,2),Q(1))))
    check("actual_synthetic_work",beats[0]==320 and work["target_square_terms_completed"]==64
          and work["output_words_completed"]==256 and work["target_products_completed"]==256
          and work["output_square_terms_completed"]==256 and work["output_rows_completed"]==256
          and work["output_rays_completed"]==4
          and all(v==work[k[:-10]+"_completed"] for k,v in work.items() if k.endswith("_attempted")))
    reject("zero_mask",lambda:construct_output_rays(outputs,pcm,(0,)*64,{},lambda:None))
    raw=struct.pack("<262144h",*pcm);pin={"bytes":1,"sha256":"0"*64}
    original={"INPUT_MANIFEST.json":pin,**{"synthetic."+str(k):pin for k in range(13)}}
    b={"original_fourteen_input_pins":original,"inputs":{"INPUT_MANIFEST.json":pin}}
    records=[{"source_row":TRAIN_ROWS[i],"valid_samples":1,"speaker":"S"+str(i//16),
              "pcm_prefix_sha256":hashlib.sha256(raw[i*8192:(i+1)*8192]).hexdigest()} for i in range(64)]
    m={"schema":"hepta.global-ndu-development64-inputs.v1","samples_per_modality_per_split":64,
       "labels_fed_to_model":False,"labels_used_for_selection":False,
       "validation_test_previously_exposed":True,"pristine_confirmation":False,
       "same_semantic_multimodal_context":False,
       "files":{k:v for k,v in original.items() if k!="INPUT_MANIFEST.json"},
       "speech":{"selected_speakers_disjoint":True,"split_records":{"train":{
           "source_rows":list(TRAIN_ROWS),"pcm_output":"speech.train.s16le",
           "valid_output":"speech.train.valid.u32le","selected_records":records}}}}
    cv={"schema":"hepta.speech-speakerfold-rank8-cv-selection.v1","rank":8,"selected_ridge":1000,
        "validation_used":False,"test_used":False,"actual_speaker_membership_verified":True,
        "speakers":4,"encoder_pretrained_on_original_training_speakers":True,
        "label_values_fed_to_model":False,"speaker_metadata_used_only_for_training_fold_assignment":True,
        "candidates":[{"ridge":r} for r in RIDGES],"folds":[]}
    for k in range(4):
        held=list(range(k*16,(k+1)*16));train=[i for i in range(64) if i not in held]
        cv["folds"].append({"fold":k,"held_rows":held,"training_rows":train,
            "held_speakers":1,"training_speakers":3,"subspace":{"train_rows":train,"fit_row_count":48,
                "rank":8,"target_used_for_preprocessing":False},
            "fits":[{"ridge":r,"head":{"ridge":r,"train_rows":train,"dimension":9,
                "penalty_includes_intercept":True,"transformed_target_surrogate":True}} for r in RIDGES]})
    check("valid_synthetic_speaker_lineage",len(validate_metadata(m,cv,raw,lengths,b,Meter()))==4)
    def bad_cv(name,modify):
        x=deepcopy(cv);modify(x)
        reject(name,lambda:validate_metadata(m,x,raw,lengths,b,Meter()))
    bad_cv("held_overlap",lambda x:x["folds"][0]["held_rows"].__setitem__(0,16))
    bad_cv("lambda_order",lambda x:x["candidates"].reverse())
    bad_cv("fit_held_leakage",lambda x:x["folds"][0]["fits"][0]["head"].update(train_rows=list(range(48))))
    bad_cv("old_validation_selection",lambda x:x.update(validation_used=True))
    x=deepcopy(m);x["speech"]["split_records"]["train"]["selected_records"][0]["speaker"]="S1"
    reject("speaker_membership",lambda:validate_metadata(x,cv,raw,lengths,b,Meter()))
    x=deepcopy(m);x["speech"]["split_records"]["train"]["selected_records"][0]["pcm_prefix_sha256"]=hashlib.sha256(raw[:2]).hexdigest()
    reject("truncated_pcm_hash",lambda:validate_metadata(x,cv,raw,lengths,b,Meter()))
    result={"schema":"hepta.oof-output-synthetic-controls.v1","passed":all(c["passed"] for c in checks),
            "checks":checks,"check_count":len(checks),"python":sys.version,
            "source":{n:identity((Path(__file__).parent/n).read_bytes()) for n in
                      ("qualify_oof.py","exact_output_rays.py","oof_input_binding.py","alpha_input_binding.py")},
            "synthetic_word_control_work":word_work,"synthetic_exact_ray_work":work,
            "synthetic_heartbeat_count":beats[0],"independent_polynomial_points":12,
            "actual_input_files_read":0,"actual_oof_dot_products":0,
            "model_calls":0,"tanh_calls":0,"fits_or_svd":0,"ndu_inverse_roots":0,
            "seconds":time.monotonic()-start}
    encoded=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with (out/"RESULT.json").open("xb") as f:f.write(encoded);f.flush();os.fsync(f.fileno())
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps({"passed":result["passed"],"checks":len(checks),
                      "result":identity(encoded),"seconds":result["seconds"]}),flush=True)


if __name__=="__main__":
    main()
