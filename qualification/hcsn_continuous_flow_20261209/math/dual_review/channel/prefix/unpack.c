/* Receiver has no access to an input vector, a length table or a class label. */
#include <stdint.h>
#include <limits.h>
#define MAXLEN 24
#define Q ((int64_t)1<<28)
int64_t stream(const uint8_t *bytes,int64_t nbits,const int64_t *M,const int64_t *B,
               int64_t rad,uint8_t *length,uint8_t *pred,uint8_t *cert,int rows){
    int64_t pos=0;
    for(int r=0;r<rows;r++){
        int64_t z[10]={0},l[10],h[10];
        for(int p=1;p<=MAXLEN;p++){
            int64_t unit=Q>>p;
            for(int j=0;j<10;j++){
                if(pos>=nbits)return -1;
                z[j]=(z[j]<<1)|((bytes[pos>>3]>>(7-(pos&7)))&1);
                pos++;
                l[j]=z[j]*unit-rad;
                h[j]=(z[j]+1)*unit+rad;
                if(l[j]<0)l[j]=0;
                if(h[j]>Q)h[j]=Q;
            }
            int top=-1;
            int64_t max_margin=INT64_MIN;
            for(int a=0;a<10;a++){
                int64_t minimum=INT64_MAX;
                for(int b=0;b<10;b++){
                    if(a==b)continue;
                    int64_t f=B[a*10+b]*Q;
                    const int64_t *d=M+(a*10+b)*10;
                    for(int i=0;i<10;i++)f+=d[i]*(d[i]>=0 ? l[i] : h[i]);
                    if(f<minimum)minimum=f;
                }
                if(minimum>max_margin){
                    max_margin=minimum;
                    top=a;
                }
            }
            if(max_margin>0 || p==MAXLEN){
                pred[r]=(uint8_t)top;
                cert[r]=(uint8_t)(max_margin>0);
                length[r]=(uint8_t)p;
                break;
            }
        }
    }
    return pos;
}
