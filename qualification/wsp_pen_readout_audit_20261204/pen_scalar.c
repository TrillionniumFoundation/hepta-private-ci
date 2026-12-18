#include <math.h>
#include <stdint.h>
#include <string.h>

/* Independent scalar replay of pinned hcsn_pen_phase.rs. Explicit fmaf calls
 * match Rust mul_add; compile with -ffp-contract=off. No state or weights mutate. */
int pen_forward(const float *v, const uint8_t *rows, int n, float *features,
                float *scores, uint16_t *spikes) {
    const float *mean=v, *sd=v+2, *table=v+4, *embed=v+2054;
    const float *bias=v+2102, *raw_gain=v+2126, *head=v+2174, *intercept=v+2654;
    float gains[48];
    for(int i=0;i<48;i++) gains[i]=raw_gain[i]>20.0f?raw_gain[i]:log1pf(expf(raw_gain[i]));
    const float decay=(float)exp(-0.2);
    for(int r=0;r<n;r++) {
        float voltage[24]={0}, filtered[24]={0}, sums[24]={0}, output[24]={0};
        uint16_t count=0;
        for(int tick=0;tick<8;tick++) {
            float x=((float)rows[r*16+tick*2]-mean[0])/sd[0];
            float y=((float)rows[r*16+tick*2+1]-mean[1])/sd[1];
            for(int j=0;j<24;j++) {
                float p=fmaf(embed[j*2],x,embed[j*2+1]*y)+bias[j];
                float location=(1.0f/(1.0f+expf(-p)))*1024.0f;
                int ix=(int)location;if(ix>1023)ix=1023;
                float t=location-(float)ix;
                float a[2];
                for(int k=0;k<2;k++) {
                    float step=table[(ix+1)*2+k]-table[ix*2+k];
                    a[k]=t<0.5f?fmaf(t,step,table[ix*2+k]):fmaf(t-1.0f,step,table[(ix+1)*2+k]);
                }
                float signal=gains[24+j]*a[1]-gains[j]*a[0];
                float drive=0.15f+1.7f*(1.0f/(1.0f+expf(-signal)));
                float free=drive+(voltage[j]-drive)*decay;
                filtered[j]*=decay;
                if(free>=0.5f) {
                    float remainder=0.2f-logf((drive-voltage[j])/(drive-0.5f));
                    voltage[j]=-drive*expm1f(-remainder);
                    filtered[j]+=expf(-remainder);count++;
                } else voltage[j]=free;
                float phase=fminf(fmaxf(2.0f*voltage[j],0.0f),1.0f);
                float shape=expf(4.0f-1.0f/fmaxf(phase*(1.0f-phase),1e-7f));
                output[j]=filtered[j]+phase+0.2f*shape;
                sums[j]+=output[j];
            }
        }
        for(int j=0;j<24;j++) { features[r*48+j]=sums[j]/8.0f;features[r*48+j+24]=output[j]; }
        for(int k=0;k<10;k++) {
            float dot=0.0f;
            for(int j=0;j<48;j++) dot=fmaf(head[k*48+j],features[r*48+j],dot);
            scores[r*10+k]=intercept[k]+dot;
        }
        spikes[r]=count;
    }
    return 0;
}
