/* Native ABI reference. Disjoint input and output on little-endian hosts. */
#include <stdint.h>
#include <string.h>
typedef uint64_t (*fn)(const unsigned char *,uint64_t,void *,uint64_t);
static uint64_t load(const unsigned char *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}
static uint64_t side(uint64_t n,uint64_t x,uint64_t k) {
    return x>=k ? 1 : n-x>=k ? 2 : 0;
}
uint64_t gate(const unsigned char *p,uint64_t n,void *out,uint64_t m) {
    if (n!=248 || m!=48) return 100;
    uint64_t h=load(p),tag=(uint32_t)h,drop=h>>32&255,phase=h>>40;
    if (tag<3400 || tag>3402 || drop>15 || phase>1) return 101;
    uint64_t a=0,b=0;
    for (uint64_t j=0;j<15;j++) {
        uint64_t e=load(p+8+8*j),v=load(p+128+8*j);
        if (j==drop) {
            if (e || v) return 101;
            continue;
        }
        uint64_t k=e>>40&255,x=v>>48;
        if ((uint32_t)e!=tag || (e>>32&255)!=j || e>>48!=65535 || k>8) return 101;
        if (!phase && v) return 101;
        if (phase && ((e^v)<<16 || x<k || x-k>4088)) return 101;
        a+=k;
        b+=x;
    }
    uint64_t cells=14+(drop==15),counts=4096*cells;
    uint64_t early=side(8*cells,a,6*cells);
    uint64_t final=side(counts,b,cells==15?54383:50757);
    uint64_t action=phase && early==final ? final : 0;
    uint64_t row[6]={h,a,b,early,action,((b<<24)+counts/2)/counts};
    memcpy(out,row,48);
    return 0;
}
uint64_t series(fn f,const unsigned char *p,uint64_t count,unsigned char *out,uint64_t repeats) {
    for (uint64_t j=0;j<repeats;j++)
        for (uint64_t i=0;i<count;i++) {
            uint64_t rc=f(p+248*i,248,out+48*i,48);
            if (rc) return rc;
        }
    return 0;
}
