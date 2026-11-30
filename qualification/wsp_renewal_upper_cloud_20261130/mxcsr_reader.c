#if !defined(__x86_64__) || !defined(__linux__)
#error "This independently qualified reader requires Linux x86-64."
#endif
unsigned int hepta_read_mxcsr(void) {
    unsigned int value;
    __asm__ volatile("stmxcsr %0" : "=m"(value));
    return value;
}
