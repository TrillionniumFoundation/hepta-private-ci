/* Two affine recurrences, fused streaming evaluation for CPU. */
#include <math.h>
#include <stddef.h>
void prefix(const double *X,const double *prototype,const double *table,int nr,int nc,
            int mode,double *out){
  for(int i=0;i<nr;i++){
    const double *s=X+16*i;
    for(int j=0;j<nc;j++){
      const double *t=prototype+16*j;
      double d=0.,p=0.,z=0.;
      for(int k=0;k<8;k++){
        double dx=s[2*k]-t[2*k],dy=s[2*k+1]-t[2*k+1];
        d+=dx*dx+dy*dy;
        if((mode==3 || mode==4 || mode==5) && k!=7)continue;
        double D=d/(2.*(k+1));
        if(mode==5){z=exp(-1.5*D);continue;}
        // reference table on distance in [0,4], linearly interpolated
        double id=D*4096.;
        int ix=(int)id;
        if(ix>16383)ix=16383;
        double t0=id-ix;
        const double *entry=table+4*ix;
        double y=entry[0]+t0*(entry[4]-entry[0]);
        double f=entry[1]+t0*(entry[5]-entry[1]);
        double u=entry[2]+t0*(entry[6]-entry[2]);
        double a=entry[3]+t0*(entry[7]-entry[3]);
        if(mode==3){z=y;continue;}
        if(mode==4){z=u;continue;}
        if(mode==2)y=u;
        if(mode==6){y=u;f=a;}
        if(mode==7)f=.3;
        p=f*(mode==1?1.:1.-p);
        z+=p*(y-z);
      }
      out[(size_t)i*nc+j]=z;
    }
  }
}
