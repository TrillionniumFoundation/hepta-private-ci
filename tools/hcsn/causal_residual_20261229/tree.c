/* Fixed binary reduction, power-of-two lengths, round after each primitive. */
#include <stddef.h>

static inline float reduce(float *v,size_t n) {
    while (n>1) {
        n>>=1;
        for (size_t k=0;k<n;k++) v[k]=v[k]+v[n+k];
    }
    return v[0];
}

int project(size_t n,size_t d,const float *x,const float *u,const float *b,
            const float *parent,float *out,int enabled) {
    if (d==0 || d>4096 || (enabled!=0 && enabled!=1)) return 1;
    size_t width=1;
    while(width<d) width*=2;
    for (size_t i=0;i<n;i++) {
        if (!enabled) {
            for (size_t c=0;c<4;c++) out[i*4+c]=parent[i*4+c];
            continue;
        }
        float factors[3][4];
        for (size_t t=0;t<3;t++) {
            const float *row=x+i*96+t*32;
            float projection[4096],products[4096];
            for (size_t j=0;j<d;j++) {
                for (size_t k=0;k<32;k++) products[k]=u[32*j+k]*row[k];
                projection[j]=reduce(products,32);
            }
            for (size_t c=0;c<4;c++) {
                const float *decoder=b+(c+(t==2 ? 4:0))*d;
                for (size_t j=0;j<d;j++) products[j]=projection[j]*decoder[j];
                for (size_t j=d;j<width;j++) products[j]=0.f;
                factors[t][c]=reduce(products,width);
            }
        }
        for (size_t c=0;c<4;c++) {
            float a=(factors[0][c]-.5f)/16.f;
            float b1=(factors[1][c]-.5f)/8.f;
            float g=(a+b1)*factors[2][c];
            out[i*4+c]=parent[i*4+c]+g;
        }
    }
    return 0;
}
