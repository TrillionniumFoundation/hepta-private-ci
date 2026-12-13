// Test whether perpetual activity identifies the input without any task-specific write.
constexpr int M=16, NF=6, X=M+1;
__global__ void probe(U* rows,int n,F project,F tab,F out,float gain,int sub){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=M*n)return;
    int d=(i%M)*8;
    U* a=rows+(i/M)*(T+1);
    float s=0,h=.12265590746f,q=0,first=0,second=0;
    int late=0;
    for(int j=0;j<T+2304*sub;j++){
        float u=0,dt=.45f,ep=.0135f;
        if(j<T){
            int g=a[j]*3*D+d;
            float v=project[g]+(j?project[a[j-1]*3*D+D+d]:0);
            u=gain*.55f*tanhf(v)*(1+tanhf(project[g+2*D]));
        }else {dt/=sub;ep/=sub;}
        float k,r,dk,dr,old=s;
        channels(tab,s,0,k,r,dk,dr);
        float sm=s+.5f*dt*(-k*s-r+h+u),hm=h+.5f*ep*(r-h);
        channels(tab,sm,0,k,r,dk,dr);
        s+=dt*(-k*sm-r+hm+u);
        h+=ep*(r-hm);
        if(j==T-1)q=expm1f(s);
        if(j==T+2220*sub-1)first=expm1f(s);
        if(j==T+2256*sub-1)second=expm1f(s);
        late+=(j>=T+1152*sub&&old>-.05f&&s<=-.05f);
    }
    float v=.5f*(first*first+second*second)/(.017f*.017f);
    float v4=v*v*v*v;
    out[NF*i+0]=q;
    out[NF*i+1]=float(q>0);
    out[NF*i+2]=v4/(1+v4);
    out[NF*i+3]=float(late>=3);
    out[NF*i+4]=second;
    out[NF*i+5]=0;
}
struct Ridge {
    double avg[M]={},scale[M]={},r[X][X+1]={};
    void design(F row, int col,double *p){
        for(int i=0;i<M;i++)p[i]=(row[i*NF+col]-avg[i])/scale[i];
        p[M]=1;
    }
    void fit(F rows,int n,int col,const vector<int>& label){
        for(int j=0;j<n;j++)for(int i=0;i<M;i++)avg[i]+=double(rows[(j*M+i)*NF+col])/n;
        for(int j=0;j<n;j++)for(int i=0;i<M;i++){
            double v=rows[(j*M+i)*NF+col]-avg[i];scale[i]+=v*v/n;
        }
        for(int i=0;i<M;i++){scale[i]=std::max(sqrt(scale[i]),.001);r[i][i]=5.;}
        for(int j=0;j<n;j++){
            double p[X+1];design(rows+j*M*NF,col,p);p[X]=label[j];
            for(int a=0;a<X;a++)for(int b=0;b<=X;b++)r[a][b]+=p[a]*p[b];
        }
        for(int i=0;i<X;i++){
            double t=r[i][i];if(!(t>.001))exit(11);
            for(int j=i;j<=X;j++)r[i][j]/=t;
            for(int k=0;k<X;k++)if(k!=i){
                double v=r[k][i];for(int j=i;j<=X;j++)r[k][j]-=v*r[i][j];
            }
        }
    }
    double loss(F rows, int start, int n,int col,const vector<int>& label){
        double sum=0;
        for(int j=start;j<start+n;j++){
            double p[X],s=0;design(rows+j*M*NF,col,p);
            for(int i=0;i<X;i++)s+=p[i]*r[i][X];
            double e=std::clamp(s,0.,1.)-label[j];
            if(!std::isfinite(e))exit(12);
            sum+=e*e;
        }
        return sum/n;
    }
};
void memory_test(Model& net,vector<U>* data,F tab){
    // Obtain all possible current and delayed projections from the trained first block.
    vector<U> dictionary(B*(T+1),0), corpus;
    for(int k=0;k<256;k++)dictionary[k+k/T]=U(k);
    send(net,dictionary.data());net.eval();
    F lookup=mem(256*3*D);
    OK(cudaMemcpy(lookup,net.blocks[0].qkv,256*3*D*4,cudaMemcpyDeviceToDevice));
    vector<int> sizes,labels[3];
    for(int j=1;j<19;j++){
        int lim=data[j].size()/((T+1)*B)*B;
        sizes.push_back(lim);
        corpus.insert(corpus.end(),data[j].begin(),data[j].begin()+lim*(T+1));
    }
    int n=corpus.size()/(T+1),nv=sizes[0],nt=800;
    if(n!=7032||nv!=1200)exit(14);
    for(int i=0;i<n;i++)for(int w=0;w<3;w++){
        U a=corpus[i*(T+1)+(w==0?127:w==1?112:0)];
        labels[w].push_back((a>='a'&&a<='z')||(a>='A'&&a<='Z')||a=='_');
    }
    U* raw=mem<U>(corpus.size());
    OK(cudaMemcpy(raw,corpus.data(),corpus.size(),cudaMemcpyHostToDevice));
    F buf=mem(n*M*NF);
    vector<float> feat(n*M*NF);
    auto embed=[&](int count,float gain,int sub){
        probe<<<(M*count+255)/256,256>>>(raw,count,lookup,tab,buf,gain,sub);
        OK(cudaGetLastError());
        OK(cudaMemcpy(feat.data(),buf,4*count*M*NF,cudaMemcpyDeviceToHost));
    };
    float gains[]={1.f,.3f,.1f,.05f,.03f,.02f,.015f,.01f,.007f,.005f,.003f,.001f};
    int idx=0;
    double best=1.e10;
    printf("],\"curve\":[");
    for(int i=0;i<12;i++){
        embed(nv,gains[i],1);
        Ridge f;f.fit(feat.data(),nt,2,labels[0]);
        double dev=f.loss(feat.data(),nt,nv-nt,2,labels[0]);
        if(dev<best){best=dev;idx=i;}
        printf("%s%.8f",i?",":"",dev);
    }
    printf("],\"gain_index\":%d,\"memory\":[",idx);
    for(int j=0;j<3;j++){
        int sub=j==2?4:1;
        float gain=j==0?1.f:gains[idx];
        embed(n,gain,sub);
        int active=0,changed=0;
        for(int i=nv*M;i<n*M;i++){
            active+=feat[i*NF+3]>.5f;
            changed+=int(feat[i*NF+2]>.5f)!=int(feat[i*NF+3]>.5f);
        }
        printf("%s{\"active\":%d,\"different\":%d,\"loss\":[",j?",":"",active,changed);
        for(int t=0;t<3;t++){
            printf("%s[",t?",":"");
            for(int c=0;c<NF;c++){
                Ridge f;f.fit(feat.data(),nt,c,labels[t]);
                double b=f.loss(feat.data(),nv,n-nv,c,labels[t]);
                printf("%s%.8f",c?",":"",b);
            }
            printf("]");
        }
        printf("]}");
    }
    OK(cudaFree(raw));OK(cudaFree(buf));OK(cudaFree(lookup));
}
