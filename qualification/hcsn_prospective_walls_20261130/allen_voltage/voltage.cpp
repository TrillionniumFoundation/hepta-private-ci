// Driven two-state dual-price neuron. Differentiate the midpoint integrator backwards.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

namespace {
struct State { double u, w; };
struct Price { double h, dh, e, de; };
using Params = std::array<double,7>; // gain, recovery rate, recovery stiffness, input, resting u, mV gain, time per bin
struct Stage { State start, midpoint, first, second; };

struct Cell {
    int arm, last;
    double gamma;
    const double *equity, *slope;
    Params p;
    Price rest;

    Price quote(double u) const {
        const double z = 4 * std::tanh(u / 4);
        const double dz = 1 - z*z/16;
        if (arm == 2) {
            const double h = std::tanh(z), x = std::max(-z, 0.);
            return {h, (1-h*h)*dz, x*x/(1+x), -x*(2+x)/((1+x)*(1+x))*dz};
        }
        const double exponential = std::exp(z < 0 ? gamma*z : -z);
        const double h = z < 0 ? std::expm1(gamma*z)/gamma : -std::expm1(-z);
        double e = 0, de = 0;
        if (z < 0) {
            const double dx = 4./last, at = -z/dx;
            const int j = std::min(last-1, int(at));
            const double t=at-j, c=1-t;
            e = (1+2*t)*c*c*equity[j] + t*c*c*dx*slope[j]
              + t*t*(3-2*t)*equity[j+1] - t*t*c*dx*slope[j+1];
            const double ex = 6*t*c*(equity[j+1]-equity[j])/dx
                + c*(1-3*t)*slope[j] + t*(3*t-2)*slope[j+1];
            de = -ex*dz;
        }
        return {arm==1 ? 0.:h, arm==1 ? 0.:exponential*dz, e, de};
    }

    State field(State y, double input) const {
        const auto q = quote(y.u);
        const double x = y.u-p[4];
        return {p[0]*(q.h-rest.h)-x-y.w+p[3]*input,
                p[1]*(p[2]*x-q.e+rest.e)};
    }

    State back_field(State y, double input, State adj, Params& grad) const {
        const auto q = quote(y.u);
        const double x=y.u-p[4];
        grad[0] += adj.u*(q.h-rest.h);
        grad[1] += adj.w*(p[2]*x-q.e+rest.e);
        grad[2] += adj.w*p[1]*x;
        grad[3] += adj.u*input;
        grad[4] += adj.u*(1-p[0]*rest.dh) + adj.w*p[1]*(rest.de-p[2]);
        return {adj.u*(p[0]*q.dh-1)+adj.w*p[1]*(p[2]-q.de), -adj.u};
    }
};

State advance(State a, double dt, State b) { return {a.u+dt*b.u, a.w+dt*b.w}; }
double product(State a,State b) { return a.u*b.u+a.w*b.w; }
}

extern "C" double run_voltage(int arm, int substeps, int sweeps, const int* limits,
    const double* input, const double* observed, const double* weights, int table_size,
    const double* equity, const double* slope, double gamma, const double* parameters,
    int need_gradient, double* gradient, double* predicted, double* pressure) {
    Cell cell{arm,table_size-1,gamma,equity,slope,{}, {}};
    std::copy_n(parameters, 7, cell.p.begin());
    const auto& p=cell.p;
    cell.rest=cell.quote(p[4]);
    const double dt=p[6]/substeps;
    double loss=0.; Params grad{};
    std::vector<Stage> tape;
    for (int s=0; s<sweeps; ++s) {
        State y{p[4],0};
        const int first=limits[s], last=limits[s+1];
        if (need_gradient) tape.resize((last-first)*substeps);
        for (int t=first; t<last; ++t) {
            for (int m=0; m<substeps; ++m) {
                const State k1=cell.field(y,input[t]);
                const State mid=advance(y,dt/2,k1), k2=cell.field(mid,input[t]);
                if (need_gradient) tape[(t-first)*substeps+m]={y,mid,k1,k2};
                y=advance(y,dt,k2);
            }
            pressure[t]=y.u; predicted[t]=p[5]*(y.u-p[4]);
            const double residual=predicted[t]-observed[t];
            loss+=weights[t]*residual*residual;
        }
        if (!need_gradient) continue;
        State adj{0.,0.};
        for (int t=last-1; t>=first; --t) {
            const double dv=2*weights[t]*(predicted[t]-observed[t]);
            grad[5]+=dv*(pressure[t]-p[4]); grad[4]-=dv*p[5]; adj.u+=dv*p[5];
            for (int m=substeps-1; m>=0; --m) {
                const Stage& step=tape[(t-first)*substeps+m];
                const State mid=cell.back_field(step.midpoint,input[t],{dt*adj.u,dt*adj.w},grad);
                const State start=cell.back_field(step.start,input[t],{dt*mid.u/2,dt*mid.w/2},grad);
                grad[6]+=(product(adj,step.second)+product(mid,step.first)/2)/substeps;
                adj.u+=mid.u+start.u; adj.w+=mid.w+start.w;
            }
        }
        grad[4]+=adj.u;
    }
    std::copy_n(grad.begin(),7,gradient);
    return loss;
}
