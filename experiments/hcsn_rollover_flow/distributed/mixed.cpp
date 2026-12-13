// Standalone FP32 centered replay. Model calibration and optional paired reference
// are deliberately separate from the FP32 path. Same stdin/stdout as fit.py.
#define DIST_STABLE_LIBRARY
#include "stable.cpp"
#include <cstdlib>

namespace mixed {
using namespace distributed_stable;
static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);
using Row=std::array<double,count>;
using Record=std::array<double,4>;
constexpr float fm=float(MU), fn=float(NU);
constexpr float gap_limit=16.f*std::numeric_limits<float>::epsilon();
constexpr float tiny=32.f*std::numeric_limits<float>::denorm_min();

struct Center32 {
    float a,d0,d1,d2,d3,r1,r2,r3;
};
struct Receiver32 {
    float tangent, own, other_minus_own, gap, x, y, u, v;
    float station_offset, receiver_slope, weight_slope;
};
struct Path32 {
    Center32 c[ticks];
    Receiver32 head;
};
static Path32 local[2];

void calibrate() {
    setup();
    for(int k=0;k<2;k++){
        for(int j=0;j<ticks;j++){
            const auto& a=paths[k].c[j];
            local[k].c[j]={float(a.a),float(a.d0),float(a.d1),float(a.d2),
                           float(a.d3),float(a.r1),float(a.r2),float(a.r3)};
        }
        const auto& a=paths[k].head;
        Wide x=a.x,y=a.y,q=fourth(x)+fourth(y);
        Wide dw=4*x*x*x*y*y*y*(y-x)/square(q);
        Wide slope0=Wide(a.own)+Wide(a.other_minus_own)*fourth(x)/q+Wide(a.gap)*dw;
        local[k].head={float(a.tangent),float(a.own),float(a.other_minus_own),
                       float(a.gap),float(a.x),float(a.y),float(a.u),float(a.v),
                       float(direct(k,0).second-1),float(slope0),float(dw)};
    }
}

inline float power_secant(float x,float d) {
    return (2*x+d)*(x*x+square(x+d));
}
inline float receive32(const Receiver32& h,float wire,float p,float& derivative,float& offset) {
    float jac=h.tangent+p;
    float x=h.x+wire,y=h.y+wire;
    float u=fourth(x),v=fourth(y),sum=u+v;
    float w=u/sum;
    float sec=(power_secant(h.x,wire)*h.v-power_secant(h.y,wire)*h.u)/
              ((h.u+h.v)*sum);
    float dw=4*x*x*x*y*y*y*(y-x)/(sum*sum);
    float shared=h.own+h.other_minus_own*w;
    derivative=jac*(shared+(h.gap+h.other_minus_own*wire)*dw);
    // Compute (w'(wire)-w'(0))/wire by divided differences of
    // (xy)^3 and (x^4+y^4)^2. Cancel the displacement symbolically.
    float a=x*y,a0=h.x*h.y;
    float cubic=(h.x+h.y+wire)*(a*a+a*a0+a0*a0);
    float denom=(sum+h.u+h.v)*(power_secant(h.x,wire)+power_secant(h.y,wire));
    float dsec=(4*(h.y-h.x)*cubic-h.weight_slope*denom)/(sum*sum);
    float change=wire*(h.other_minus_own*(sec+dw)+h.gap*dsec);
    offset=h.station_offset+p*h.receiver_slope+jac*change;
    return wire*(shared+h.gap*sec);
}

struct Audit {
    unsigned refinements=0;
    unsigned has_slope=0;
    unsigned erased=0;
    float raw=0;
    float suffix_offset=0,peak_offset=0;
    unsigned nonzero_offset=0;
};

// Quadratic through quartic terms retained. The relative residual denominator
// is the sum of magnitudes in the small equation. No higher-precision fallback.
bool update(int k,float delta,Audit& audit,float& value,float& derivative,float& offset) {
    const auto& path=local[k];
    float s=0,h=0,p=0,q=0;
    for(const Center32& c:path.c) {
        float rhs=s+fm*h,lin=c.a*delta,b=rhs/c.d0;
        float z=lin+b;
        float corr=z*(2*c.d1+z*(3*c.d2+z*4*c.d3));
        b-=z*z*(c.d1+z*(c.d2+z*c.d3))/(c.d0+corr);
        for(int more=0;;more++){
            z=lin+b;
            if(!(std::abs(z)<1.e-5f))return false;
            float nonlinear=z*z*(c.d1+z*(c.d2+z*c.d3));
            float gap=c.d0*b+nonlinear-rhs;
            corr=z*(2*c.d1+z*(3*c.d2+z*4*c.d3));
            if(std::abs(gap)<=gap_limit*(std::abs(b)+std::abs(nonlinear)+std::abs(rhs))+tiny)
                break;
            if(more==3)return false;
            ++audit.refinements;
            b-=gap/(c.d0+corr);
        }
        float db=(p+fm*q-c.a*corr)/(c.d0+corr);
        float dr=z*(2*c.r2+3*z*c.r3);
        p=2*db-p;
        q=(1-fn)*q+fn*(c.r1*db+dr*(c.a+db));
        s=2*b-s;
        h=(1-fn)*h+fn*(c.r1*b+z*z*(c.r2+z*c.r3));
    }
    // A single rounded displacement in log-quote coordinates crosses the wire.
    float wire=path.head.tangent*delta+s;
    value=receive32(path.head,wire,p,derivative,offset);
    return std::isfinite(value)&&std::isfinite(derivative)&&std::isfinite(offset);
}

using Offsets=std::array<float,count>;
bool replay(const Row& row,float scale,Audit& audit,Record& record,Offsets* offsets=nullptr) {
    float delta=0,peak=0,g=1,radius=0;
    for(int i=0;i<count;i++) {
        float val,j,dj;
        if(!update(i&1,delta,audit,val,j,dj))return false;
        if(offsets)(*offsets)[i]=dj;
        if(dj!=0)++audit.nonzero_offset;
        audit.peak_offset=std::max(audit.peak_offset,std::abs(dj));
        if(i){
            float& s=audit.suffix_offset;
            s+=(dj+s*dj);
        }
        if(j!=1.f)++audit.has_slope;
        peak=std::max(peak,std::abs(j-1.f));
        if(i)g*=j;
        delta=val+scale*float(row[i]);
        radius=std::max(radius,std::abs(delta));
    }
    record={double(delta/scale),double(radius),double(g),double(peak)};
    return std::isfinite(delta/scale)&&std::isfinite(audit.suffix_offset)&&std::isfinite(g);
}

// Matched negative control: encode the actual absolute pulse in binary32 at
// each station and recover its displacement from the known alternating base.
bool absolute_wire(const Row& row,float scale,Audit& audit) {
    float delta=0;
    for(int i=0;i<count;i++) {
        float val=0,j,dj;
        if(delta!=0 && !update(i&1,delta,audit,val,j,dj))return false;
        // At exactly zero, the centered map is exactly zero.
        float x=val+scale*float(row[i]);
        float center=i%2==0?-.5f:0.f;
        delta=(center+x)-center;
        if(i%2==0 && delta==0)++audit.erased;
    }
    audit.raw=delta/scale;
    return std::isfinite(audit.raw);
}

// Optional instrumentation after the FP32 replay. The paired FP64 comparator
// runs independently; results from it never enter the FP32 trajectory.
bool reference(const Row& row,double scale,double& score,double& multiplier,const Offsets& offsets,double& max_diff) {
    double delta=0;
    multiplier=1;
    fallback_count=0;
    for(int i=0;i<count;i++) {
        auto out=station(i&1,delta);
        max_diff=std::max(max_diff,std::abs((out.second-1)-offsets[i]));
        if(i)multiplier*=out.second;
        delta=out.first+scale*row[i];
    }
    score=delta/scale;
    return std::isfinite(score)&&fallback_count==0;
}

int smoke() {
    double err[2]={},rel[2]={},gradient[2]={},largest[2]={},compensated[2]={};
    unsigned refined=0;
    for(int k=0;k<2;k++){
        Audit a;
        for(float d:{0.f,1.e-14f,-1.e-14f,1.e-12f,-1.e-12f,2.4e-10f,-2.4e-10f,
                     1.e-9f,-1.e-9f,1.e-8f,-1.e-8f,4.e-8f,-4.e-8f}){
            float z,g,dg;
            if(!update(k,d,a,z,g,dg))return 6;
            auto ref=direct(k,d);
            double e=double(mag(Wide(z)-(ref.first-paths[k].output)));
            if(d!=0)rel[k]=std::max(rel[k],e/std::abs(d));
            else if(z!=0)return 7;
            err[k]=std::max(err[k],e);
            gradient[k]=std::max(gradient[k],double(mag(Wide(g)-ref.second)));
            compensated[k]=std::max(compensated[k],double(mag(Wide(dg)-(ref.second-1))));
            largest[k]=std::max(largest[k],double(std::abs(g-1.f)));
        }
        refined+=a.refinements;
        if(rel[k]>1.e-6 || gradient[k]>1.e-6 || compensated[k]>1.e-10)return 8;
    }
    std::printf("{\"cases\":26,\"max_station_error\":[%.12g,%.12g],"
                "\"max_error_per_delta\":[%.12g,%.12g],\"max_gradient_error\":[%.12g,%.12g],"
                "\"max_centered_gradient_error\":[%.12g,%.12g],"
                "\"peak_fp32_slope_deviation\":[%.12g,%.12g],\"refinements\":%u}\n",
                err[0],err[1],rel[0],rel[1],gradient[0],gradient[1],compensated[0],compensated[1],largest[0],largest[1],refined);
    return 0;
}
} // namespace mixed

int main(int argc,char** argv) {
    using namespace mixed;
    if(fread(table,8,4096*8,stdin)!=4096*8)return 1;
    calibrate();
    if(argc==2 && !std::strcmp(argv[1],"--smoke"))return smoke();
    double scale;
    if(fread(&scale,8,1,stdin)!=1 || !(float(scale)>0))return 2;
    Row row;
    std::vector<Row> rows;
    while(fread(row.data(),8,count,stdin)==count)rows.push_back(row);
    if(rows.empty() || rows.size()>4096)return 3;
    const char* output=std::getenv("HCSN_MIXED_AUDIT");
    std::vector<Offsets> offsets(output?rows.size():0);
    std::vector<Record> records(rows.size());
    std::vector<Audit> stats(rows.size());
    int failed=0;
    #pragma omp parallel for schedule(dynamic,4) reduction(+:failed)
    for(int n=0;n<int(rows.size());n++)
        failed+=!replay(rows[n],float(scale),stats[n],records[n],output?&offsets[n]:nullptr);
    if(failed){std::fprintf(stderr,"FP32 guard failed on %d rows\n",failed);return 4;}
    if(output){
        std::vector<std::array<double,12>> data(rows.size());
        #pragma omp parallel for schedule(dynamic,4) reduction(+:failed)
        for(int n=0;n<int(rows.size());n++){
            double ref=0,mult=0,max_diff=0;
            Audit raw;
            failed+=!reference(rows[n],scale,ref,mult,offsets[n],max_diff);
            failed+=!absolute_wire(rows[n],float(scale),raw);
            data[n]={records[n][0],ref,raw.raw,double(stats[n].refinements),
                     double(stats[n].has_slope),double(raw.erased),records[n][2],mult,
                     stats[n].suffix_offset,stats[n].peak_offset,double(stats[n].nonzero_offset),max_diff};
        }
        if(failed){std::fprintf(stderr,"comparison guard failed on %d rows\n",failed);return 5;}
        FILE* f=std::fopen(output,"ab");
        if(!f || std::fwrite(data.data(),sizeof(data[0]),data.size(),f)!=data.size()
              || std::fclose(f)!=0)return 6;
    }
    if(argc==2 && !std::strcmp(argv[1],"--center-gradient")){
        for(size_t n=0;n<rows.size();n++){
            records[n][2]=stats[n].suffix_offset;
            records[n][3]=stats[n].peak_offset;
        }
    }
    return fwrite(records.data(),sizeof(records[0]),records.size(),stdout)==records.size()?0:7;
}
