#include <stdint.h>
#include <math.h>
#define U ((int64_t)1<<28)
int64_t unpack(const uint8_t *bytes,int64_t nbits,const double *C,const double *W,
               double gamma,int64_t delta,uint8_t *len,uint8_t *pred,uint8_t *cert,int rows){
  int64_t pos=0;
  for(int n=0;n<rows;n++){
    int64_t code[10]={0};
    for(int p=1;p<=24;p++){
      double x[10],t[10],k[10],a[10],s[10],score[10]={0};
      for(int i=0;i<10;i++){
        if(pos>=nbits)return -1;
        code[i]=code[i]*2+((bytes[pos/8]>>(7-(pos%8)))&1);
        pos++;
        int64_t left=code[i]*(U>>p)-delta;
        int64_t right=(code[i]+1)*(U>>p)+delta;
        if(left<0)left=0;
        if(right>U)right=U;
        x[i]=(left+right)/(double)U-1;
        t[i]=(right-left)/(double)U;
      }
      for(int j=0;j<10;j++){
        double m=0,v=0;
        for(int i=0;i<10;i++){
          m+=C[j*10+i]*x[i];
          v+=fabs(C[j*10+i])*t[i];
        }
        k[j]=exp(gamma*(m-1));
        v*=gamma;
        /* Endpoint formula for the exponential secant. */
        a[j]=.5*(exp(v)+exp(-v));
        s[j]=(exp(v)-exp(-v))/(2*v);
        for(int c=0;c<10;c++)score[c]+=k[j]*W[j*10+c];
      }
      int y=0;
      for(int i=1;i<10;i++)if(score[i]>score[y])y=i;
      int valid=1;
      for(int r=0;r<10;r++){
        if(r==y)continue;
        double f=0,grad[10]={0};
        for(int j=0;j<10;j++){
          double d=k[j]*(W[j*10+y]-W[j*10+r]);
          f+=d*(d<0?a[j]:1);
          double g=d*gamma*(d<0?s[j]:1);
          for(int i=0;i<10;i++)grad[i]+=g*C[j*10+i];
        }
        for(int i=0;i<10;i++)f-=t[i]*fabs(grad[i]);
        if(f<=1.e-8){valid=0;break;}
      }
      if(valid || p==24){
        pred[n]=y;
        len[n]=p;
        cert[n]=valid;
        break;
      }
    }
  }
  return pos;
}
