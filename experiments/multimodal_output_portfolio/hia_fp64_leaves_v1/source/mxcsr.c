/* Qualification-only MXCSR observation, not HIA scalar math. */
#if !defined(__x86_64__) || !defined(__SSE2__)
#error Linux x86_64 SSE2 required
#endif
_Static_assert(sizeof(unsigned int)==4, "u32");
_Static_assert(sizeof(unsigned long)==8, "LP64");
unsigned int q_mxcsr_get(void) {
    unsigned int value;
    __asm__ volatile ("stmxcsr %0" : "=m" (value) : : "memory");
    return value;
}
void q_mxcsr_set(unsigned int value) {
    __asm__ volatile ("ldmxcsr %0" : : "m" (value) : "memory");
}
unsigned int q_mxcsr_mask(void) {
    unsigned char state[512] __attribute__((aligned(16)));
    __asm__ volatile ("fxsave %0" : "=m" (state) : : "memory");
    unsigned int value = (unsigned int)state[28]
        | ((unsigned int)state[29]<<8)
        | ((unsigned int)state[30]<<16)
        | ((unsigned int)state[31]<<24);
    return value ? value : 0x0000ffbfU;
}
