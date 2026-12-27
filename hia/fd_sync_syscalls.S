/* Linux x86-64 borrowed-descriptor fsync boundary.
 * u32 codex_hia_fd_sync(i32 fd): zero is the kernel ACK; positive errno is terminal.
 * HIA alone decides EINTR replay and success.
 * Caller owns the same live descriptor throughout this synchronous call.
 * No open, close, seek, rename, record encoding or recovery is performed.
 */
.text
.p2align 4
.globl codex_hia_fd_sync
.type codex_hia_fd_sync,@function
.hidden codex_hia_fd_sync_policy_v1
codex_hia_fd_sync:
    push %rbx
    sub $32, %rsp
    mov %edi, %ebx
    movq $0, 0(%rsp)
    movq $0, 8(%rsp)
.Lpolicy:
    mov %rsp, %rdi
    mov $16, %esi
    lea 16(%rsp), %rdx
    xor %ecx, %ecx
    lea 24(%rsp), %r8
    xor %r9d, %r9d
    call codex_hia_fd_sync_policy_v1
    cmp $0xffffffff, %eax
    jne .Lreturn
    mov $74, %eax
    mov %ebx, %edi
    syscall
    movq $1, 0(%rsp)
    mov %rax, 8(%rsp)
    jmp .Lpolicy
.Lreturn:
    add $32, %rsp
    pop %rbx
    ret
.size codex_hia_fd_sync,.-codex_hia_fd_sync
.section .note.GNU-stack,"",@progbits
