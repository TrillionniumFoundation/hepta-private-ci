// Sparse kernel restricted to the .05 neighborhood of a known symbol at every input.
#include "restart_native.cpp"
#include <vector>

struct Recent {
    int at;
    double call, put, memory;
};

extern "C" int matched_scan(const int *slots, const double *shift, const double *table,
                            double *out, int rows, int steps, int n, int current, int tangent) {
    if (!slots || !shift || !table || !out || rows < 1 || steps < 1 || steps > 16384 ||
        n < 1 || n > 100000 || static_cast<idx>(rows)*steps > (1<<25))
        return -1;
    if (current != 0 && current != 1) return -1;
    if (tangent != 0 && tangent != 1) return -1;
    constexpr double beta = .4;
    const auto inactive = features(table,-.5,0);
    std::vector<double> decay(steps+1,1.);
    for (int t=1;t<=steps;++t) decay[t]=.875*decay[t-1];
    std::vector<Recent> cells(n, {-1,0.,0.,0.});
    for (int b=0;b<rows;b++) {
        const int first=b*steps;
        for (int t=first;t<first+steps;t++) {
            for (int h=0;h<4;h++) {
                int i=t*4+h;
                const int key=slots[i];
                if (key==n) {
                    out[i]=0.;
                    continue;
                }
                if (key<0 || key>n || !(std::abs(shift[key])<=.05*(h+1)+1.e-14))
                    return -2;
                if (current) {
                    out[i]=tangent?beta:1.+beta*std::tanh(shift[key]);
                    continue;
                }
                Recent &r=cells[key];
                if (r.at<first) r={first-1,0.,0.,0.};
                const int missed=t-1-r.at;
                if (missed<0) return -3;
                if (missed>0) {
                    r.call=inactive.c+decay[missed]*(r.call-inactive.c);
                    r.put=inactive.p;
                    r.memory*=decay[missed];
                }
                const double f=.24*r.put-.25*r.call;
                const double u=tangent?0.:shift[key];
                if (!(std::abs(f)<.518)) return -4;
                const double z=-.4+1.3*std::tanh(4*(.5+u)+f);
                const auto pair=features(table,z,0);
                r.call=.875*r.call+.125*pair.c;
                r.put=pair.p;
                r.at=t;
                if(tangent){
                    out[i]=beta*(1.+f+r.memory);
                    r.memory=.875*r.memory+.125*out[i];
                } else {
                    const double g=1.+beta*std::tanh(u*(1.+f)+r.memory);
                    out[i]=g;
                    r.memory=.875*r.memory+.125*g*(g-1.);
                }
            }
        }
    }
    return 0;
}
