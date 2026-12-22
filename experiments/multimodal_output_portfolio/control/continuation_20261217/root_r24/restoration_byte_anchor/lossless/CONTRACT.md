# R1 phase lossless transport contract

Source 47fcf2b753198999bb0948552c4aeab02a92f9bc, restore 33f5ce5ab2f47bc05f21248827aaa70dd19dea22, decoder 1f7fd883c99822917f67fd5785273376147ba699. This only reads original scientific files and creates a fresh private transport directory. No science entry, model, optimizer, encoder, network, Git operation or subprocess is called.

## Actual input

Indices 0..47 map the registered 48 training slots; 48..95 map their 48 opposite-family pool evaluations. Set j=i%48, F=j//24, P=(j//8)%3, A=(j//4)%2, S=j%4. Families are adaptive_vertex/simultaneous_dyadic16, prices 1/1, 1/2, 1/4, arms mean/implicit_cubic_q8over9. No new scientific slots are authorized by this namespace.

Source root is /home/qian-qi/HeptaRuntimeTasks/ndu-r1-train-v1-F-P-A-S for i<48, otherwise ndu-r1-pool-v1-F-P-A-S in the same parent. Actual first-slot i=0 root ends ndu-r1-train-v1-0-0-0-0.

ROOT receives complete actual ROG_MANIFEST.json and ROG_RESULT.json plus the exact accepted CURRENT pin first. Call pure JSON builder fc9e044160d42a055386f152a3ab575470f7f48e:
eval("("+builderSource+")")(i,manifestText,outerPin,currentPin,I)

It returns whole input_text/input_pin. Fields are schema=hepta.lossless-r1-phase-reception.v1,slot_index,root,base,files. base is the full 3,308,492 B inputs/CURRENT.f32. Every file has path,bytes,sha256,git_blob; files includes the exact actual manifest inventory plus ROG_RESULT.json/ROG_MANIFEST.json. Complete train normally has 8+2 files; pool has no new candidate. Actual failures/partial inventories remain failures; transport does not invent missing artifacts.

Use the previously qualified packer H resource profile unchanged. The existing Python isolated/no-bytecode entry args are ["-I","-B","-c",sourceText,input_pin.sha256], stdin=input_text. ROOT alone freezes/dispatches the complete actual H request and unique key. Native source verifies the exact whole stdin SHA and 32,768 B cap. No new H resource observation or expansion is claimed here.

## Native transport

The pin/read/write bodies are byte-identical to actual J1 packer 21d094f039c9e0b1edac3ab1197359d77fae776d. Preserve regular-file/owner/nlink1/mode0600/no-follow and stable full inode/time/size checks, 4 MiB per-file bounds, exclusive private output/fsync/readback, and final full re-read of every original plus CURRENT. R1 manifest schema,phase,family,owning-task and exact outer result identity are additionally bound.

Only work/R1_CANDIDATE.f32 is XORed against the full original CURRENT and rearranged into four byte planes. Everything else remains raw. New magic is HEPTA-R1-PHASE-ORIGINALS-V1 plus newline, with explicit R1 schema/phase/source_root. Preserve 16 MiB frame cap, zlib level 9, full native decompression roundtrip and 60,000-character chunks. New private directory name is ndu-r24-lossless-r1-slotII-INPUTSHA16. No existing directory is overwritten.

## Complete ROOT restore

Receive the complete native RECEIPT.json and every chunk by its actual declared path and complete pin. Call:
eval("("+restoreSource+")")(receiptText,chunksByPath,manifestText,outerPin,currentBase64,I,B,decoderSource)

Fixed dependencies: I source ecfc9c63df9f85c23432d86c4249f37f9a4b88d6; B source eb086125e40e7045467358b97ab12c443529d975; decoder1f7fd883c99822917f67fd5785273376147ba699. B exposes strict b64decode/b64encode/pinBytes/utf8decode. That inherited text decoder supports the ASCII JSON/logs used here and rejects non-ASCII instead of corrupting original bytes. If such a refusal occurs, preserve the complete frame/chunks and report it; do not fabricate a successful restore.

The restore verifies full chunks/joined encoding/compressed bytes/Adler32/frame/header/current, reverses candidate planes/XOR, checks every original SHA256/Git/size and complete exact manifest inventory/EOF. f32/gz outputs return complete base64; other originals return decoded text. ROOT then runs the unchanged scientific verifier on the original reconstructed bytes. Transport-ready is not science-success.

Original decoder 83e0a6223765cf593a90637f95c4f2fab8df8768 used the repeated-group Base64 regex already observed to exhaust stack on large cold transport. The separately frozen decoder replaces only that validator with the reviewed iterative alphabet/padding scan. Compressed 16 MiB cap, sextet low bits, byte decoding loop, DEFLATE and Adler32 are unchanged. No original science source or prior receipt is rewritten.

## Reproducible source-only checks

Exact delta 4d4c77f036bf8786b5fb6bfbad9c61d854ebcc98: 9 producer edits, 8 restore edits, 1 decoder-function replacement. Apply each unique before→after in order and reverse in reverse order to recover all three complete original files.

Checker 75ba7c64105a00f6874977bbb49d308d9c350661, result 3b19c3763d24b925f1cb34f61ba15442dfd58a08: 186 checks, all 96 unique mappings,unchanged real helpers, full bidirectional deltas, two explicit synthetic transport frames and 6 wrong-phase/root/index rejections. The synthetic train fixture carries all 3,308,492 candidate bytes and 10 files across 74 chunks / 4,418,412 Base64 characters. Pool fixture carries 9 files without candidate. Every original byte is compared.

These fixtures use constructed stored-block zlib, not Python/native zlib level 9. Their explicitly synthetic receipt fields are test inputs only and do not authenticate native facts. Source checker input keys and exact whole pins are in result.inputs; call eval("("+checkerSource+")")(input,I,B). No H/Python/native/model/ref execution occurred.

Independent component peer 3ed58e02440a343476577bae19bba0050e112ab2 and receipt fe4ffe0971656b87bcac2eea3ba8321d92e72614 found no source blocker. Actual native transport/output reception remains pending ROOT.
