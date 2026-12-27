"""Old archived panels and one prospective IID64 draw; no model imports."""
import hashlib
from pathlib import Path
import secrets
import numpy as np
from evidence import write_new, save_npz, array_record


def checked(a, shape):
    a=np.asarray(a)
    if a.dtype!=np.int64 or a.shape!=shape or np.any(a<0) or np.any(a>=50304):
        raise ValueError("fixed token array contract differs")
    return a.copy()


def old_inputs(study,family):
    with np.load(study/"fresh64/data/OLD_INPUTS.npz",allow_pickle=False) as x:
        prompt=checked(x["case_03_prompt"],(128,))
        targets=checked(x["case_03_target"],(33,))
        p=checked(x["protection_contexts"],(16,128));py=checked(x["protection_labels"],(16,))
        c=checked(x["holdout_contexts"],(64,128));cy=checked(x["holdout_labels"],(64,))
    with np.load(study/"fresh64/data/OLD_TRANSFER_INPUTS.npz",allow_pickle=False) as x:
        t=checked(x["contexts"],(32,128));ty=checked(x["labels"],(32,))
    with np.load(study/"fresh64/actual_v1/PARENT_STATISTICS.npz",allow_pickle=False) as x:
        f=checked(x["fresh64_contexts"],(64,128));fy=checked(x["fresh64_labels"],(64,))
        if not np.array_equal(prompt,x["prompt"]) or not np.array_equal(targets,x["targets"]):
            raise ValueError("teacher task identity differs")
        writable=checked(x["writable"],(28,))
        teacher_hidden=x["teacher_hidden"].copy()
        teacher_selected=x["teacher_selected_logits"].copy()
    with np.load(study/"direct_nll_actual_v1/actual_v1/NEXT64_INPUTS.npz",allow_pickle=False) as x:
        s=checked(x["contexts"],(64,128));sy=checked(x["labels"],(64,))
    with np.load(family/"rog_actual_v1/run_v1/actual_results/THIRD64_INPUTS.npz",allow_pickle=False) as x:
        th=checked(x["contexts"],(64,128));thy=checked(x["labels"],(64,))
    if targets[-1]!=0 or np.any(targets[:-1]==0) or not np.array_equal(writable,np.unique(writable)):
        raise ValueError("teacher EOS or original writable identity differs")
    panels={"protection16":(p,py),"calibration64":(c,cy),"transfer32":(t,ty),
            "exposed_first64":(f,fy),"exposed_second64":(s,sy),"exposed_third64":(th,thy)}
    return panels,prompt,targets,writable,teacher_hidden,teacher_selected


def draw_future(corpus_path,tokenizer_path,protocol,out):
    from tokenizers import Tokenizer
    spec=protocol["future_panel"]
    if (spec["count"],spec["context_tokens"],spec["batch_size"])!=(64,128,1):
        raise ValueError("frozen future sampling dimensions differ")
    raw=Path(corpus_path).read_bytes()
    actual_sha=hashlib.sha256(raw).hexdigest()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if len(raw)!=spec["corpus_bytes"] or actual_sha!=spec["corpus_sha256"] or blob!=spec["corpus_git_blob_sha1"]:
        raise ValueError("future finite corpus identity differs")
    ids=np.asarray(Tokenizer.from_file(str(tokenizer_path)).encode(
        raw.decode("utf-8",errors="strict"),add_special_tokens=False).ids,dtype=np.int64)
    if len(ids)<=128 or np.any(ids<0) or np.any(ids>=50304):
        raise ValueError("finite corpus token domain invalid")
    positions=np.asarray([128+secrets.randbelow(len(ids)-128) for _ in range(64)],dtype=np.int64)
    samples={"schema":"pft.fixed-dense-field.future-iid64.v1","positions":positions.tolist(),
             "sample_size":64,"population_positions":len(ids)-128,"context_tokens":128,
             "sampler":"64 independent secrets.randbelow(N-128) calls under stated sampler assumption",
             "sampling_with_replacement":True,"duplicates_preserved":True,
             "replacements":0,"prior_context_exclusion":False,
             "corpus_sha256":actual_sha,"corpus_git_blob_sha1":blob,"corpus_bytes":len(raw),
             "token_array":array_record(ids),
             "tokenizer_sha256":hashlib.sha256(Path(tokenizer_path).read_bytes()).hexdigest(),
             "model_loaded_before_samples_durable":False,
             "no_population_0p01_confidence_claim_from_64":True}
    write_new(out/"FUTURE64_SAMPLES.json",samples)
    contexts=checked(np.stack([ids[t-128:t] for t in positions]),(64,128))
    labels=checked(ids[positions],(64,))
    arrays=save_npz(out,"FUTURE64_INPUTS.npz",
        {"contexts":contexts,"labels":labels,"label_positions":positions},protocol["output_bytes"])
    samples["unique_sampled_positions"]=len(set(positions.tolist()))
    samples["saved_inputs"]=arrays
    return (contexts,labels),samples
