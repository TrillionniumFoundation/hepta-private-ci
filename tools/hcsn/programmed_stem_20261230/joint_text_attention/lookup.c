#include <stdint.h>
#include <stddef.h>
static uint64_t swap(uint64_t v,int d,uint64_t m) {
    uint64_t z=(v^(v>>d)) & m;
    return v^z^(z<<d);
}
void lookup(int dual,int every,int rows,const uint8_t *x,const float *coef,
            float scale,const uint8_t *rom,uint64_t *out,float *last) {
    for(int i=0;i<rows;i++,x+=64) {
        float a[8],b[8];
        for(int j=0;j<8;j++){a[j]=.5f;b[j]=.5f;}
        for(int t=0;t<64;t++) {
            for(int j=0;j<8;j++) {
                int v=(x[t]>>j)&1;
                if(dual)b[j]=coef[v]*b[j]+coef[2+v]*a[j]+coef[4+v];
                a[j]=coef[6+v]*a[j]+coef[8+v];
            }
            if(every || t==63) {
                uint64_t y=0;
                for(int j=0;j<8;j++) {
                    unsigned q=(unsigned)((a[j]-.3984375f)*scale);
                    y|=(uint64_t)rom[q]<<(8*j);
                }
                /* Transpose eight lane codes into consecutive bytes. */
                y=swap(y,7, UINT64_C(0x00aa00aa00aa00aa));
                y=swap(y,14,UINT64_C(0x0000cccc0000cccc));
                y=swap(y,28,UINT64_C(0x00000000f0f0f0f0));
                if(t<7)y&=(UINT64_C(1)<<(8*(t+1)))-1;
                *out++=y;
            }
        }
        if(dual)for(int j=0;j<8;j++)last[i*8+j]=b[j];
    }
}
