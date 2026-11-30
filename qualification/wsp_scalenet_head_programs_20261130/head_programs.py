"""Fixed thirty-point array-only Procrustes/center/head program generator.

The outer owner authenticates the actual checkpoint, immutable TRAIN pairing and
original normalized embeddings. No encoder, objective, loss selection, DEV or
held data is evaluated here. A numerical SVD is used once; no gradient is used.
"""
import hashlib
import math
import time
import numpy as np

ALPHAS=(-.5,0.,.25,.5,1.)
BETAS=(0.,1/16,1/8,1/4,1/2,1.)
KEEP_INDEX=6
HEAD_SHAPE=(3,16,64)
CENTER_SHAPE=(3,64)
EMBEDDING_SHAPE=(3,2048,16)


def pin(value):
    raw=value.tobytes(order="C")
    return dict(shape=list(value.shape),dtype=value.dtype.str,bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def frozen(value,dtype):
    answer=np.array(value,dtype=dtype,order="C",copy=True)
    if not np.isfinite(answer).all():raise ValueError("finite materialized array")
    answer.flags.writeable=False
    return answer


def admitted(value,shape,name):
    if (type(value)is not np.ndarray or value.dtype!=np.dtype("<f4")
            or value.shape!=shape or not np.isfinite(value).all()):
        raise ValueError("complete finite little-endian F32 "+name)
    answer=frozen(value,"<f4")
    if answer.tobytes()!=value.tobytes(order="C"):
        raise ValueError("input word copy "+name)
    return answer


def norm64(value):
    array=value.astype(np.float64)
    answer=math.sqrt(float(np.sum(array*array,dtype=np.float64)))
    if not math.isfinite(answer) or answer<=0:
        raise ValueError("strictly positive finite weight Frobenius norm")
    return answer


def affine(original,target,coefficient):
    # Endpoints preserve their exact stored words, including signed zero.
    if coefficient==0.:return frozen(original,"<f4")
    if coefficient==1.:return frozen(target,"<f4")
    left=(1.-coefficient)*original.astype(np.float64)
    right=coefficient*target.astype(np.float64)
    return frozen(left+right,"<f4")


def generate_programs(original_heads,original_center,cca_heads,cca_center,
                      original_embeddings,cca_embeddings,*,work):
    """Generate exactly30 stored candidates, with index6 as the original KEEP.

    Inputs are stacked F32 arrays with shapes3x16x64,3x64,3x16x64,3x64,
    3x2048x16,3x2048x16. Embedding normalization, data pairing and the relation
    to these heads/centers are outer-source obligations, not inferred by shape.
    Caller-owned work preserves attempted/completed costs on an exception.
    The full candidate array list is returned only after all30 are materialized.
    """
    if type(work)is not dict or work:
        raise ValueError("fresh isolated generator work")
    started_cpu,started_wall=time.process_time(),time.monotonic()
    work.update(complete=False,svd_calls_attempted=0,svd_calls_completed=0,
        correlation_products_completed=0,rotation_products_completed=0,
        aligned_head_products_completed=0,orthogonality_products_completed=0,
        candidates_materialized=0,neural_forwards=0,gradient_steps=0,
        objective_evaluations=0,candidate_selection_performed=False,
        weight_norms_completed=0,head_affine_arrays_completed=0,
        center_affine_arrays_completed=0)
    supplied=dict(old_heads=original_heads,old_center=original_center,cca_heads=cca_heads,
                  cca_center=cca_center,original_embeddings=original_embeddings,
                  cca_embeddings=cca_embeddings)
    copies=None
    try:
        shapes=dict(old_heads=HEAD_SHAPE,old_center=CENTER_SHAPE,cca_heads=HEAD_SHAPE,
                    cca_center=CENTER_SHAPE,original_embeddings=EMBEDDING_SHAPE,
                    cca_embeddings=EMBEDDING_SHAPE)
        copies={name:admitted(value,shapes[name],name) for name,value in supplied.items()}
        inputs={name:pin(value) for name,value in copies.items()}
        old,center,cch,cce=(copies[n] for n in ("old_heads","old_center","cca_heads","cca_center"))
        old_norms=[]
        for x in old:
            old_norms.append(norm64(x));work["weight_norms_completed"]+=1
        old_norms=np.asarray(old_norms,dtype="<f8")
        # Every source numerical operation below is frozen; no SVD retry,
        # alternate sign/basis choice or result-dependent grid expansion.
        with np.errstate(over="raise",invalid="raise",divide="raise",under="ignore"):
            cross=np.zeros((16,16),dtype="<f8")
            for ca,oa in zip(copies["cca_embeddings"],copies["original_embeddings"]):
                cross+=ca.astype(np.float64).T@oa.astype(np.float64)
                work["correlation_products_completed"]+=1
            if not np.isfinite(cross).all():raise ValueError("finite TRAIN cross moment")
            work["svd_calls_attempted"]+=1
            u,singular,vh=np.linalg.svd(cross,full_matrices=False)
            work["svd_calls_completed"]+=1
            if any(not np.isfinite(x).all() for x in (u,singular,vh)):
                raise ValueError("finite single SVD result")
            rotation=u@vh
            work["rotation_products_completed"]+=1
            aligned=[]
            for head in cch:
                aligned.append(frozen(rotation.T@head.astype(np.float64),"<f4"))
                work["aligned_head_products_completed"]+=1
            aligned=frozen(np.stack(aligned),"<f4")
            aligned_norms=[]
            for x in aligned:
                aligned_norms.append(norm64(x));work["weight_norms_completed"]+=1
            aligned_norms=np.asarray(aligned_norms,dtype="<f8")
            scales=old_norms/aligned_norms
            if not np.isfinite(scales).all() or not np.all(scales>0):
                raise ValueError("strictly positive finite weight-norm scales")
            target=frozen(scales[:,None,None]*aligned.astype(np.float64),"<f4")
            gram=rotation.T@rotation-np.eye(16,dtype=np.float64)
            work["orthogonality_products_completed"]+=1
            metadata={name:frozen(value,"<f8") for name,value in
                (("cross_moment",cross),("rotation",rotation),("singular_values",singular),
                 ("old_head_frobenius",old_norms),("aligned_head_frobenius",aligned_norms),
                 ("positive_weight_scales",scales),("rotation_gram_residual",gram))}
            metadata.update(aligned_heads=aligned,scaled_targets=target)
            meta_pins={name:pin(value) for name,value in metadata.items()}
            candidates=[]
            for ai,alpha in enumerate(ALPHAS):
                for bi,beta in enumerate(BETAS):
                    index=ai*len(BETAS)+bi
                    heads=affine(old,target,beta)
                    work["head_affine_arrays_completed"]+=int(beta not in (0.,1.))
                    centers=affine(center,cce,alpha)
                    work["center_affine_arrays_completed"]+=int(alpha not in (0.,1.))
                    candidate=dict(index=index,name="KEEP" if index==KEEP_INDEX else "A%d_B%d"%(ai,bi),
                        alpha=alpha,beta=beta,is_keep=index==KEEP_INDEX,
                        heads=heads,center=centers,head_pin=pin(heads),center_pin=pin(centers))
                    if candidate["is_keep"] and (heads.tobytes()!=old.tobytes() or centers.tobytes()!=center.tobytes()):
                        raise ValueError("original KEEP word identity")
                    candidates.append(candidate)
                    work["candidates_materialized"]+=1
        if len(candidates)!=30:raise ValueError("all thirty frozen programs required")
        if any(pin(supplied[n])!=inputs[n] for n in supplied):
            raise ValueError("supplied arrays changed during generation")
        work["complete"]=True
        answer=dict(schema="hepta-scalenet-finite-head-programs-v1",input_pins=inputs,
            alphas=list(ALPHAS),betas=list(BETAS),keep_index=KEEP_INDEX,
            candidate_count=30,rotation=metadata["rotation"],singular_values=metadata["singular_values"],
            scales=metadata["positive_weight_scales"],aligned_heads=aligned,scaled_heads=target,
            alignment=metadata,alignment_pins=meta_pins,candidates=candidates,
            scale_kind="per-view weight-Frobenius matching, not output-RMS matching",
            rotation_direction="row embeddings right-multiply R; heads left-multiply R.T",
            selection_contract=dict(performed=False,all30_finite_train_losses_required=True,
                objective="original full2048 TRAIN objective; outer evaluation",
                tie_priority=[KEEP_INDEX]+[i for i in range(30) if i!=KEEP_INDEX],
                no_dev_or_held_selection=True),
            outer_source_pairing_authenticated_here=False,
            epsilon_and_F32_gauge_invariance_verified_here=False,
            model_quality_or_general_weight_optimality_claimed=False,work=dict(work))
    except BaseException as exc:
        work["failure_type"]=type(exc).__name__;work["failure_message"]=str(exc)[:512]
        raise
    finally:
        work["body_cpu_seconds"]=time.process_time()-started_cpu
        work["body_wall_seconds"]=time.monotonic()-started_wall
    answer["work"]=dict(work)
    return answer
