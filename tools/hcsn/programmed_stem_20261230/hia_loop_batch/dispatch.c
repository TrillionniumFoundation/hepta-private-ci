/* Host-side checked tape driver. All data-path operators are supplied HIA scalars.
 * No input is treated as a native address. Only fixed row and scan offsets index arrays.
 */
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef uint64_t word;
typedef word (*gate_fn)(word,word);
typedef word (*mass_fn)(word,word,word);
enum { L=1024, K=1025, MAX_HITS=L*K, MAX_ROWS=64 };
#define Q (UINT64_C(1)<<24)
#define S (UINT64_C(1)<<48)
#define TICKS (UINT64_C(2)*L+MAX_HITS)
#define TRACE_WORDS (UINT64_C(1)<<24)

enum status { OK=0, ABI=1, SIZE=2, CLOCK=3, STATE=4, CONTROL=5, RANGE=6,
              BUDGET=7, OUTPUT=8 };

struct kernel {
    gate_fn gate;
    mass_fn mass;
    word gates, masses, left;
    int error;
};

static inline word g(struct kernel *k, word x, word y) {
    if (k->error) return 0;
    if (x>S || y>S) { k->error=RANGE; return 0; }
    if (!k->left) { k->error=BUDGET; return 0; }
    --k->left;
    ++k->gates;
    word z=k->gate(x,y);
    if (z>S) k->error=OUTPUT;
    return z;
}

static inline word m(struct kernel *k, word x, word y, word acc) {
    /* Fixed observation bit 1. Use only Native.mass(x,y,1,acc)'s actual call. */
    if (k->error) return 0;
    if (x>Q || y>Q || acc>S) { k->error=RANGE; return 0; }
    if (!k->left) { k->error=BUDGET; return 0; }
    --k->left;
    ++k->masses;
    word z=k->mass(x,y,acc);
    if (z>S) k->error=OUTPUT;
    return z;
}

static inline word eq(struct kernel *k, word j, word x) {
    word high=g(k,j,x);
    word one=g(k,1,high);
    word low=g(k,x,j);
    return g(k,one,low);
}

static inline word mux(struct kernel *k, word bit, word keep, word proposed, word old) {
    word retained=m(k,keep,old,0);
    return m(k,bit,proposed,retained);
}

/* A descriptor contains n, m, first tick, number of ticks, initialized prefix.
 * Inputs/state are additionally generated and owned by the trusted Python driver.
 */
static int initial(const word *s, word n, word edges, word tick, word ready) {
    word z=n+1;
    if (ready>n || ready>tick) return CLOCK;
    if (tick<n+edges) {
        if (tick-ready>edges) return CLOCK;
    } else if (ready!=n) return CLOCK;
    if (s[0]!=1 || s[z]!=0 || s[2*z]!=0) return STATE;
    for (word j=1; j<=n; ++j) {
        if (j>ready) {
            if (s[j] || s[z+j] || s[2*z+j]) return STATE;
        } else {
            if (!s[j] || s[j]>1+(8*K-1)*j || s[z+j]>=j || s[2*z+j]>edges) return STATE;
        }
    }
    word cursor=s[3*z], pulse=s[3*z+1];
    if (cursor>n || pulse>edges) return STATE;
    if (tick<=n+edges) {
        if (cursor!=n || pulse!=0) return STATE;
    } else if (cursor>2*n+edges-tick) return STATE;
    return OK;
}

static int schedule(const word *t, word n, word edges, word first, word len, word ready) {
    for (word v=0; v<len; ++v,t+=6) {
        word a=t[0],b=t[1],w=t[2],hit=t[3],tag=t[4],rev=t[5];
        if (first+v>=n+edges) {
            if (rev!=1 || a || b || w || hit || tag || ready!=n) return CONTROL;
        } else {
            if (rev!=0 || a>=b || b>n) return CONTROL;
            if (hit==0) {
                if (a!=ready || b!=ready+1 || w || tag) return CONTROL;
                ++ready;
            } else if (hit!=1 || b!=ready || w<10 || w>16 || tag<1 || tag>edges)
                return CONTROL;
            if (first+v+1<ready || first+v+1-ready>edges) return CONTROL;
        }
    }
    if (first+len>=n+edges && ready!=n) return CONTROL;
    return OK;
}

static void stream(struct kernel *k, word n, word len, const word *t, word *s,
                   word *pulses, word *trace) {
    const word z=n+1;
    word *d=s, *a=s+z, *id=s+2*z, *cursor=s+3*z, *pulse=cursor+1;
    word dst[K];
    for (word v=0; v<len; ++v,t+=6) {
        word x=t[0], b=t[1], w=t[2], hit=t[3], tag=t[4], rev=t[5];
        word target=m(k,*cursor,rev,b);
        word src=0, old=0, pointer=0, emitted=0;
        for (word j=0; j<z; ++j) {
            word read=eq(k,j,x);
            dst[j]=eq(k,j,target);
            src=m(k,read,d[j],src);
            old=m(k,dst[j],d[j],old);
            pointer=m(k,dst[j],a[j],pointer);
            emitted=m(k,dst[j],id[j],emitted);
        }
        word plus=m(k,K,w,src);
        plus=m(k,K,b,plus);
        word minus=m(k,8*K+1,hit,K);
        minus=m(k,K,x,minus);
        word offer=g(k,plus,minus);
        word delta=g(k,offer,old);
        word rest=g(k,delta,1);
        word better=g(k,delta,rest);
        for (word j=0; j<z; ++j) {
            word update=m(k,dst[j],better,0);
            word keep=g(k,1,update);
            d[j]=mux(k,update,keep,offer,d[j]);
            a[j]=mux(k,update,keep,x,a[j]);
            id[j]=mux(k,update,keep,tag,id[j]);
        }
        word keep_cursor=g(k,1,rev);
        *cursor=mux(k,rev,keep_cursor,pointer,*cursor);
        *pulse=m(k,rev,emitted,0);
        if (k->error) return;
        pulses[v]=*pulse;
        if (trace) {
            memcpy(trace,s,(3*z+2)*sizeof(word));
            trace+=3*z+2;
        }
    }
}

int hia_batch(gate_fn gate, mass_fn mass, word rows, const word *desc,
              word total, const word *events, word words, word *state,
              word trace_words, word *trace, word *pulses, word budget, word *counts) {
    if (!gate || !mass || !desc || !events || !state || !trace || !pulses || !counts)
        return ABI;
    counts[0]=counts[1]=0;
    if (!rows || rows>MAX_ROWS || total>TICKS || words>MAX_ROWS*(3*K+2) ||
        trace_words>TRACE_WORDS) return SIZE;
    word p=0,s=0,h=0;
    for (word r=0; r<rows; ++r) {
        const word *d=desc+5*r;
        word n=d[0], edges=d[1], first=d[2], len=d[3], ready=d[4];
        if (n>L || edges>MAX_HITS || (!n && edges)) return SIZE;
        if (first>2*n+edges || len>2*n+edges-first) return CLOCK;
        word dim=3*(n+1)+2;
        if (dim>words-s || len>total-p) return SIZE;
        int status=initial(state+s,n,edges,first,ready);
        if (status) return status;
        status=schedule(events+6*p,n,edges,first,len,ready);
        if (status) return status;
        s+=dim; p+=len; h+=len*dim;
    }
    if (s!=words || p!=total || (trace_words && trace_words!=h)) return SIZE;
    struct kernel k={gate,mass,0,0,budget,OK};
    p=s=h=0;
    for (word r=0; r<rows; ++r) {
        word n=desc[5*r],len=desc[5*r+3],dim=3*(n+1)+2;
        stream(&k,n,len,events+6*p,state+s,pulses+p,trace_words ? trace+h : NULL);
        if (k.error) break;
        p+=len; s+=dim; h+=len*dim;
    }
    counts[0]=k.gates;
    counts[1]=k.masses;
    return k.error;
}

/* Numerical scope tests use the very same wrappers as every event in the batch. */
int hia_probe(gate_fn gate,mass_fn mass,word kind,word x,word y,word a,word *out) {
    if (!gate || !mass || !out || kind>1) return ABI;
    struct kernel k={gate,mass,0,0,1,OK};
    out[0]=kind ? m(&k,x,y,a) : g(&k,x,y);
    out[1]=k.gates+k.masses;
    return k.error;
}
