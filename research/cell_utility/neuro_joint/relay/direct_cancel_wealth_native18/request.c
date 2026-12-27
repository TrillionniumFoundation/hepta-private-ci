/* Q18 probabilities and Q24 weights. Forecast is legal before the label exists. */
#include <stdint.h>
#include <string.h>

#define Q (UINT64_C(1)<<18)
#define W (UINT64_C(1)<<24)

uint64_t f0(const unsigned char *p, uint64_t size, unsigned char *out, uint64_t room,
            unsigned char *extra, uint64_t capacity) {
    (void)extra;
    (void)capacity;
    if (size!=72 || room<56) return 102;
    uint32_t f[18];
    memcpy(f,p,72);
    const uint64_t y=f[16], d=f[17];
    if (y>3 || (d!=2 && d!=4)) return 100;
    uint64_t a[4],q[4][3],total=0;
    for (int i=0;i<4;i++) {
        if (!f[i]) return 100;
        a[i]=f[i];
        total+=a[i];
        for (int j=0;j<3;j++) q[i][j]=f[4+3*i+j];
        if (q[i][0]+q[i][1]+q[i][2]!=Q) return 100;
    }
    if (total!=W) return 100;
    uint64_t output[7]={0},rank[3],left=Q;
    for (int j=0;j<3;j++) {
        uint64_t u=0;
        for (int i=0;i<4;i++) u+=a[i]*q[i][j];
        output[j]=u/W;
        left-=output[j];
        rank[j]=4*(u%W)+(2-j);
    }
    for (int j=0;j<3;j++) {
        unsigned above=0;
        for (int k=0;k<3;k++) above+=(rank[k]>rank[j]);
        output[j]+=(left>above);
    }
    if (y==3) {
        memcpy(output+3,a,sizeof a);
    } else {
        uint64_t den=d*Q*Q,remain=W;
        uint64_t base=den-Q*output[y]-5*Q;
        for (int k=0;k<3;k++) base+=output[k]*output[k];
        for (int i=0;i<4;i++) {
            uint64_t v=base+Q*q[i][y];
            for (int k=0;k<3;k++) v-=output[k]*q[i][k];
            output[3+i]=(a[i]*v+den-1)/den;
            remain-=output[3+i];
        }
        for (int i=0;i<4;i++) output[3+i]+=remain/4+(remain%4>(uint64_t)i);
    }
    memcpy(out,output,56);
    return 0;
}
