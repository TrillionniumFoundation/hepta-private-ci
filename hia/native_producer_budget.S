/* Transitional Linux x86-64 process boundary, not HIA policy.
 * Resource values match pinned tools/hia_selfhost_child.py and the native
 * observer template. Set dumpability AFTER exec; preserve the initial stack.
 */
.intel_syntax noprefix
.text
.global codex_hia_producer_budget
codex_hia_producer_budget:
 mov edi, 4
 xor esi, esi
 xor edx, edx
 xor r10d, r10d
 xor r8d, r8d
 mov eax, 157
 syscall
 test rax, rax
 jne .Lfailed
 mov edi, 3
 mov eax, 157
 syscall
 test rax, rax
 jne .Lfailed
 mov edi, 4
 xor esi, esi
 call .Llimit
 mov edi, 0
 mov esi, 10
 call .Llimit
 mov edi, 9
 mov esi, 268435456
 call .Llimit
 mov edi, 3
 mov esi, 8388608
 call .Llimit
 mov edi, 1
 mov esi, 16777216
 call .Llimit
 mov edi, 7
 mov esi, 32
 call .Llimit
 jmp qword ptr [rip + .Lentry]
.Llimit:
 sub rsp, 32
 mov [rsp], rsi
 mov [rsp + 8], rsi
 mov esi, edi
 xor edi, edi
 mov rdx, rsp
 xor r10d, r10d
 mov eax, 302
 syscall
 test rax, rax
 jne .Lfailed
 xor edx, edx
 lea r10, [rsp + 16]
 mov eax, 302
 syscall
 test rax, rax
 jne .Lfailed
 mov rax, [rsp]
 cmp [rsp + 16], rax
 jne .Lfailed
 cmp [rsp + 24], rax
 jne .Lfailed
 add rsp, 32
 ret
.Lfailed:
 mov edi, 125
 mov eax, 60
 syscall
 ud2
.Lentry:
 .quad 0
.section .note.GNU-stack,"",@progbits
