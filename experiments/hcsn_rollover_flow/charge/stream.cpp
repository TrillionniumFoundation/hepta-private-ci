/* One bank, one process per task. Plant coordinates are never initialized
   again inside the row loop. No labels, reference scores or predictions. */
#define CHARGE_LIBRARY
#include "slot.cpp"
#include "restart.hpp"
#include <random>

namespace charge {
constexpr double perturb=8.e-13;
struct Lane {
    State z{0.,rest};
    State estimate{0.,rest};
    double tick(double u) {
        const double prev=read(z.s);
        z=step(z,u+perturb);
        const double fast=read(z.s);
        estimate={fast,observe(prev,fast,u)};
        return fast;
    }
    void hold(double u){ z=step(z,u); }
};
using Stats=std::array<double,21>;
void check(bool ok){ if(!ok)throw std::runtime_error("stream check"); }
void serve(int n,int c,double alpha,bool extended,int idle) {
    std::vector<Input> w(c);
    check(fread(w.data(),sizeof(Input),c,stdin)==size_t(c));
    std::vector<Lane> lanes(c);
    std::mt19937 rng(771717);
    for(int i=0;i<n;i++){
        Input x;
        check(fread(x.data(),sizeof(Input),1,stdin)==1);
        std::vector<Stats> record(c);
        std::vector<double> score(c);
        std::vector<unsigned char> packet((19*c+7)/8);
        for(int j=0;j<c;j++){
            auto& a=lanes[j];
            auto& m=record[j];
            // Invariant quiet period. Each cell gets a persistent direction.
            double dir=(rng()&1)?1.:-1.;
            for(int l=0;l<idle;l++)a.hold(dir*4.9e-7);
            a.tick(0.);
            double start=charge_of(a.estimate);
            m[0]=start;
            m[1]=std::abs(start-charge_of(a.z));
            // Matched branch on the very same entrance. Omit just the correction,
            // report the terminal code, and discard this diagnostic copy.
            Lane uncentered=a;
            double sum=0;
            for(int k=0;k<1024;k++){
                double part=alpha*(x[k]*w[j][k]);
                double add=part-(k==0?start:0.);
                uncentered.tick(steer(uncentered.estimate,part));
                double cmd=steer(a.estimate,add);
                double old=charge_of(a.z);
                a.tick(cmd);
                sum+=part;
                m[2]=std::max(m[2],std::abs(charge_of(a.z)-old-add));
                m[3]=std::max(m[3],std::abs(charge_of(a.z)-sum));
                m[4]=std::max(m[4],std::abs(a.z.s));
                m[5]=std::max(m[5],std::abs(a.z.h-rest));
                m[6]=std::max(m[6],std::abs(cmd+perturb));
            }
            double final=a.tick(terminal(a.estimate,delta*charge_of(a.estimate)));
            m[7]=final;
            double alt=uncentered.tick(terminal(uncentered.estimate,delta*charge_of(uncentered.estimate)));
            m[19]=code(alt,.025,19);
            auto bits=code(final,.025,19);
            for(int k=0;k<19;k++){
                int b=19*j+k;
                packet[b/8]|=((bits>>k)&1u)<<(b%8);
            }
        }
        for(int j=0;j<c;j++){
            unsigned bits=0;
            for(int k=0;k<19;k++){
                int b=19*j+k;
                bits|=unsigned((packet[b/8]>>(b%8))&1)<<k;
            }
            score[j]=decode(bits,.025,19)/(alpha*delta);
            record[j][8]=bits;
        }
        const int age=103+(47*i)%152,lag=34+i%5;
        for(int j=0;j<c;j++){
            auto& a=lanes[j];
            auto& m=record[j];
            double pulse=-.5;
            for(int k=0;k<c;k++)if(j!=k){
                double t=std::clamp(.5+.5*(score[j]-score[k])/1.e-5,0.,1.);
                pulse*=t*t*(3.-2.*t);
            }
            m[9]=pulse;
            // Select by conservative local observations only. For an independent
            // test extended mode forces the full 13-tick law on every sample.
            const bool small=std::abs(a.estimate.s)+1.e-10<=.003 &&
                             std::abs(a.estimate.h-rest)+1.e-10<=.002;
            if(!extended&&small){
                m[20]=2.;
                reset2(a.z,a.estimate,m[10]);
            }else{
                m[20]=13.;
                check(std::abs(a.estimate.s)+1.e-10<=.023 &&
                      std::abs(a.estimate.h-rest)+1.e-10<=.021);
                reset13(a.z,a.estimate,m[10]);
            }
            m[11]=a.z.s; m[12]=a.z.h;
            a.hold(pulse);
            for(int t=2;t<=age+lag;t++){
                a.hold((rng()&1)?4.9e-7:-4.9e-7);
                if(t==age)m[13]=std::expm1(a.z.s);
            }
            m[14]=std::expm1(a.z.s);
            erase67(a.z,m[15]);
            m[16]=a.z.s; m[17]=a.z.h;
            m[18]=age+lag;
        }
        check(fwrite(record.data(),sizeof(Stats),c,stdout)==size_t(c));
    }
}
}
int main(){
    if(fread(table,8,4096*8,stdin)!=4096*8)return 1;
    rest=charge::field(0.).risk;
    int32_t p[4];double alpha;
    if(fread(p,4,4,stdin)!=4||fread(&alpha,8,1,stdin)!=1)return 2;
    if(p[0]<1||p[0]>4096||p[1]<2||p[1]>10||!(alpha>0.)||p[3]<0||p[3]>80)return 3;
    charge::serve(p[0],p[1],alpha,p[2]==13,p[3]);
    return fgetc(stdin)==EOF?0:4;
}
