/*
 * HOST-only constant export from the exact pinned original lsq_parameter().
 * No QNN, model step, fitting, tensor construction or device operations.
 * Build with the real lsq_model.h and lsq_parameters.c; no substitute header.
 */
#include "lsq_model.h"
#include <float.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static int u32(uint32_t value) {
    unsigned char bytes[4];
    for (unsigned i=0; i<4; ++i) bytes[i]=(unsigned char)(value>>(8*i));
    return fwrite(bytes,1,sizeof bytes,stdout)==sizeof bytes ? 0 : -1;
}
static int u64(uint64_t value) {
    unsigned char bytes[8];
    for (unsigned i=0; i<8; ++i) bytes[i]=(unsigned char)(value>>(8*i));
    return fwrite(bytes,1,sizeof bytes,stdout)==sizeof bytes ? 0 : -1;
}
static int f32(float value) {
    uint32_t bits;
    if(!isfinite(value))return -1;
    memcpy(&bits,&value,sizeof bits);
    return u32(bits);
}
static int f64(double value) {
    uint64_t bits;
    if(!isfinite(value))return -1;
    memcpy(&bits,&value,sizeof bits);
    return u64(bits);
}
int main(int argc,char **argv) {
    (void)argv;
    if(argc!=1 || sizeof(float)!=4 || sizeof(double)!=8 || FLT_RADIX!=2 ||
       FLT_MANT_DIG!=24 || DBL_MANT_DIG!=53 || LSQ_GRAPHS!=11)return 2;
    if(lsq_exact_receipt!=0 && lsq_exact_receipt!=1)return 2;
    if(fwrite("HCSNBND1",1,8,stdout)!=8 ||
       u32(1) || u32(11) || u32(39368) || u32(56) ||
       u32((uint32_t)lsq_exact_receipt))return 3;
    for(unsigned i=0;i<6;i++)if(f64(lsq_config[i]))return 3;
    for(unsigned i=0;i<15;i++)if(f64(lsq_rates[i]))return 3;
    for(unsigned i=0;i<15;i++)if(f64(lsq_memory_weights[i]))return 3;
    unsigned original_count=0;
    for(unsigned slot=0;slot<11;slot++) {
        const float *weight=NULL,*bias=NULL;
        unsigned rows=0,cols=0;
        unsigned expected_rows=slot<9?64:28;
        unsigned expected_cols=slot==0?32:slot<9?64:71;
        if(lsq_parameter(slot,&weight,&bias,&rows,&cols)!=LSQ_OK ||
           !weight || !bias || rows!=expected_rows || cols!=expected_cols)return 2;
        if(u32(slot) || u32(rows) || u32(cols) || u32(rows))return 3;
        for(unsigned i=0;i<rows*cols;i++) {
            if(f32(weight[i]))return 3;
            original_count++;
        }
        for(unsigned i=0;i<rows;i++) {
            uint32_t bits;
            memcpy(&bits,&bias[i],sizeof bits);
            if(slot>=9 && bits!=0)return 2;
            if(f32(bias[i]))return 3;
            if(slot<9)original_count++;
        }
    }
    const float *w=NULL,*b=NULL;
    unsigned r=0,c=0;
    if(original_count!=39368 ||
       lsq_parameter(11,&w,&b,&r,&c)!=LSQ_ARGUMENT)return 2;
    return fflush(stdout)==0 && !ferror(stdout) ? 0 : 3;
}
