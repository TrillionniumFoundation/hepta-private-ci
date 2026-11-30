/* Shared-weight, independently initialized streams. Each sequence is consumed,
   differentiated, and discarded before the next one; powers grow on demand. */
#include "../transport.c"

int pack_batch(const int32_t *symbols,const int32_t *ends,int groups,
               int32_t *keys,int32_t *lengths,int32_t *run_ends) {
    int cursor=0, last=0;
    for(int g=0;g<groups;++g){
        if(ends[g]<=last)return -2;
        int count=runs(symbols+last,ends[g]-last,keys+cursor,lengths+cursor);
        cursor+=count;run_ends[g]=cursor;last=ends[g];
    }
    return cursor;
}

int dense_batch(const int32_t *symbols,const int32_t *ends,int groups,int d,
                const real_t *mat,const real_t *init,const real_t *bars,real_t *out,
                real_t *gx,real_t *gm) {
    size_t size=(size_t)3*d*d;
    real_t *local=malloc(size*sizeof(real_t));
    if(!local)return -1;
    memset(gm,0,size*sizeof(real_t));
    int start=0,status=0;
    for(int g=0;g<groups;++g){
        if(ends[g]<=start){status=-2;break;}
        status=dense_train(symbols+start,ends[g]-start,3,d,mat,init,bars+(size_t)g*d,
                            out+(size_t)g*d,gx+(size_t)g*d,local);
        if(status)break;
        for(size_t i=0;i<size;++i)gm[i]+=local[i];
        start=ends[g];
    }
    free(local);return status;
}

int shared_batch(const int32_t *keys,const int32_t *lengths,const int32_t *ends,
                 int groups,int d,const real_t *mat,const real_t *init,const real_t *bars,
                 real_t *out,real_t *gx,real_t *gm,int32_t *levels){
    const int bits=31,regimes=3;
    size_t dd=(size_t)d*d;
    real_t *powers=calloc((size_t)bits*regimes*dd,sizeof(real_t));
    real_t *gp=calloc((size_t)bits*regimes*dd,sizeof(real_t));
    real_t *grad=malloc(2*(size_t)d*sizeof(real_t));
    if(!powers||!gp||!grad){free(powers);free(gp);free(grad);return -1;}
    for(int s=0;s<regimes;++s){
        levels[s]=1;
        memcpy(powers+(size_t)s*bits*dd,mat+(size_t)s*dd,dd*sizeof(real_t));
    }
    int status=0,start=0;
    for(int group=0;group<groups;++group){
        if(ends[group]<=start){status=-2;break;}
        size_t count=0;
        for(int r=start;r<ends[group];++r){
            if(keys[r]<0||keys[r]>=regimes||lengths[r]<1){status=-2;break;}
            for(int n=lengths[r];n;n>>=1)count+=n&1;
        }
        if(status)break;
        real_t *state=malloc((count+1)*d*sizeof(real_t));
        int *tape=malloc(count*sizeof(int));
        if(!state||!tape){free(state);free(tape);status=-1;break;}
        memcpy(state,init,d*sizeof(real_t));
        size_t step=0;
        for(int r=start;r<ends[group];++r){
            int s=keys[r];
            for(int n=lengths[r],k=0;n;n>>=1,++k){
                size_t slot=(size_t)s*bits+k;
                if(k>=levels[s]){
                    square(powers+(slot-1)*dd,powers+slot*dd,d);
                    ++levels[s];
                }
                if(n&1){
                    vecmul(state+step*d,powers+slot*dd,state+(step+1)*d,d);
                    tape[step++]=(int)slot;
                }
            }
        }
        memcpy(out+(size_t)group*d,state+step*d,d*sizeof(real_t));
        real_t *current=grad,*next=grad+d;
        memcpy(current,bars+(size_t)group*d,d*sizeof(real_t));
        while(step>0){
            --step;
            size_t slot=tape[step];
            pull(state+step*d,powers+slot*dd,current,next,gp+slot*dd,d);
            real_t *tmp=current;current=next;next=tmp;
        }
        memcpy(gx+(size_t)group*d,current,d*sizeof(real_t));
        free(state);free(tape);start=ends[group];
    }
    if(!status){
        for(int s=0;s<regimes;++s){
            size_t base=(size_t)s*bits;
            for(int k=levels[s]-1;k>0;--k)
                square_pull(powers+(base+k-1)*dd,gp+(base+k)*dd,gp+(base+k-1)*dd,d);
            memcpy(gm+(size_t)s*dd,gp+base*dd,dd*sizeof(real_t));
        }
    }
    free(powers);free(gp);free(grad);return status;
}

int forward_batch(const int32_t *symbols,const int32_t *ends,int groups,int d,
                  const real_t *mat,const real_t *init,real_t *out){
    int last=0;
    for(int g=0;g<groups;++g){
        if(ends[g]<=last)return -2;
        int s=dense_forward(symbols+last,ends[g]-last,d,mat,init,out+(size_t)g*d);
        if(s)return s;
        last=ends[g];
    }
    return 0;
}

int shared_forward_batch(const int32_t *keys,const int32_t *lengths,const int32_t *ends,
                         int groups,int d,const real_t *mat,const real_t *init,real_t *out){
    const int bits=31;
    size_t dd=(size_t)d*d;
    real_t *p=malloc(3*(size_t)bits*dd*sizeof(real_t));
    real_t *buf=malloc(2*(size_t)d*sizeof(real_t));
    if(!p||!buf){free(p);free(buf);return -1;}
    int levels[]={1,1,1};
    for(int s=0;s<3;++s)memcpy(p+(size_t)s*bits*dd,mat+(size_t)s*dd,dd*sizeof(real_t));
    int last=0,status=0;
    for(int g=0;g<groups;++g){
        if(ends[g]<=last){status=-2;break;}
        real_t *x=buf,*y=buf+d;memcpy(x,init,d*sizeof(real_t));
        for(int r=last;r<ends[g];++r){
            int s=keys[r];
            if(s<0||s>=3||lengths[r]<1){status=-2;break;}
            for(int n=lengths[r],k=0;n;n>>=1,++k){
                size_t slot=(size_t)s*bits+k;
                if(k>=levels[s]){square(p+(slot-1)*dd,p+slot*dd,d);++levels[s];}
                if(n&1){vecmul(x,p+slot*dd,y,d);real_t *tmp=x;x=y;y=tmp;}
            }
        }
        if(status)break;
        memcpy(out+(size_t)g*d,x,d*sizeof(real_t));last=ends[g];
    }
    free(p);free(buf);return status;
}
