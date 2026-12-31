/* Post-run alternative, same rate table and CPU types as kernels.c. */
#include "kernels.c"
enum { KNOTS=32 };

void cubic_build(int n,const uint8_t *tokens,const Atom *tab,const Coef *rates_table,
                 int mode,R *state){
    R *a=state,*lo=state+KNOTS,*b=lo+KNOTS;
    for(int k=0;k<KNOTS;k++){
        a[k]=(R).5;lo[k]=0;if(mode==0)b[k]=(R).375;
    }
    for(int i=0;i<n;i++){
        int t=tokens[i];if(t==NIL)continue;
        Atom z=tab[t];const Coef *row=rates_table+t*KNOTS;
        if(mode==0){
            for(int k=0;k<KNOTS;k++)
                b[k]+=row[k].pb*(z.steady-b[k])+row[k].g*(a[k]-z.eq);
        }
        for(int k=0;k<KNOTS;k++){
            R step=row[k].pa*(z.eq-a[k])+lo[k],y=a[k]+step;
            lo[k]=(a[k]-y)+step;
            a[k]=y;
        }
    }
}
static inline int stencil(R alpha,R *w){
    R p=(LOG2(alpha)+(R)10)*(R)(KNOTS-1)/(R)14;
    int start=(int)p-1;
    if(start<0)start=0;
    if(start>KNOTS-4)start=KNOTS-4;
    R x=p-(R)start,u=x-1,v=x-2,t=x-3;
    w[0]=-u*v*t/6;
    w[1]=x*v*t/2;
    w[2]=-x*u*t/2;
    w[3]=x*u*v/6;
    return start;
}
void cubic_plan(int m,const R *alpha,int *idx,R *weights){
    for(int j=0;j<m;j++)idx[j]=stencil(alpha[j],weights+4*j);
}
void cubic_query(int m,const R *alpha,const R *state,R *result){
    for(int j=0;j<m;j++){
        R w[4];const R *a=state+stencil(alpha[j],w);
        R y=w[0]*a[0];
        for(int k=1;k<4;k++)y+=w[k]*a[k];
        result[j]=y;
    }
}
