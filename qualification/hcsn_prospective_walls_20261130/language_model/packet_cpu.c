#include <stddef.h>

/* Time t=0 is bit zero of the oldest mark in a six-step window. */
static void window(size_t t, size_t k, size_t banks, const float *q, float neutral, float value[6]) {
    for (size_t j = 0; j < 6; ++j)
        value[j] = t + j < 5 ? neutral : q[(t+j-5)*banks+k];
}

void packet_forward(size_t batch, size_t length, size_t banks, float neutral,
                    const float *q, const float *table, float *out) {
    for (size_t b=0; b<batch; ++b) {
        const float *input=q+b*length*banks;
        for (size_t t=0; t<length; ++t) {
            for (size_t k=0; k<banks; ++k) {
                float p[6], v[32][4];
                window(t,k,banks,input,neutral,p);
                for (int i=0;i<32;++i) {
                    for (int c=0;c<4;++c) {
                        float left=table[8*i+c], right=table[8*i+4+c];
                        v[i][c]=left+p[0]*(right-left);
                    }
                }
                for (int depth=1;depth<6;++depth) {
                    int pairs=32>>depth;
                    for (int i=0;i<pairs;++i)
                        for (int c=0;c<4;++c) {
                            float left=v[2*i][c],right=v[2*i+1][c];
                            v[i][c]=left+p[depth]*(right-left);
                        }
                }
                float *output=out+4*((b*length+t)*banks+k);
                for (int c=0;c<4;++c) output[c]=v[0][c];
            }
        }
    }
}

void packet_reverse(size_t batch, size_t length, size_t banks, float neutral,
                    const float *q, const float *table, const float *dy, float *dq) {
    /* The caller initializes dq to zero; overlapping windows add to shared inputs. */
    const int base[6]={0,32,48,56,60,62};
    for (size_t b=0;b<batch;++b) {
        const float *input=q+b*length*banks;
        float *gradient=dq+b*length*banks;
        for (size_t t=0;t<length;++t) {
            for (size_t k=0;k<banks;++k) {
                float p[6],v[64],dif[63],adj[64];
                window(t,k,banks,input,neutral,p);
                const float *g=dy+4*((b*length+t)*banks+k);
                for (int i=0;i<64;++i) {
                    const float *leaf=table+4*i;
                    v[i]=leaf[0]*g[0]+leaf[1]*g[1]+leaf[2]*g[2]+leaf[3]*g[3];
                }
                for (int depth=0;depth<6;++depth) {
                    int pairs=32>>depth;
                    for (int i=0;i<pairs;++i) {
                        float left=v[2*i], d=v[2*i+1]-left;
                        dif[base[depth]+i]=d;
                        v[i]=left+p[depth]*d;
                    }
                }
                adj[0]=1.0f;
                for (int depth=5;depth>=0;--depth) {
                    int count=32>>depth;
                    float total=0.0f;
                    for (int i=0;i<count;++i) total+=adj[i]*dif[base[depth]+i];
                    if (t+(size_t)depth>=5) gradient[(t+(size_t)depth-5)*banks+k]+=total;
                    if (depth>0) {
                        for (int i=count-1;i>=0;--i) {
                            float a=adj[i];
                            adj[2*i]=a*(1.0f-p[depth]);adj[2*i+1]=a*p[depth];
                        }
                    }
                }
            }
        }
    }
}
