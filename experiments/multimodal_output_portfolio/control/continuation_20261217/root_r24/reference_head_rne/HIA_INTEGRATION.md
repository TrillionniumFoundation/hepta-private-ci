{
  "schema": "hepta.reference-head.proposed-hia-integration.v1",
  "profile": "hepta.head-rational-rne-binary32.v1",
  "status": "PROPOSED_NOT_ADMITTED_OR_EXECUTED",
  "source_revisions": {
    "Hepta": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
    "runtime": "8c6d6868ac682a50ccdadefa6ea1dcbd0ef0bee0"
  },
  "native_byte_profile": "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
  "entry": {
    "name": "reference_head_rne",
    "params": [
      {
        "name": "parameters",
        "type": "readbuf",
        "exact_bytes": 208896
      },
      {
        "name": "request",
        "type": "readbuf",
        "exact_bytes": 72
      },
      {
        "name": "response",
        "type": "mutbuf",
        "exact_bytes": 12292
      }
    ],
    "returns": [
      "u32"
    ],
    "effects": [
      "alloc",
      "read",
      "write",
      "trap"
    ],
    "status_mapping": {
      "0": "OK",
      "1": "NonFinite",
      "2": "Overflow",
      "3": "DivisionByZero",
      "4": "OutOfDomain",
      "5": "Shape",
      "6": "InvalidRequest",
      "7": "ParameterRange"
    },
    "temporary_output_before_commit": true,
    "foreign_export_extent": 208896
  },
  "port_primitives": {
    "binary32_storage": "u32 bits",
    "exact_mantissas": "u64",
    "signed_sum": "i64",
    "division": "int.div.checked + int.rem.checked",
    "bit_length": "bounded <=64-iteration integer loop",
    "word_io": "four checked byte loads/stores, little-endian",
    "main_loops": {
      "parameters": 52224,
      "rows": 3072,
      "columns": 16
    },
    "no_f32_type_required": true,
    "no_u128_required": true
  },
  "mandatory_external_conditions": [
    "fixed source and executable identity",
    "complete exact checkpoint identity and original whole theta-ball admission",
    "live correctly sized exclusive mutable borrowed memory",
    "new protocol registration; original J1/J2/J4 score and execution records unchanged",
    "qualified actual compiler and operator selection; no source-discovery shortcut"
  ],
  "not_implemented": [
    "HIA Core program translation",
    "HIA native compilation or execution",
    "host tool registration",
    "general tensor AD or GPU"
  ],
  "source_inputs": [
    {
      "repository": "TrillionniumFoundation/Hepta",
      "ref": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
      "path": "hepta/hia_schema.py",
      "pin": {
        "bytes": 5793,
        "sha256": "5fcd97ac08de8ab618f047a47388e15c543c0ec7ac109cb9666eedae670e067d",
        "git_blob": "3454d218e6d7a6bf0e2c3819f0ff750a4e53f16b",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/Hepta",
      "ref": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
      "path": "hepta/hia_language_registry.py",
      "pin": {
        "bytes": 6226,
        "sha256": "2fa9c041e0408f50b6cc47a517c8f6401c1a8f92ebd5523a36c315d473172b0f",
        "git_blob": "49795cd4570cbcdc0b77d43bb318fbebaf2aacdd",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/Hepta",
      "ref": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
      "path": "hepta/hia_opcodes.py",
      "pin": {
        "bytes": 25433,
        "sha256": "89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75",
        "git_blob": "16dd0f0eb9c7d69cc0bbccc64ec28d4d85f58cf5",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/Hepta",
      "ref": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
      "path": "hepta/hia_native_byte_abi.py",
      "pin": {
        "bytes": 6602,
        "sha256": "65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39",
        "git_blob": "1c5e935b9544f824b1f589c36d34c8bf8a3aadce",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/Hepta",
      "ref": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
      "path": "hepta/hia_program_native.py",
      "pin": {
        "bytes": 53423,
        "sha256": "5bac6e889e87b82a1b5169908357e4fe582b3bdd76e8cae0f6bde70db3211066",
        "git_blob": "21d8e71df98315ed5a9e33170db78ba23dbb6eed",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/Hepta",
      "ref": "722e00d07d10ecc9546f5f2ec8a0de9733781fb5",
      "path": "hepta/hia_module_interface.py",
      "pin": {
        "bytes": 21170,
        "sha256": "b9f74e7c55026a87d7ac518657458869e31ca5a2a0094412e0b4aca1368f5517",
        "git_blob": "16d6354e94dfcfe02ba51c0cd02ffbf66e286623",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/hepta-runtime",
      "ref": "8c6d6868ac682a50ccdadefa6ea1dcbd0ef0bee0",
      "path": "src/mcp/hia_contract.rs",
      "pin": {
        "bytes": 24616,
        "sha256": "6beeb1747b08dadd8e9ccfee1a824081c8759fa941d89f625ba306cc420d427f",
        "git_blob": "9c68214b91ff155fe00f425ea78254b86e3e4ddb",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/hepta-runtime",
      "ref": "8c6d6868ac682a50ccdadefa6ea1dcbd0ef0bee0",
      "path": "hia/authoring/current_compiler_master/README.md",
      "pin": {
        "bytes": 6947,
        "sha256": "d8fdf8fc2a2b83b05746896e71df18704ff15aac33a48964956e2eac71c76cab",
        "git_blob": "dcc4b44589b809b6bef67880f652f44bf2507753",
        "normal_fullfetch": true
      }
    },
    {
      "repository": "TrillionniumFoundation/hepta-private-ci",
      "ref": "2d091e462e62c9a67c2b85674409b024dedf39f7",
      "path": "codex-rs/hepta-neuron/src/task_head_native.rs",
      "pin": {
        "bytes": 12910,
        "sha256": "a75cdad0fbcb4e99141e1b35d6525f595b06a1759e56e32fe0f4df7f3986c227",
        "git_blob": "de86c6716dc495f257f16b3f17fea66d13f7b232",
        "normal_fullfetch": true
      }
    }
  ]
}
