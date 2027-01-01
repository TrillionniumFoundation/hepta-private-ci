"""Explicit closed research profile dispatch; no implicit fallback."""
def owner(selection):
 if type(selection)is str and selection=="r50-scalar-rne-canonical-v1":
  from . import hia_binary64_sse2 as module
 elif type(selection)is str and selection=="r50-gemm2x128-f32lifted-rne-v1":
  from . import hia_binary64_gemm as module
 elif type(selection)is str and selection=="gaussian33-pairwise-rne-r2":
  from . import hia_binary64_gaussian_pairwise as module
 else:
  from .hia_program_native import HIAProgramNativeRejected
  raise HIAProgramNativeRejected("E_HIA_BINARY64_PROFILE: unknown explicit selection")
 return module
def emit_checked(program,exports,selection,plan,scan_simd):
 return owner(selection).emit_checked(program,exports,selection,plan,scan_simd)
def implementation_hash(base,selection):
 return owner(selection).implementation_hash(base,selection)
def inspect_image(data,image,program,selection,kind):
 return owner(selection).inspect_image(data,image,program,selection,kind)
def uses_core_abort(selection):
 return selection in ("r50-gemm2x128-f32lifted-rne-v1", "gaussian33-pairwise-rne-r2")
def runtime_assumptions(selection):
 if selection in ("r50-gemm2x128-f32lifted-rne-v1", "gaussian33-pairwise-rne-r2"):
  return list(owner(selection).RUNTIME_ASSUMPTIONS)
 owner(selection)
 return [
  "Linux x86-64 LP64 SysV scalar ABI and SSE2 on every available CPU",
  "caller provides a valid ordinary call stack; the only memory used is 16 local bytes and saved RBP",
  "MXCSR is explicitly saved, set to 0x1f80 for the one operation, and restored exactly",
  "RNE, gradual underflow, no FMA; all NaN results canonicalized",
  "linker, loader and IEEE-754 SSE2 hardware semantics are trusted; no external arithmetic imports",
  "source matching and qualification are not a universal machine-checked refinement proof"]
