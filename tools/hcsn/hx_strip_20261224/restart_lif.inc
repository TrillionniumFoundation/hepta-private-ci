if (coeff[0]<0.f) {
        if (op==3) {
            for (int j=t-1;j>=0;--j) {
                const int i=base+j*d;
                float v=h+tape[i]*(x[i]-.5f*h);
                out[i]=v;
                h=.7f*v;
            }
        } else {
            for (int j=0;j<t;++j) {
                const int i=base+j*d;
                const float v=.7f*h+x[i],s=float(v>=.5f);
                out[i]=s;
                if (op==1) {
                    float q=1.f+2.f*fabsf(v-.5f);
                    tape[i]=1.f/(q*q);
                }
                h=v-.5f*s;
            }
        }
        return;
    }
