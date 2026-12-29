"""One frozen saved-feature text-only inference profile; no model reconstruction."""
import struct
PROFILE = "natural400.saved-features.two-owner.f32-text.v1"
ROLE = "f32_text_first_qualification"
OLD_OWNER = "8b9cfa4476bea723c77ee18f8aed2ed2f61e951c2b4ae0073eedc3a339705842"
NEW_OWNER = "87c73dabcd3384b84b7bb4196a32d61bd716be57c2b0bfd00560d229c96dadfd"
LABELS = (97,105,105,101,116,97,110,112)
J = 1
N, FEATURES, POSITIONS, VOCAB = 8,16,64,257
TEXT_ROWS = POSITIONS * VOCAB
SCIENCE = "/home/qian-qi/work/ndu-natural400-shared-margin-lp-29c21622-20261226-v1/first_margin_v1/science"
AUDIT = "/home/qian-qi/work/ndu-natural400-shared-margin-lp-29c21622-20261226-v1/independent_readback_v1"
INPUTS = {
    "result":{"path":SCIENCE+"/RESULT.json","bytes":3401858,
      "sha256":"9a893974af48de1abb46b0865ec057b4fa3820d6c9a11ee82e6c794755894c68"},
    "frames":{"path":SCIENCE+"/records/RETURNS.frames","bytes":63822688,
      "sha256":"03f193a5a65920762aeb69fdff0de314568ba716742b3f6dea47af296f343c5c"},
    "audit":{"path":AUDIT+"/AUDIT_RESULT.json","bytes":38921,
      "sha256":"eb99ad464ba9deb209a56b0c2abe969ea871031b2d291e85026659fef75d2820"}
}
SOURCE_COMMIT="74fb32ff9303a947ad4e43617610670f423dc8d6"
SOURCE_MANIFEST="6a98114714e4e48a61af6757b1a8d64de7f6f6fe729872f8ff754fa9966f7ee8"
OLD_JOB="1a2b2bd8ac5-d253-301c7"
COOPERATIVE_SECONDS=45
RAW_CAP=64<<20
MATH_CAP=500000
CAST_WORDS=559368
PRODUCTION_CAST_WORDS=559360
LIMITS={"RLIMIT_CPU":[50,55],"RLIMIT_AS":[768<<20,768<<20],
        "RLIMIT_FSIZE":[128<<20,128<<20],"RLIMIT_NOFILE":[256,256],"RLIMIT_CORE":[0,0]}
EXPECTED_CALLS={
    "load_saved_inputs":1,"cast_f32":6,"check_storage":6,
    "matmul_f32":2,"bias_add_f32":2,"argmax_ascii":2,"exact_certificate":2,
    "compose_text":16,"memory_admit":8,"serialize_text":16,
    "decode_text":24,"assert_visible":16
}
def word64(value):
    return {"hex_float":float(value).hex(),"ieee754_le_hex":struct.pack("<d",value).hex()}
