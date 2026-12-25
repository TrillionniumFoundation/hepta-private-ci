# Floor400 v1 wire framing

All floating-point arrays are original C-order IEEE binary64 little-endian words.
Digest fields are raw 32-byte SHA256 values. Integers in headers are big-endian;
the returned HIA word is explicitly little-endian. No file or message is decoded
with pickle, a dynamic evaluator, or a caller-provided state constructor.

## HCSNF001 control artifact: 1952 bytes

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 8 | ASCII HCSNF001 |
| 8 | 4 | version 1 |
| 12 | 4 | budget 40 |
| 16 | 192 | output digest; original arrays digest; selected model ID; selected policy ID; innovation source ID; native ELF digest |
| 208 | 80 | driver_raw 2×5 |
| 288 | 240 | innovation weight 15×2 |
| 528 | 16 | innovation bias 2 |
| 544 | 360 | inactive original actor weight 15×3, identity only |
| 904 | 24 | inactive original actor bias 3, identity only |
| 928 | 1024 | fixed observed contexts 2×64 |

The separate 7208-byte HCSNO002 model retains its existing byte contract unchanged.

## HCSNFQ01 request: 656 bytes

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 8 | ASCII HCSNFQ01 |
| 8 | 4 | version 1 |
| 12 | 4 | budget 40 |
| 16 | 32 | nonzero observed source identity |
| 48 | 32 | expected output-model digest |
| 80 | 32 | expected floor-configuration digest |
| 112 | 512 | observed64 words |
| 624 | 2 | two potential nonterminal buckets, each 0..15 |
| 626 | 6 | zero reserved bytes |
| 632 | 16 | two potential innovation uniforms in [0,1) |
| 648 | 8 | terminal token uniform in [0,1) |

The request digest covers all656 bytes, including unused predeclared variates.
Only visited nonterminal buckets and selected innovation variates are consumed.
The forced leaf uses bucket0 without drawing another random value.

## HCSNFR01 reply: 80 bytes

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 8 | ASCII HCSNFR01 |
| 8 | 32 | current challenge digest |
| 40 | 1 | actual u8 input code |
| 41 | 3 | zero reserved bytes |
| 44 | 4 | returned u32, little-endian |
| 48 | 32 | bound retained native-artifact digest |

The response contains no state, route, cost counter or innovation outcome. Rust
independently checks the exact integer quote and computes the selected physical
action from its own state. A quote never authorizes another model or request.

## Read-only stdout records

The probe writes newline-terminated JSON records: admitted, challenge, reply_bytes,
and exactly one complete or structured failure when it can return normally.
F64 arrays are represented by their u64 words, preserving signed zero and every
bit. A challenge is bounded to400 words and contains no hidden target. The bridge
caps a record at131072 bytes and a case stream at524288 bytes, and preserves a
partial raw stream when termination prevents a complete JSON record.

Each challenge includes the internally generated session identity. Its digest
domain is `hepta.rust-floor400.challenge.v1`, followed by raw session identity,
floor digest, request digest, current observation digest, and the u8 code. The
bridge requires one unchanged session identity throughout a Rust process request.
The session identity uses an OS-random process namespace and a checked private
counter; it is an instance correlation value, not a policy random variate or an
authentication credential.
