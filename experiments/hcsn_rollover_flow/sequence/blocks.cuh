// Two pre-normalized residual blocks. All alternatives share the same weights at init.
// H = B*T*D. QKV arrays are token-major with three D-vectors per row.
constexpr int heads=4, width=D/heads, DD=D*D, layers=2, W=8*DD;
static_assert(P==2*K+layers*W);

template<bool REV> __global__ void rms(F x,F y,F g=nullptr,F h=nullptr){
    int i=blockIdx.x*D+threadIdx.x;
    float v=x[i],r=rsqrtf(1.e-5f+reduce<D,false>(v*v)/D);
    if(REV){
        float dot=reduce<D,false>(g[i]*v)/D;
        h[i]=r*(g[i]-v*r*r*dot);
    }else y[i]=r*v;
}

template<bool REV> __global__ void swish(F x,F y,F grad=nullptr){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    float v=x[i],s=1/(1+expf(-v));
    if(REV)grad[i]*=s*(1+v*(1-s));
    else y[i]=v*s;
}
template<bool REV> __global__ void layout3(F qkv,F q,F k,F v){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    int d=i%width,t=i/width%T,h=i/width/T%heads,b=i/(T*D);
    int j=(b*T+t)*3*D+h*width+d;
    if(REV){qkv[j]=q[i];qkv[j+D]=k[i];qkv[j+2*D]=v[i];}
    else{q[i]=qkv[j];k[i]=qkv[j+D];v[i]=qkv[j+2*D];}
}
template<bool REV> __global__ void layout1(F x,F head){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    int d=i%width,t=i/width%T,h=i/width/T%heads,b=i/(T*D);
    int j=(b*T+t)*D+h*width+d;
    if(REV)head[i]=x[j];
    else x[j]=head[i];
}

template<bool REV> __global__ void recurrent(int m,F x,F tab,F z,F y,F g,F dx){
    int i=blockIdx.x*blockDim.x+threadIdx.x,b=i/D,d=i%D;
    float s=0,h=m==4?0:.07494883f,ds=0,dh=0;
    for(int j=0;j<T;j++){
        int t=REV?T-1-j:j,k=b*T+t,idx=k*D+d,base=k*3*D+d;
        float pre=x[base]+(t?x[base-2*D]:0.f);
        float v=0,f=0,q=tanhf(pre),u=.55f*q,gate=1.f+tanhf(x[base+2*D]),du=0;
        if(REV){v=z[idx];s=t?z[idx-D]:0;f=gate*g[idx];}
        if(m==2){
            if(!REV){s=.8f*s+u;z[idx]=s;v=float(s>.3f);s-=.3f*v;}
            else{
                float r=1/(1+expf(-6.f*(v-.3f)));
                du=ds+(f-.3f*ds)*6*r*(1-r);ds=.8f*du;v=float(v>.3f);
            }
        }else if(m==1||m==6){
            float a=m==1?.55f:0.f;
            if(!REV){s=a*s+(1-a)*u;v=z[idx]=s;}
            else{du=(1-a)*(ds+f);ds=a*(ds+f);}
        }else{
            float k,r,dk,dr;
            channels(tab,s,m,k,r,dk,dr);
            if(!REV){
                s+=.45f*(-k*s-r+h+u);h+=.054f*(r-h);v=z[idx]=s;
            }else{
                float a=ds+f;
                du=.45f*a;
                ds=(1-.45f*(k+s*dk+dr))*a+.054f*dr*dh;
                dh=.45f*a+.946f*dh;
            }
        }
        if(!REV)y[idx]=gate*v;
        else{
            du*=.55f*(1-q*q);
            dx[base]=du;
            if(t==T-1)dx[base+D]=0;
            if(t)dx[base-2*D]=du;
            dx[base+2*D]=g[idx]*v*gate*(2.f-gate);
        }
    }
}

template<bool REV> __global__ void embedding(U* x,F p,F out){
    int i=blockIdx.x*blockDim.x+threadIdx.x,j=i/D;
    int a=x[j+j/T]*D+i%D;
    if(REV)atomicAdd(p+a,out[i]);
    else out[i]=p[a];
}

struct Arena{
    vector<F> list;
    F get(int n){F p=mem(n);list.push_back(p);return p;}
    ~Arena(){for(F p:list)OK(cudaFree(p));}
};
struct Block: Arena{
    // Every forward buffer retained for reverse mode, with reusable local scratch.
    F u=get(H),qkv=get(3*H),mixout=get(H),r=get(H),a=get(H),b=get(2*H),c=get(2*H),y=get(H);
    F dqkv=get(3*H),tmp=get(2*H),d=get(H),dx=get(H);
    F tab,z=nullptr,Q=nullptr,R=nullptr,VV=nullptr,S=nullptr,ds=nullptr,o=nullptr;
    F w,dw,x;
    int m;
    void setup(int mode,F table,F weights,F gradient){
        m=mode;tab=table;w=weights;dw=gradient;
        if(m==5){
            Q=get(H);R=get(H);VV=get(H);S=get(A*heads);ds=get(A*heads);o=get(H);
        }else z=get(H);
    }
    void attention(bool rev){
        int n=B*heads;
        float scale=1/sqrtf(width);
        if(!rev){
            layout3<false><<<H/TILE,TILE>>>(qkv,Q,R,VV);
            mm(T,T,width,R,true,Q,false,S,scale,n);
            soft<false><<<n*T,T>>>(S,ds);
            mm(width,T,T,VV,false,S,false,o,1,n);
            layout1<false><<<H/TILE,TILE>>>(mixout,o);
        }else{
            // qkv no longer needed in attention. Its three chunks hold dQ, dK, dV.
            layout1<true><<<H/TILE,TILE>>>(d,o);
            mm(T,T,width,VV,true,o,false,ds,1,n);
            mm(width,T,T,o,false,S,true,qkv+2*H,1,n);
            soft<true><<<n*T,T>>>(S,ds);
            mm(width,T,T,R,false,ds,false,qkv,scale,n);
            mm(width,T,T,Q,false,ds,true,qkv+H,scale,n);
            layout3<true><<<H/TILE,TILE>>>(dqkv,qkv,qkv+H,qkv+2*H);
        }
    }
    F forward(F input){
        x=input;
        rms<false><<<N,D>>>(x,u);
        mm(3*D,N,D,w,false,u,false,qkv);
        if(m==5)attention(false);
        else recurrent<false><<<B*D/TILE,TILE>>>(m,qkv,tab,z,mixout,d,dqkv);
        mm(D,N,D,w+3*DD,false,mixout,false,r);
        residual<<<H/TILE,TILE>>>(r,x);
        rms<false><<<N,D>>>(r,a);
        mm(2*D,N,D,w+4*DD,false,a,false,b);
        swish<false><<<2*H/TILE,TILE>>>(b,c);
        mm(D,N,2*D,w+6*DD,false,c,false,y);
        residual<<<H/TILE,TILE>>>(y,r);
        return y;
    }
    F backward(F gy){
        mm(D,2*D,N,gy,false,c,true,dw+6*DD);
        mm(2*D,N,D,w+6*DD,true,gy,false,tmp);
        swish<true><<<2*H/TILE,TILE>>>(b,c,tmp);
        mm(2*D,D,N,tmp,false,a,true,dw+4*DD);
        mm(D,N,2*D,w+4*DD,true,tmp,false,d);
        rms<true><<<N,D>>>(r,a,d,dx);
        residual<<<H/TILE,TILE>>>(dx,gy);
        mm(D,D,N,dx,false,mixout,true,dw+3*DD);
        mm(D,N,D,w+3*DD,true,dx,false,d);
        if(m==5)attention(true);
        else recurrent<true><<<B*D/TILE,TILE>>>(m,qkv,tab,z,mixout,d,dqkv);
        mm(3*D,D,N,dqkv,false,u,true,dw);
        mm(D,N,3*D,w,true,dqkv,false,d);
        rms<true><<<N,D>>>(x,u,d,tmp);
        residual<<<H/TILE,TILE>>>(dx,tmp);
        return dx;
    }
};

struct Model: Arena{
    U* x=mem<U>(B*(T+1));
    F p=get(P),g=get(P),m=get(P),v=get(P),e=get(H),y=get(H),gy=get(H),last=get(H),
      w=get(N*V),loss=get(N);
    int mode;
    Block blocks[layers];
    Model(int i,F table):mode(i){
        for(int j=0;j<layers;j++)blocks[j].setup(i,table,p+K+j*W,g+K+j*W);
    }
    ~Model(){OK(cudaFree(x));}
    void compute(bool train){
        embedding<false><<<H/TILE,TILE>>>(x,p,e);
        F out=e;
        for(auto& b:blocks)out=b.forward(out);
        rms<false><<<N,D>>>(out,y);
        mm(V,N,D,p+P-K,true,y,false,w);
        score<<<N,V>>>(x,w,loss);
        if(!train)return;
        mm(D,N,V,p+P-K,false,w,false,gy);
        mm(D,V,N,y,false,w,true,g+P-K);
        rms<true><<<N,D>>>(out,y,gy,last);
        F delta=last;
        for(int j=layers-1;j>=0;j--)delta=blocks[j].backward(delta);
        OK(cudaMemset(g,0,K*sizeof(float)));
        embedding<true><<<H/TILE,TILE>>>(x,g,delta);
        OK(cudaGetLastError());
    }
