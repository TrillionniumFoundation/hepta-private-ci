// Confidence boxes for a signed label payoff integrated over delivered evidence.
#include "../fp_noise/tight.cpp"
extern "C" void evidence(const I* coef,const I (*weights)[4],const Z* schedule,
                         const I (*emit)[2],I* out) {
    assert(schedule[6]==6);
    Backward chain{nullptr,coef,weights,schedule,emit};
    I labels[42]={};
    for(int i=0;i<33;i++) {
        Z x=((i>=16 && i<=30)||i==32)?S:-S;
        labels[i]={x,x};
    }
    out[0]=chain.weighted(labels,{0,0},true);
    out[1]=chain.weighted(nullptr,{0,0},true);
}
