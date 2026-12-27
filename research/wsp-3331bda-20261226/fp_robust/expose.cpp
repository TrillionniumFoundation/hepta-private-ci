#include "terminal.cpp"
// Real hidden activations and four real output logits at a fixed policy state.
extern "C" int expose(const Table* tables,const I (*w)[85],const I* b,const I (*v)[48],
                      const I* c,const Z* schedule,const I* pub,const I (*emit)[2],I* out) {
    Backward calc{tables,nullptr,nullptr,schedule,emit};
    I den=calc.weighted(nullptr,{0,0},false);
    if(den.lo<S/65536) return 0;
    for(int j=0;j<H;j++) {
        Z norm=0;
        for(int k=43;k<85;k++) norm+=std::max(std::abs(w[j][k].lo),std::abs(w[j][k].hi));
        assert(norm<64*S);
        I z=b[j]+ratio(calc.weighted(w[j]+43,{0,0},false),den,64*S);
        for(int k=0;k<43;k++) z=z+product(w[j][k],pub[k]);
        out[j]={tanh_bound(z.lo,false),tanh_bound(z.hi,true)};
    }
    out[48]={S,S};
    for(int k=0;k<4;k++) {
        I z=c[k];
        for(int j=0;j<H;j++) z=z+product(v[k][j],out[j]);
        out[49+k]=z;
    }
    return 1;
}
