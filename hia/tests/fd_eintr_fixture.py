"""Static EINTR fixture from Hepta e3a9df1, blob f0136820ffd37985db0b068646b4d58c79707c89.
Only its two call symbols use the product namespace.
"""

def native_fixture(mode, descriptor, report, size):
    return f'''
.text
.globl _start
_start:
    lea state(%rip), %rdi
    xor %esi, %esi
    mov ${mode}, %edx
    mov ${descriptor}, %ecx
    lea buffer(%rip), %r8
    mov ${size}, %r9
    call codex_hia_fd_transfer
.Ladvance:
    cmp $1, %eax
    jne .Lfinished
    lea state(%rip), %rdi
    mov $1, %esi
    mov ${mode}, %edx
    mov ${descriptor}, %ecx
    lea buffer(%rip), %r8
    mov ${size}, %r9
    call codex_hia_fd_transfer
    jmp .Ladvance
.Lfinished:
    cmp $2, %eax
    jne .Lfail
    mov $1, %eax
    mov ${report}, %edi
    lea state(%rip), %rsi
    mov $80, %edx
    syscall
    cmp $80, %rax
    jne .Lfail
    mov $1, %eax
    mov ${report}, %edi
    lea buffer(%rip), %rsi
    mov ${size}, %edx
    syscall
    cmp ${size}, %rax
    jne .Lfail
    xor %edi, %edi
    mov $60, %eax
    syscall
.Lfail:
    mov $1, %edi
    mov $60, %eax
    syscall
.data
.p2align 4
state: .zero 80
buffer: .fill {size},1,0x6b
.section .note.GNU-stack,"",@progbits
'''

