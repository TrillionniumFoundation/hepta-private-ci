{
  "schema": "hepta.reference-head.protocol.v1",
  "status": "new profile only; source and pure JS functional checks; no native qualification",
  "profile": "hepta.head-rational-rne-binary32.v1",
  "arithmetic": {
    "format": "finite IEEE 754 binary32 bit patterns",
    "rounding": "exact nearest, ties to even",
    "underflow": "gradual, signed zero preserved",
    "overflow": "explicit rejection",
    "implementation": "u32/u64/i64 integer software; no floating arithmetic, FMA, reassociation, transcendental or FP environment"
  },
  "activation": {
    "domain": [
      "-9/8",
      "9/8"
    ],
    "sequence": [
      "t=RN(x*x)",
      "p=RN(27+t)",
      "n=RN(x*p)",
      "q=RN(9*t)",
      "d=RN(27+q)",
      "RN(n/d)"
    ],
    "constants_hex": {
      "nine": "41100000",
      "twenty_seven": "41d80000"
    },
    "approximation": "r(x)=x(27+x^2)/(27+9*x^2)"
  },
  "affine": {
    "width": 16,
    "sequence": "sum=bias; index 0..15: product=RN(W_i*x_i); sum=RN(sum+product)",
    "bias_first": true
  },
  "head": {
    "width": 16,
    "outputs": 3072,
    "parameter_bytes": 208896,
    "parameter_layout": "W[3072][16] then b[3072], little-endian u32 binary32 words",
    "public_input_cube": "[-1,1]^16",
    "sigma": [
      -1,
      0,
      1
    ],
    "delta_words": [
      3179282432,
      3177045470,
      3174808508,
      3172571546,
      3169775343,
      3165301419,
      3159149773,
      3146287241,
      998803593,
      1011666125,
      1017817771,
      1022291695,
      1025087898,
      1027324860,
      1029561822,
      1031798784
    ],
    "private_state": "sigma=0 uses h; otherwise each component is rational_tanh_bits(add_bits(h_i, signed delta_i))",
    "output": "rational_tanh_bits(affine16_bits(row, private, bias))",
    "mandatory_external_admission": "original full checkpoint pin and exact full theta ball R^2=1/64 about original THETA0; parameter shape/range alone is not that admission"
  },
  "byte_interface": {
    "request_bytes": 72,
    "request": "HRF1 || sigma_i32_LE || 16 binary32 LE words",
    "response_bytes": 12292,
    "response": "HRO1 || 3072 binary32 LE words",
    "all_error_paths": "leave response unchanged",
    "scope": "safe Rust slice interface; not yet a registered HIA native export/import or tool"
  },
  "fixed_theta": {
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "ref": "8e010c74f51a6424049fb2bffae7466c34990179",
    "path": "experiments/multimodal_output_portfolio/control/continuation_20261217/root_r23/joint_price_family/recovered_inputs/THETA0.f32",
    "git_blob": "3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4",
    "bytes": 3308492,
    "sha256": "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8",
    "head_byte_offset": 1176012,
    "head_byte_end": 1384908,
    "head_bytes": 208896
  },
  "finite_checks": {
    "primitive_boundary_cross": "both signs of the explicitly frozen word array, each ordered pair and add/mul/div",
    "boundary_words": [
      "00000000",
      "00000001",
      "00000002",
      "00000003",
      "003fffff",
      "00400000",
      "007ffffe",
      "007fffff",
      "00800000",
      "00800001",
      "00ffffff",
      "01000000",
      "33000000",
      "33800000",
      "34000000",
      "3e7fffff",
      "3e800000",
      "3e800001",
      "3effffff",
      "3f000000",
      "3f000001",
      "3f7fffff",
      "3f800000",
      "3f800001",
      "3f8fffff",
      "3f900000",
      "3f900001",
      "40000000",
      "40800000",
      "41100000",
      "41d80000",
      "7effffff",
      "7f000000",
      "7f7ffffe",
      "7f7fffff",
      "7f800000",
      "7fc00001"
    ],
    "activation_grid": "RN(k/256), integers -288..288, plus signed zero and out-of-domain/nonfinite controls",
    "deterministic_pairs": {
      "algorithm": "u32 LCG: x=(1664525*x+1013904223) mod 2^32",
      "seed": "4a335246",
      "pairs": 2048,
      "operations": [
        "add",
        "mul",
        "div"
      ]
    },
    "fixed_head_inputs": [
      "h=0 sigma=-1,0,1",
      "h_i=(-1)^i sigma=1"
    ],
    "discriminators": [
      "bias-first sequential add versus exact/f64 accumulation",
      "separate product/add versus FMA"
    ],
    "reason": "finite checks complement, and do not replace, the all-input arithmetic case proof"
  },
  "historical_isolation": {
    "changes_j1_j2_j4": false,
    "certifies_old_mkl": false,
    "claims_hia_ad_or_gpu": false,
    "claims_foundation_model_quality": false
  }
}
