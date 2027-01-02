"""Strict original Stage A archive adapter; no fit, filter, score or projection.
This definition-only module is activated only by a separately admitted owner.
"""
from fractions import Fraction as Q
import hashlib
import struct
from . import bounded_io as B
ARCHIVE={"bytes":748086,"sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
DATA={
  "TRAIN_EPISODES.jsonl.gz": {
    "bytes": 183544,
    "sha256": "4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
  },
  "TRAIN_FIELDS.npz": {
    "bytes": 5691,
    "sha256": "4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06"
  },
  "ORIGINAL_CONSTRAINTS.json": {
    "bytes": 95551,
    "sha256": "9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
  },
  "ORIGINAL_FIELDS.npz": {
    "bytes": 1798,
    "sha256": "e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5"
  },
  "POSTERIOR_FIT_RESULT.json": {
    "bytes": 113446,
    "sha256": "2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718"
  },
  "POSTERIOR_FIELDS.npz": {
    "bytes": 2606,
    "sha256": "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
  },
  "POSTERIOR_JOINT.npy": {
    "bytes": 73856,
    "sha256": "d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358"
  },
  "HCSN_FIELDS.npz": {
    "bytes": 1314,
    "sha256": "2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee"
  },
  "EWMA_FIELDS.npz": {
    "bytes": 1314,
    "sha256": "22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261"
  }
}
PARENT={"hcsn":"e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5","ewma":"34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"}
CURRENT={"hcsn":"3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff","ewma":"8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"}
Q_PAYLOAD="e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"

def archive_inputs(raw):
    B.require(B.digest(raw)==ARCHIVE,"ORIGINAL_STAGE_A_ARCHIVE_BYTES")
    all_members=B.zip_members(raw,30,8*B.MIB)
    B.require(len(all_members)==30,"ORIGINAL_THIRTY_MEMBERS")
    B.count("original_archive_members_crc_read",30)
    data={n:all_members["inputs/"+n] for n in DATA}
    B.require(all(B.digest(data[n])==d for n,d in DATA.items()),"ALL_NINE_ORIGINAL_DATA_MEMBERS")
    descriptors=B.json_load(all_members["inputs/INPUT_DESCRIPTORS.json"])
    B.require(descriptors["data"]==DATA,"ORIGINAL_DESCRIPTOR_DATA_IDENTITY")
    train,expanded=B.training_json_lines(data["TRAIN_EPISODES.jsonl.gz"])
    old=B.json_load(data["ORIGINAL_CONSTRAINTS.json"])
    fit=B.json_load(data["POSTERIOR_FIT_RESULT.json"])
    qp=B.npy_payload(data["POSTERIOR_JOINT.npy"],(384,24),"<f8")
    B.require(hashlib.sha256(qp).hexdigest()==Q_PAYLOAD,"ORIGINAL_STORED_Q_PAYLOAD")
    _,q=B.finite_words(qp,64,"q_F64_values_decoded")
    B.require(all(Q()<x<=B.FEATURE_LIMIT for x in q),"ORIGINAL_INTERIOR_STORED_Q")
    npzs={n:B.zip_members(data[n],64,4*B.MIB,flat=True) for n in
          ("TRAIN_FIELDS.npz","ORIGINAL_FIELDS.npz","POSTERIOR_FIELDS.npz","HCSN_FIELDS.npz","EWMA_FIELDS.npz")}
    B.count("original_NPZ_containers_read",5)
    B.count("original_NPZ_members_crc_read",sum(map(len,npzs.values())))
    B.require(fit["probes"]["hcsn"]["rms"][24:]==fit["probes"]["ewma"]["rms"][24:],
              "ORIGINAL_SHARED_POSTERIOR_RMS")
    return {"members":all_members,"data":data,"npzs":npzs,"train":train,"old":old,"fit":fit,
            "q":tuple(q[24*i:24*i+24] for i in range(384)),"expanded_train_bytes":expanded}

def representation_inputs(saved,rep):
    B.require(rep in ("hcsn","ewma"),"FIXED_REPRESENTATION")
    old,fit=saved["old"]["probes"][rep],saved["fit"]["probes"][rep]
    ids,rids,signs,roles,required=(old[k] for k in
       ("constraint_row_indices","constraint_row_ids","constraint_signs","constraint_roles","required_margins"))
    B.require(all(type(v) is list and len(v)==354 for v in (ids,rids,signs,roles,required)),
              "ALL_354_ORIGINAL_CONSTRAINTS")
    B.require(all(type(i) is int and 0<=i<384 for i in ids) and len(set(ids))==354
              and all(type(i) is int for i in rids) and len(set(rids))==354,"UNIQUE_ORIGINAL_ROLES")
    B.require(all(type(s) is int and s in (-1,1) for s in signs)
              and [saved["train"][i]["row_id"] for i in ids]==rids,"ORIGINAL_ROW_SIGN_IDENTITIES")
    B.require(all(x in rids for x in (24220104,24220105))
              and old["selected_seeds"]==[12010000,12010004,12010007,12010010],
              "ORIGINAL_SELECTION_AND_WRONG_SIGN_PROTECTION_RETAINED")
    for key,other in (("constraint_row_indices","old_constraint_row_indices"),
       ("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),
       ("constraint_roles","constraint_roles"),("required_margins","required_margins")):
        B.require(old[key]==fit[other],"ORIGINAL_FIT_CONSTRAINT_EQUALITY")
    B.require(len(old["rms"])==24 and len(fit["rms"])==48 and
              fit["rms"][:24]==old["rms"],"ORIGINAL_RMS")
    _,rms=B.finite_words(struct.pack("<48d",*map(float,fit["rms"])),64,"RMS_F64_values_decoded")
    B.require(all(x>0 for x in rms),"POSITIVE_ORIGINAL_RMS")
    n=saved["npzs"]
    prior=B.npy_payload(n[rep.upper()+"_FIELDS.npz"][rep+"_prior.npy"],(2,48),"<f4")
    current=B.npy_payload(n[rep.upper()+"_FIELDS.npz"][rep+"_joint_candidate.npy"],(2,48),"<f4")
    pp=B.npy_payload(n["POSTERIOR_FIELDS.npz"][rep+"_prior.npy"],(2,48),"<f4")
    tp=B.npy_payload(n["TRAIN_FIELDS.npz"][rep+"_prior.npy"],(2,24),"<f4")
    op=B.npy_payload(n["ORIGINAL_FIELDS.npz"][rep+"_prior.npy"],(2,24),"<f4")
    B.require(hashlib.sha256(prior).hexdigest()==PARENT[rep]
              and hashlib.sha256(current).hexdigest()==CURRENT[rep],"ORIGINAL_PHYSICAL_FIELD_PINS")
    B.require(prior==pp and prior[:96]+prior[192:288]==tp==op
              and prior[96:192]+prior[288:384]==bytes(192),"ORIGINAL_PARENT_CROSS_ARCHIVE_IDENTITY")
    protected=[]
    for index,rid,sign,role,margin in zip(ids,rids,signs,roles,required):
        B.check_time()
        v=saved["train"][index]["features"][rep]
        B.require(type(v) is list and len(v)==24 and all(type(x) in (int,float) for x in v),
                  "ORIGINAL_TRAIN_FEATURE_SCHEMA")
        _,features=B.finite_words(struct.pack("<24d",*map(float,v)),64,"protected_old24_F64_values_decoded")
        B.require(all(abs(x)<=B.FEATURE_LIMIT for x in features),"ORIGINAL_FEATURE_BOUND")
        mu=B.exact_json_f64(margin);B.count("required_margin_F64_values_decoded")
        B.require(mu>=0 and type(role) is str and 0<len(role)<=128,"ORIGINAL_ROLE_AND_MARGIN")
        protected.append({"row_id":rid,"original_index":index,"role":role,"sign":sign,
                          "required":mu,"features":features+saved["q"][index]})
        B.count("protected_rows_adapted")
    return {"current_raw":current,"parent_raw":prior,"rms":rms,"protected_rows":tuple(protected),
            "representation":rep,"parent_payload_sha256":PARENT[rep],
            "current_payload_sha256":CURRENT[rep],
            "constant_axis_support":("protected_24020009","protected_24020015")}
