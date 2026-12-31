/* Serial ABI adapter. The DMR recurrence and all Q28 arithmetic stay in HIA. */
int pipeline(entry kernel, const void *weights, const int8_t *x, size_t count, size_t n,
             const double *rates, int64_t cap, double *fixed, uint8_t *flags) {
    if (!kernel || !count || count>16384 || (n!=64 && n!=96 && n!=128)) return -1;
    int any=0;
    for (size_t i=0; i<count; ++i) {
        double h[24];
        uint64_t input[134], out[52]={0};
        if (project(x+n*i,1,n,rates,h) || prepare_input(x+n*i,1,n,h,input)) return -1;
        if (kernel(weights,768,input,8*(n+6),out,416)) return -2;
        if (out[48]>INT64_MAX || out[49]>INT64_MAX) return -3;
        int64_t z=(int64_t)out[48]-(int64_t)out[49];
        fixed[i]=(double)z*0x1p-57;
        flags[i]=(z>=-cap && z<=cap);
        any|=flags[i];
    }
    return any;
}
