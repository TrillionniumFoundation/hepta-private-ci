#include <stdint.h>
#include <stddef.h>
typedef __uint128_t wide;

static const uint32_t D = 65536u, B = 10000u;

static inline wide square(uint32_t x) { return (wide)x*x; }

int check_gate(uint32_t r,uint32_t k,uint32_t u,uint32_t n,uint32_t f) {
    if (r>4096 || (k!=2 && k!=3) || u>D || n>D-u || (k==2 && n!=0) || f>2*B)
        return -1;
    if (r==0) return 0;
    uint32_t c = D-u-n;
    wide cost = (wide)f*D*D;
    wide H = square(D-u)+square(n)+square(c);
    if (H*B<=cost) return 0;
    if (r==1) {
        if ((square(u)+square(n)+square(D-c))*B<=cost) return 0;
        if (k==3 && (square(u)+square(D-n)+square(c))*B<=cost) return 0;
        return 1;
    }
    wide v = (wide)2*(r-1)*k*B*D*D;
    wide w = (k-1)*(B*H-cost);
    wide mass = (v/D)*u;
    if (w>mass) w=mass;
    return k*w*(2*mass-w) > (wide)(k-1)*f*(v/B)*v;
}

uint64_t batch(const uint32_t *rows, size_t count, uint32_t repeats) {
    uint64_t total = 0;
    for (uint32_t j=0;j<repeats;j++) {
        for (size_t i=0;i<count;i++) {
            const uint32_t *v = rows+5*i;
            int x = check_gate(v[0],v[1],v[2],v[3],v[4]);
            if (x<0) return UINT64_MAX;
            total += (uint64_t)x;
        }
    }
    return total;
}
