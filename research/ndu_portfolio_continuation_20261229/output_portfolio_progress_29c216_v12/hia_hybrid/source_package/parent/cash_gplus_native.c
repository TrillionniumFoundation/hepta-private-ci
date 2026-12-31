/* Finite cash-invariant G+ on a strict full-support domain.
 * Ordinary binary64 interval arithmetic; no production dispatch.
 */
#include <errno.h>
#include <fenv.h>
#include <float.h>
#include <inttypes.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

typedef struct { double lo, hi; unsigned id; } Iv;
typedef struct { uint32_t count; double lo, hi; } Atom;
static const char *case_id = "";
static unsigned sequence = 0;
static unsigned total_nodes = 0;

static uint64_t word(double x) {
    uint64_t u;
    memcpy(&u, &x, sizeof u);
    return u;
}
static double value(uint64_t u) {
    double x;
    memcpy(&x, &u, sizeof x);
    return x;
}
static void fail(const char *why) {
    fprintf(stderr, "native cash failure: %s\n", why);
    exit(2);
}
static Iv emit(const char *op, unsigned a, unsigned b, double lo, double hi) {
    if (!isfinite(lo) || !isfinite(hi) || lo > hi) fail("invalid interval");
    if (++sequence > 10000 || ++total_nodes > 200000) fail("node cap");
    Iv r = {lo, hi, sequence};
    printf("{\"kind\":\"node\",\"case\":\"%s\",\"id\":%u,\"op\":\"%s\","
           "\"a\":%u,\"b\":%u,\"lo\":\"%016" PRIx64 "\",\"hi\":\"%016" PRIx64 "\"}\n",
           case_id, r.id, op, a, b, word(lo), word(hi));
    return r;
}
static Iv literal(double lo, double hi) { return emit("literal",0,0,lo,hi); }
static Iv point(double x) { return literal(x,x); }
static Iv add(Iv a, Iv b) {
    return emit("add",a.id,b.id,nextafter(a.lo+b.lo,-INFINITY),
                nextafter(a.hi+b.hi,INFINITY));
}
static Iv sub(Iv a, Iv b) {
    return emit("sub",a.id,b.id,nextafter(a.lo-b.hi,-INFINITY),
                nextafter(a.hi-b.lo,INFINITY));
}
static Iv mul(Iv a, Iv b) {
    double x[4] = {a.lo*b.lo,a.lo*b.hi,a.hi*b.lo,a.hi*b.hi};
    double lo=x[0],hi=x[0];
    for (int k=1;k<4;k++) { lo=fmin(lo,x[k]);hi=fmax(hi,x[k]); }
    return emit("mul",a.id,b.id,nextafter(lo,-INFINITY),nextafter(hi,INFINITY));
}
static Iv divide(Iv a, Iv b) {
    if (b.lo<=0.0) fail("nonpositive denominator");
    double x[4] = {a.lo/b.lo,a.lo/b.hi,a.hi/b.lo,a.hi/b.hi};
    double lo=x[0],hi=x[0];
    for (int k=1;k<4;k++) { lo=fmin(lo,x[k]);hi=fmax(hi,x[k]); }
    return emit("div",a.id,b.id,nextafter(lo,-INFINITY),nextafter(hi,INFINITY));
}
static Iv square(Iv a) {
    double x=a.lo*a.lo,y=a.hi*a.hi;
    double lo=(a.lo<=0.0 && a.hi>=0.0)?0.0:fmax(0.0,nextafter(fmin(x,y),-INFINITY));
    return emit("square",a.id,0,lo,nextafter(fmax(x,y),INFINITY));
}
static Iv root(Iv a) {
    if (a.lo<0.0) fail("negative root domain");
    return emit("sqrt",a.id,0,fmax(0.0,nextafter(sqrt(a.lo),-INFINITY)),
                nextafter(sqrt(a.hi),INFINITY));
}
static Iv intersect(Iv a, Iv b) {
    return emit("intersect",a.id,b.id,fmax(a.lo,b.lo),fmin(a.hi,b.hi));
}

static Iv endpoint(const Atom *atoms, unsigned n, uint64_t total,
                   double h, double beta, int high) {
    double minimum=INFINITY,maximum=-INFINITY;
    Iv mean=point(0.0),den_count=point((double)total);
    for (unsigned i=0;i<n;i++) {
        if (!atoms[i].count) continue;
        double x=high?atoms[i].hi:atoms[i].lo;
        minimum=fmin(minimum,x);maximum=fmax(maximum,x);
        Iv p=divide(point((double)atoms[i].count),den_count);
        mean=add(mean,mul(p,point(x)));
    }
    mean=intersect(mean,literal(minimum,maximum));
    Iv variance=point(0.0);
    for (unsigned i=0;i<n;i++) {
        if (!atoms[i].count) continue;
        double x=high?atoms[i].hi:atoms[i].lo;
        Iv p=divide(point((double)atoms[i].count),den_count);
        variance=add(variance,mul(p,square(sub(point(x),mean))));
    }
    Iv spread=sub(point(maximum),point(minimum));
    Iv variance_cap=mul(square(spread),point(0.25));
    variance=intersect(variance,literal(0.0,variance_cap.hi));
    Iv radicand=add(point(1.0),divide(variance,point(h)));
    Iv denominator=add(root(radicand),point(1.0));
    Iv penalty=divide(mul(point(beta),variance),denominator);
    Iv raw=sub(mean,penalty);
    Iv result=intersect(raw,literal(minimum,maximum));
    printf("{\"kind\":\"endpoint\",\"case\":\"%s\",\"side\":\"%s\","
           "\"mean\":%u,\"variance\":%u,\"radicand\":%u,"
           "\"denominator\":%u,\"penalty\":%u,\"raw\":%u,\"value\":%u}\n",
           case_id,high?"upper":"lower",mean.id,variance.id,radicand.id,
           denominator.id,penalty.id,raw.id,result.id);
    return result;
}
static int token(FILE *f, char out[65]) {
    if (fscanf(f,"%64s",out)!=1) return 0;
    for (const unsigned char *p=(const unsigned char *)out;*p;p++)
        if (*p<33 || *p>126) fail("non-ASCII token");
    return 1;
}
static void need_token(FILE *f,char out[65]) {
    if (!token(f,out)) fail("unexpected EOF");
}
static uint64_t decimal(FILE *f) {
    char s[65];need_token(f,s);
    size_t n=strlen(s);
    if (!n || n>10 || (n>1 && s[0]=='0')) fail("canonical decimal");
    for (size_t i=0;i<n;i++) if(s[i]<'0'||s[i]>'9')fail("decimal digit");
    errno=0;
    uint64_t u=strtoull(s,NULL,10);
    if(errno || u>UINT32_MAX)fail("decimal range");
    return u;
}
static double binary(FILE *f) {
    char s[65];need_token(f,s);
    if(strlen(s)!=16)fail("binary64 word length");
    for(unsigned i=0;i<16;i++)
        if(!((s[i]>='0'&&s[i]<='9')||(s[i]>='a'&&s[i]<='f')))fail("binary64 hex");
    errno=0;
    uint64_t u=strtoull(s,NULL,16);
    if(errno)fail("binary64 parse");
    return value(u);
}
static void rejected(const char *code) {
    printf("{\"kind\":\"reject\",\"case\":\"%s\",\"code\":\"%s\"}\n",case_id,code);
}
static const char *admit(const Atom *a,unsigned n,double h,double beta,
                         double lower,double upper,double fee_lo,double fee_hi,
                         uint64_t *total,double *width,double *product,double *margin) {
    double p[6]={h,beta,lower,upper,fee_lo,fee_hi};
    for(unsigned i=0;i<6;i++)if(!isfinite(p[i]))return "NONFINITE";
    if(n<1 || n>16)return "ATOM_COUNT";
    if(h<0x1p-20 || h>0x1p20 || beta<0.0 || beta>4.0)return "RISK_DOMAIN";
    if(lower>=upper || lower<-4.0 || upper>4.0)return "VALUE_DOMAIN";
    if(fee_lo<0.0 || fee_lo>fee_hi || fee_hi>4.0)return "FEE_DOMAIN";
    *total=0;
    for(unsigned i=0;i<n;i++) {
        if(!isfinite(a[i].lo)||!isfinite(a[i].hi))return "NONFINITE";
        if(a[i].lo>a[i].hi || a[i].lo<lower || a[i].hi>upper)return "ATOM_DOMAIN";
        *total+=a[i].count;
    }
    if(*total==0 || *total>1000000000ULL)return "COUNT_MASS";
    *width=nextafter(upper-lower,INFINITY);
    *product=nextafter(beta * *width,INFINITY);
    *margin=nextafter(1.0-*product,-INFINITY);
    if(!isfinite(*product)||*margin<=0.0)return "FULL_SUPPORT_UNPROVEN";
    return NULL;
}
int main(int argc,char **argv) {
    if(argc!=2)fail("one input path required");
    if(sizeof(double)!=8 || DBL_MANT_DIG!=53 || DBL_MAX_EXP!=1024 ||
       FLT_EVAL_METHOD!=0 || fesetround(FE_TONEAREST)!=0 ||
       fegetround()!=FE_TONEAREST || nextafter(0.0,1.0)!=0x0.0000000000001p-1022)
        fail("binary64 environment");
    FILE *f=fopen(argv[1],"rb");if(!f)fail("open input");
    struct stat st;
    if(fstat(fileno(f),&st)!=0 || !S_ISREG(st.st_mode) || st.st_size<1 || st.st_size>65536)
        fail("bounded regular input");
    char s[65];need_token(f,s);if(strcmp(s,"HEPTA_CASH_GPLUS_V1"))fail("input schema");
    unsigned cases=(unsigned)decimal(f);if(cases<1||cases>128)fail("case cap");
    printf("{\"kind\":\"begin\",\"schema\":\"hepta.native-cash-gplus.trace.v1\","
           "\"cases\":%u,\"mantissa_bits\":%d,\"evaluation_method\":%d}\n",
           cases,DBL_MANT_DIG,FLT_EVAL_METHOD);
    for(unsigned k=0;k<cases;k++) {
        need_token(f,s);if(strcmp(s,"CASE"))fail("case marker");
        char id[65];need_token(f,id);
        if(strlen(id)>32)fail("case id length");
        for(const char *p=id;*p;p++)
            if(!((*p>='a'&&*p<='z')||(*p>='A'&&*p<='Z')||
                 (*p>='0'&&*p<='9')||*p=='_'||*p=='-'))fail("case id");
        case_id=id;sequence=0;
        unsigned n=(unsigned)decimal(f);if(n>32)fail("wire atom cap");
        double h=binary(f),beta=binary(f),lower=binary(f),upper=binary(f);
        double fee_lo=binary(f),fee_hi=binary(f);
        Atom atoms[32];
        for(unsigned i=0;i<n;i++) {
            need_token(f,s);if(strcmp(s,"ATOM"))fail("atom marker");
            atoms[i].count=(uint32_t)decimal(f);
            atoms[i].lo=binary(f);atoms[i].hi=binary(f);
        }
        printf("{\"kind\":\"case\",\"case\":\"%s\",\"atoms\":%u}\n",case_id,n);
        uint64_t total=0;double width=0,product=0,margin=0;
        const char *error=admit(atoms,n,h,beta,lower,upper,fee_lo,fee_hi,
                               &total,&width,&product,&margin);
        if(error){rejected(error);continue;}
        printf("{\"kind\":\"guard\",\"case\":\"%s\",\"total\":%" PRIu64 ","
               "\"width_upper\":\"%016" PRIx64 "\",\"product_upper\":\"%016" PRIx64 "\","
               "\"margin_lower\":\"%016" PRIx64 "\"}\n",
               case_id,total,word(width),word(product),word(margin));
        Iv left=endpoint(atoms,n,total,h,beta,0);
        Iv right=endpoint(atoms,n,total,h,beta,1);
        Iv result=sub(literal(left.lo,right.hi),literal(fee_lo,fee_hi));
        printf("{\"kind\":\"result\",\"case\":\"%s\",\"lower_endpoint\":%u,"
               "\"upper_endpoint\":%u,\"value\":%u,\"nodes\":%u,"
               "\"lo\":\"%016" PRIx64 "\",\"hi\":\"%016" PRIx64 "\"}\n",
               case_id,left.id,right.id,result.id,sequence,word(result.lo),word(result.hi));
    }
    if(token(f,s))fail("trailing input");
    if(ferror(f)||fclose(f)!=0)fail("input EOF");
    printf("{\"kind\":\"complete\",\"cases\":%u,\"nodes\":%u}\n",cases,total_nodes);
    if(fflush(stdout)!=0||ferror(stdout))fail("output flush");
    return 0;
}
