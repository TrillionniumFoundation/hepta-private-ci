/* Only transports HIA state and head bits, all arithmetic in the frozen native library. */
#include <stddef.h>
#include <stdint.h>
typedef uint64_t U;
typedef U (*step)(U,U,U,U);
typedef U (*difference)(U,U);
int terminal(const int8_t *x, size_t n, size_t t, U *y, step update_b, step update_a,
             difference delta, step linear){
    if(!x||!n||n>1500000||t<1||t>21||!y||!update_b||!update_a||!delta||!linear)return 1;
    for(size_t i=0;i<n;i++){
        U a[4],b[4];
        for(int j=0;j<4;j++)a[j]=b[j]=UINT64_C(0x3fe0000000000000);
        for(size_t k=0;k<t;k++){
            int v=x[i*t+k];
            if(v< -1||v>1)return 2;
            for(U j=0;j<4;j++){
                U a0=a[j],b0=b[j];
                if(j>=2)b[j]=update_b(j,v+1,b0,a0);
                a[j]=update_a(j,v+1,b0,a0);
            }
        }
        // The linear head has zero coefficient on the fast boundary lane.
        y[i]=linear(0,delta(a[0],a[1]),delta(b[2],b[3]),delta(a[2],a[3]));
    }
    return 0;
}
