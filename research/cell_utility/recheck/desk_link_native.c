#include <stdint.h>
#include <string.h>
uint64_t f0(const uint8_t *p,uint64_t size,uint8_t *out,uint64_t room,
            uint8_t *scratch,uint64_t space) {
    (void)scratch;
    (void)space;
    if(size!=34 || room<16) return 102;
    unsigned x=p[0],y=p[1];
    if(x>=60 || y>=60 || x==y) return 100;
    uint64_t m[4];
    memcpy(m,p+2,sizeof m);
    uint64_t a=UINT64_C(1)<<x,b=UINT64_C(1)<<y;
    if(((m[0]|m[1]|m[2]|m[3])>>60) || ((m[0]|m[1])&a) ||
       ((m[2]|m[3])&b) || (m[0]&b) || (m[3]&a) ||
       (!!(m[1]&b)!=!!(m[2]&a))) return 101;
    uint64_t reverse=!!(m[2]&a);
    uint64_t both=reverse?(m[0]&m[1]&m[2]&m[3]):0;
    memcpy(out,&reverse,8);
    memcpy(out+8,&both,8);
    return 0;
}
