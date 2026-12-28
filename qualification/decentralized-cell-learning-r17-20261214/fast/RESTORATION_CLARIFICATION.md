# Precise scope of the one-LF restoration

The frozen protocol's phrase "identical Python tokens/AST" is too broad if
"tokens" includes nonsemantic newline tokens and source coordinates. The
canonical source has 2,989 tokenizer entries on Python 3.12.16; appending one
LF produces 2,990 entries, adding a trailing NL token and moving the final
DEDENT/ENDMARKER coordinates. The complete tokenizer streams are not identical.

What is verified is identical Python AST, and identical token type/text pairs
after excluding nonsemantic newline markers and coordinates. The executable
function AST used by R16 is unchanged. The recovery helper already checks AST
equality, not an invented complete-token equality. Source hashes and file
lengths necessarily differ, which is why an explicit temporary recovered view
is required for the unchanged R16 loader. The original repository bytes,
frozen protocol, old metadata and old hash check remain untouched.

The recovery proves only this particular single-LF transformation. It is not
a generic normalization procedure, and it does not repair the original R16
fresh-checkout reproduction without the declared wrapper. Inspect
RESTORATION_EVIDENCE.json for the exact hashes, sizes and observed tokenizer
distinction. AST digests in that evidence are interpreter-version-specific;
the replay checks equality directly within the executing interpreter.
