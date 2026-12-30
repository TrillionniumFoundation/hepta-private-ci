// Readout only, fixed feature layout [mean, last, one].
Real dot(const Real* x,const Real* y) {
    Real v=0.;
    for(int j=0;j<33;++j) v+=x[j]*y[j];
    return v;
}
Vec residual(const Real* x,const std::vector<Vec>& basis) {
    Vec v(x,x+33);
    for(int pass=0;pass<2;pass++) for(const Vec& w:basis) {
        const Real u=dot(v.data(),w.data());
        for(int j=0;j<33;++j) v[j]-=u*w[j];
    }
    return v;
}
Vec edit(const Vec& p,const Vec& d) {
    require(d.size()>=4 && (d.size()-4)%33==0);
    require(0<=d[0] && d[0]<10 && std::floor(d[0])==d[0]);
    const size_t rows=(d.size()-4)/33;
    require(d[3]>=0 && d[3]+1<rows && std::floor(d[3])==d[3]);
    const auto n=static_cast<size_t>(d[3]);
    const int k=static_cast<int>(d[0]);
    const Real *keys=d.data()+4;
    std::vector<Vec> basis;
    for(size_t i=1;i<=n;++i) {
        auto v=residual(keys+33*i,basis);
        const Real r=std::sqrt(dot(v.data(),v.data()));
        if(r>1e-10) {
            for(Real& x:v) x/=r;
            basis.push_back(v);
        }
    }
    Vec v=residual(keys,basis);
    const Real den=dot(v.data(),v.data());
    Vec candidate=p;
    bool accept=den>1e-18 && d[2]>=0.;
    if(accept) {
        for(Real& x:v) x*=d[1]/den;
        accept=dot(v.data(),v.data())<=1.;
        for(int j=0;j<33;j++) {
            auto ix=OUT+j*K+k;
            candidate[ix]+=v[j];
            v[j]=candidate[ix]-p[ix];
        }
        accept=accept && std::abs(dot(keys,v.data())-d[1])<=1e-9;
        for(size_t i=1;i<rows;i++)
            accept=accept && std::abs(dot(keys+33*i,v.data()))<=(i<=n?1e-9:d[2]);
    }
    Vec current=p;
    if(accept) current=candidate;
    Vec result(1,accept?1.:0.);
    append(result,current);
    if(accept) {
        require(current==candidate);
        current=p;
    }
    append(result,current);
    return result;
}
