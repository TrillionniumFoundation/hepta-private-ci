"""Deterministic producer for the separately admitted R50 scalar SSE2 profile."""
import struct

def encode(operation):
    if type(operation) is not str or operation not in ("add64", "mul64"):
        raise ValueError("unknown binary64 scalar operation")
    # SysV u64,u64 -> u64. Only RBP is callee-saved; exactly 16 local stack bytes.
    code = bytearray.fromhex("55 48 89 e5 48 83 ec 10")
    code += bytes.fromhex("0f ae 1c 24")                 # stmxcsr [rsp]
    code += bytes.fromhex("c7 44 24 04") + struct.pack("<I", 0x1f80)
    code += bytes.fromhex("0f ae 54 24 04")              # ldmxcsr [rsp+4]
    code += bytes.fromhex("66 48 0f 6e c7 66 48 0f 6e ce") # movq xmm0,rdi; xmm1,rsi
    code += bytes((0xf2, 0x0f, 0x58 if operation == "add64" else 0x59, 0xc1))
    code += bytes.fromhex("66 48 0f 7e c0 0f ae 14 24")  # bits -> rax; restore full MXCSR
    code += bytes.fromhex("48 89 c2 48 b9") + struct.pack("<Q", 0x7fffffffffffffff)
    code += bytes.fromhex("48 21 ca 48 b9") + struct.pack("<Q", 0x7ff0000000000000)
    code += bytes.fromhex("48 39 ca 76 0a 48 b8") + struct.pack("<Q", 0x7ff8000000000000)
    code += bytes.fromhex("c9 c3")
    return bytes(code)
