/* Audit the same integer suffix construction without reading stream state. */
#include "r3_integer.c"
int audit_suffix(int k,const Mat *T,Z *data){
    if(k<12||k>18)return 0;
    for(int mask=0;mask<(1<<k);mask++){
        Row in[3]={{{H,0,-H,0,0,0,0,0,0},0,{0}},
                   {{H,H,-H,-H,0,0,0,0,0},0,{0}},
                   {{0,0,0,0,-5*H/16,-3*H/4,5*H/16,3*H/4,0},0,{0}}};
        for(int j=0;j<3;j++){
            back(in+j,T+2);
            for(int t=k-1;t>=0;t--)back(in+j,T+((mask>>t)&1));
        }
        Row out[2];Z eta[2];int cert;
        if(!cubic(in,out,k,eta,&cert))return 0;
        for(int j=0;j<2;j++)memcpy(data+21*mask+9*j,out[j].a,9*sizeof(Z));
        data[21*mask+18]=eta[0];data[21*mask+19]=eta[1];
        data[21*mask+20]=cert;
    }
    return 1;
}
