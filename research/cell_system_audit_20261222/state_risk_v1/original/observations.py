"""Synthetic data: oracle labels are training/evaluation-only, never gate inputs."""
import numpy as np
Q = 1 << 24
HOLD, WRITE, RESET = 0, 1, 2
A = np.asarray([[1.,0.],[0.,1.],[.5,-.5],[.5,.5]])
MU = np.asarray([[-.75,-.75],[.75,-.75],[-.75,.75]])
NUISANCE = np.asarray([1.,1.,-1.,-1.])
PAYLOAD_K = 2048
PAYLOAD_VARIANCE_CODE = PAYLOAD_K*(PAYLOAD_K+1)/3
PAYLOAD_VARIANCE_VALUE = 2049/6144
FAMILIES = ("hold_suffix_iid","hold_suffix_shared","mixed_iid",
            "mixed_shared","noise_shift_iid","noise_shift_shared")
def _rng(seed, stream):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed,stream])))
def measured_q24(events, nuisance, sensor):
    raw = MU[np.asarray(events,dtype=np.int64)] @ A.T
    raw = raw + np.asarray(nuisance)[...,None]*NUISANCE + sensor
    scaled = np.rint(raw*Q)  # ties-to-even, no clipping
    if not np.isfinite(scaled).all() or np.max(np.abs(scaled)) >= 2**31:
        raise ArithmeticError("outside declared int32 measured storage")
    return scaled.astype(np.int32)
def training_data(seed, count_per_class=512):
    if count_per_class != 512:
        raise ValueError("frozen training count")
    labels = np.repeat(np.arange(3,dtype=np.uint8),count_per_class)
    labels = _rng(seed,1100).permutation(labels)
    nuisance = _rng(seed,1101).uniform(-.5,.5,labels.shape)
    sensor = _rng(seed,1102).uniform(-.5,.5,labels.shape+(4,))
    return {"obs_q24":measured_q24(labels,nuisance,sensor),"label":labels}
def confirmation_data(seed,family,episodes=64,length=512):
    """Families pair latent draws; policy must infer initial latent WRITE.

    Shared nuisance uses column 0 across the whole episode; sensor noise remains
    independent. Shift keeps mixed event law, doubles nuisance amplitude and
    increases sensor amplitude by 1.5. No nuisance or labels reach the gate.
    """
    if family not in FAMILIES or episodes != 64 or length != 512:
        raise ValueError("non-frozen family/sample budget")
    shape=(episodes,length)
    payload=_rng(seed,3101).integers(-2048,2049,size=shape,dtype=np.int16)
    u=_rng(seed,3102).random(shape)
    if family.startswith("hold_suffix"):
        events=np.zeros(shape,dtype=np.uint8)
    else:
        events=np.where(u<.70,HOLD,np.where(u<.95,WRITE,RESET)).astype(np.uint8)
    events[:,0]=WRITE
    ebase=_rng(seed,3103).uniform(-1.,1.,shape+(4,))
    nbase=_rng(seed,3104).uniform(-1.,1.,shape)
    na,ea=(1.,.75) if family.startswith("noise_shift") else (.5,.5)
    nuisance=np.broadcast_to(nbase[:,:1],shape)*na if family.endswith("shared") else nbase*na
    return {"obs_q24":measured_q24(events,nuisance,ebase*ea),
            "payload_code":payload,"event":events}
