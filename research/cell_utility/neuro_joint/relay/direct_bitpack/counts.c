/* Contract: immutable program table and independent zero-filled scratch from codec.py. */
#include <stdint.h>
#include <string.h>

static inline uint64_t load(const unsigned char *p) {
    uint64_t x;
    memcpy(&x,p,8);
    return x;
}

static inline void put(unsigned char *p,uint64_t x) {
    memcpy(p,&x,8);
}

#define ABI const unsigned char *table,uint64_t tl,const unsigned char *meta,uint64_t ml, \
            const unsigned char *data,uint64_t dl,unsigned char *out,uint64_t ol

static inline uint64_t run(ABI,int pack) {
    if(tl!=5409 || ml!=8 || dl!=(pack?1360:183) || ol!=(pack?183:1360))
        return 0;
    uint64_t n=load(meta),bits=0;
    if(n<1 || n>512 || (pack && load(data)!=n))
        return 0;
    if(!pack)
        put(out,n);
    const unsigned char *z=pack?data:out;
    for(uint64_t i=0;i<4896;i+=32) {
        uint64_t slot=load(table+i),alias=load(table+i+24);
        uint64_t a=load(z+load(table+i+8)),b=load(z+load(table+i+16));
        uint64_t lo=i<544?0:(a+b>n?a+b-n:0),hi=i<544?n:(a<b?a:b);
        uint64_t width=table[4896+hi-lo],digit;
        uint64_t pos=bits>>3,shift=bits&7;
        if(pack) {
            uint64_t v=load(data+slot);
            digit=v-lo;
            if(digit>hi-lo || v!=load(data+alias))
                return 0;
            put(out+pos,load(out+pos)|(digit<<shift));
        } else {
            digit=(load(data+pos)>>shift)&((UINT64_C(1)<<width)-1);
            if(digit>hi-lo)
                return 0;
            put(out+slot,lo+digit);
            put(out+alias,lo+digit);
        }
        bits+=width;
    }
    return bits;
}

uint64_t pack_counts(ABI) { return run(table,tl,meta,ml,data,dl,out,ol,1); }
uint64_t unpack_counts(ABI) { return run(table,tl,meta,ml,data,dl,out,ol,0); }
