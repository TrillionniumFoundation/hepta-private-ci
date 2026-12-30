/* Linux x86-64 test reader. Scalar ACT has no device or execution effects. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include "rows.h"

typedef uint64_t (*interpolate)(uint64_t, uint64_t, uint64_t);

static int unpack(const uint32_t *x, unsigned k, uint8_t *v) {
    if (x[0]!=k || x[1]!=tags[k]) return 0;
    uint32_t a=x[2], b=x[3];
    if (k==6) {
        if (a>=1024 || b>=8388608) return 0;
        v[0]=a&1;
        v[1]=b&127;
        v[2]=(b>>7)&127;
        for (unsigned j=3;j<=9;j++) v[j]=(a>>(j-2))&1;
        v[10]=(b>>14)&3;
        v[11]=(a>>8)&1;
        v[12]=(a>>9)&1;
        v[13]=(b>>16)&127;
        return v[1]<=100 && v[2]<=100 && v[13]<=92;
    }
    if (a>=131072 || b>=64) return 0;
    for (unsigned j=0;j<15;j++) v[j]=(a>>j)&1;
    v[15]=b;
    v[16]=(a>>15)&1;
    v[17]=(a>>16)&1;
    return 1;
}

/* Return negative on any error. Caller discards the whole output buffer then. */
int64_t score_batch(interpolate entry, unsigned use_hia, uint32_t k,
                    const uint8_t *frame, size_t length, int32_t *out, size_t n) {
    if (use_hia>1 || (use_hia&&!entry) || !frame || !out || !n || n>65536 ||
        k>=7 || length!=32+16*n || memcmp(frame,hashes[k],32)) return -1;
    const unsigned width=(k==6?14:18);
    const int16_t *row=weights[k];
    int64_t calls=0;
    for (size_t i=0;i<n;i++) {
        uint32_t args[4];
        uint8_t v[18]={0};
        memcpy(args,frame+32+16*i,16);
        if (!unpack(args,k,v)) return -2;
        int32_t total=0;
        if (use_hia) {
            for (unsigned j=0;j<width;j++) {
                const int a=row[j];
                if (!a) continue;
                const uint64_t b=(uint64_t)(a<0?-a:a)<<12;
                const uint64_t t=(uint64_t)v[j]<<12;
                const uint64_t z=entry(0,b,t);
                ++calls;
                if (z>409600) return -3;
                total+=a<0?-(int32_t)z:(int32_t)z;
            }
        } else {
            for (unsigned j=0;j<width;j++) total+=row[j]*v[j];
        }
        out[i]=total;
    }
    return calls;
}

size_t resident_bytes(void) {
    return sizeof(tags)+sizeof(weights)+sizeof(hashes);
}
