#include <stdint.h>
#include <string.h>
#include <math.h>
typedef int64_t (*compare_fn)(int64_t, int64_t);
static int64_t key(double x) {
    uint64_t b;
    memcpy(&b,&x,8);
    int64_t m=(int64_t)(b & INT64_MAX);
    return (b>>63)?-m:m;
}
int run(const int64_t *nodes, const double *params, const int64_t *roots,
        int trees, int count, const double *x, int rows, double init, double *y,
        compare_fn cmp) {
    for (int i=0;i<rows;i++) {
        double total=init;
        for (int j=0;j<trees;j++) {
            int64_t k=roots[j];
            for (int steps=0;;steps++) {
                if(k<0 || k>=count || steps>=count)return -1;
                int64_t f=nodes[3*k];
                if(f<0){total+=params[k];break;}
                if(f>=16 || !isfinite(x[i*16+f]) || !isfinite(params[k]))return -2;
                int64_t b=cmp(key(x[i*16+f]),key(params[k]));
                if(b!=0 && b!=1)return -3;
                k=nodes[3*k+2-b];
            }
        }
        y[i]=total;
    }
    return 0;
}
