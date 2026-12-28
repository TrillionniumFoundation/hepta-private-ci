/* Linux x86-64 platform boundary for HIA-owned descriptor transfer.
 * ABI: u32 hia_fd_transfer_v1(state[80], u32 action, u32 mode,
 *                            int fd, void *buffer, u64 length).
 * Caller owns stable, disjoint state and data, and the same live open-file
 * description throughout the transfer. No file opens, closes, seeks or fsync.
 * At most one syscall per ADVANCE/RESUME. HIA owns all errno/progress decisions.
 */
.text
.p2align 4
.globl hia_fd_transfer_v1
.type hia_fd_transfer_v1,@function
.hidden hia_fd_transfer_policy_v1
hia_fd_transfer_v1:
    cmpl $3, %esi
    ja .Linvalid_direct
    push %rbx
    push %r12
    push %r13
    sub $240, %rsp
    mov %rdi, %rbx
    movabs $0x3130494446414948, %rax
    mov %rax, 0(%rsp)
    mov %esi, %eax
    mov %rax, 8(%rsp)
    mov %edx, %eax
    mov %rax, 16(%rsp)
    mov %ecx, %eax
    mov %rax, 24(%rsp)
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    movq $0, 48(%rsp)
    movq $0, 56(%rsp)
    mov %rbx, %rsi
    lea 64(%rsp), %rdi
    mov $10, %ecx
    rep movsq
.Lpolicy:
    mov %rsp, %rdi
    mov $144, %esi
    lea 144(%rsp), %rdx
    mov $80, %ecx
    lea 224(%rsp), %r8
    mov $16, %r9d
    call hia_fd_transfer_policy_v1
    cmp $80, %eax
    jne .Linvalid
    /* Publish the exact HIA state; the REQUEST state is never replayable. */
    lea 144(%rsp), %rsi
    mov %rbx, %rdi
    mov $10, %ecx
    rep movsq
    lea 144(%rsp), %rsi
    lea 64(%rsp), %rdi
    mov $10, %ecx
    rep movsq
    mov 200(%rsp), %r13
    cmp $7, %r13
    jne .Lreturn
    /* A HIA request supplies mode, original fd, pointer, offset and count. */
    mov 160(%rsp), %rax
    mov 168(%rsp), %rdi
    mov 176(%rsp), %rsi
    add 192(%rsp), %rsi
    mov 216(%rsp), %rdx
    syscall
    mov %rax, 48(%rsp)
    movq $4, 8(%rsp)
    jmp .Lpolicy
.Lreturn:
    mov %r13d, %eax
    add $240, %rsp
    pop %r13
    pop %r12
    pop %rbx
    ret
.Linvalid:
    mov $0xffffffff, %eax
    add $240, %rsp
    pop %r13
    pop %r12
    pop %rbx
    ret
.Linvalid_direct:
    mov $0xffffffff, %eax
    ret
.size hia_fd_transfer_v1,.-hia_fd_transfer_v1
.section .note.GNU-stack,"",@progbits
