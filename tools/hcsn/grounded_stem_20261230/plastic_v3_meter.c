/* Recovery implementation. A new measurement, never a reconstruction of old samples.
 * Short-lived CPython process only. Aggregate allocator requests, never raw addresses.
 */
#define PY_SSIZE_T_CLEAN
#define NPY_NO_DEPRECATED_API NPY_1_21_API_VERSION
#define NPY_TARGET_VERSION NPY_1_22_API_VERSION
#include <Python.h>
#include <numpy/arrayobject.h>
#include <stdint.h>
#include <pthread.h>
#include <string.h>
#define CAP (1u << 18)
typedef struct { uintptr_t tag; size_t bytes; unsigned family; } Slot;
typedef struct { unsigned long long live, high, total, n; } Counter;
static Slot records[CAP];
static Counter counts[3]; /* 0 Python, 1 ndarray, 2 aggregate */
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_t owner;
static int active, installed, invalid;
static _Thread_local int nested;
static PyMemAllocatorEx old[3];
static PyDataMem_Handler ndarray, *base;
static PyObject *prior_capsule;

static void add(unsigned i, size_t n) {
    Counter *c=&counts[i];
    c->n++; c->live+=n; c->total+=n;
    if(c->live>c->high)c->high=c->live;
}

/* tag=0 is empty, 1 is a tombstone. Only slots live within this window matter. */
static size_t locate(uintptr_t key, int inserting) {
    size_t k=((key>>3)*2654435761u)&(CAP-1), spare=CAP;
    for(size_t attempts=0;attempts<CAP;attempts++,k=(k+1)&(CAP-1)){
        if(records[k].tag==key)return k;
        if(records[k].tag==1 && spare==CAP)spare=k;
        if(!records[k].tag)return inserting && spare!=CAP?spare:k;
    }
    return spare;
}
static void update(uintptr_t before,void *after,size_t n,unsigned kind){
    pthread_mutex_lock(&lock);
    if(active && !invalid){
        if(!pthread_equal(owner,pthread_self()))invalid=1;
        if(before){
            size_t k=locate(before,0);
            if(k<CAP && records[k].tag==before) {
                Slot *s=&records[k];
                counts[s->family].live-=s->bytes;
                counts[2].live-=s->bytes;
                s->tag=1;
            }
        }
        if(after){
            uintptr_t key=(uintptr_t)after;
            size_t k=locate(key,1);
            if(key<2 || k==CAP || records[k].tag>1) invalid=1;
            else{
                records[k]=(Slot){key,n,kind};
                add(kind,n);add(2,n);
            }
        }
    }
    pthread_mutex_unlock(&lock);
}
static void *alloc_py(void *ctx,size_t n){
    PyMemAllocatorEx *a=ctx;
    int top=!nested++;
    void *out=a->malloc(a->ctx,n);
    if(top && out)update(0,out,n,0);
    --nested; return out;
}
static void *zero_py(void *ctx,size_t n,size_t z){
    PyMemAllocatorEx *a=ctx;
    int top=!nested++;
    void *out=a->calloc(a->ctx,n,z);
    if(top && out)update(0,out,n*z,0);
    --nested;return out;
}
static void *resize_py(void *ctx,void *p,size_t n){
    PyMemAllocatorEx *a=ctx;
    uintptr_t before=(uintptr_t)p;
    int top=!nested++;
    void *out=a->realloc(a->ctx,p,n);
    if(top && out)update(before,out,n,0);
    --nested;return out;
}
static void free_py(void *ctx,void *p){
    PyMemAllocatorEx *a=ctx;
    int top=!nested++;
    if(top && p)update((uintptr_t)p,NULL,0,0);
    a->free(a->ctx,p);--nested;
}
static void *alloc_np(void *ctx,size_t n){
    (void)ctx;
    int top=!nested++;
    void *out=base->allocator.malloc(base->allocator.ctx,n);
    if(top && out)update(0,out,n,1);
    --nested;return out;
}
static void *zero_np(void *ctx,size_t n,size_t z){
    (void)ctx;
    int top=!nested++;
    void *out=base->allocator.calloc(base->allocator.ctx,n,z);
    if(top && out)update(0,out,n*z,1);
    --nested;return out;
}
static void *resize_np(void *ctx,void *p,size_t n){
    (void)ctx;
    uintptr_t before=(uintptr_t)p;
    int top=!nested++;
    void *out=base->allocator.realloc(base->allocator.ctx,p,n);
    if(top && out)update(before,out,n,1);
    --nested;return out;
}
static void free_np(void *ctx,void *p,size_t n){
    (void)ctx;
    int top=!nested++;
    if(top && p)update((uintptr_t)p,NULL,0,1);
    base->allocator.free(base->allocator.ctx,p,n);--nested;
}

static PyObject *fail(const char *s){
    PyErr_SetString(PyExc_RuntimeError,s);return NULL;
}
static PyObject *install(PyObject *self,PyObject *args){
    if(installed)return fail("already installed");
    prior_capsule=PyDataMem_GetHandler();
    if(!prior_capsule)return NULL;
    base=PyCapsule_GetPointer(prior_capsule,"mem_handler");
    if(!base)return NULL;
    if(base->version!=1)return fail("NumPy handler ABI");
    strcpy(ndarray.name,"hepta-recovery-v3"); ndarray.version=1;
    ndarray.allocator=(PyDataMemAllocator){NULL,alloc_np,zero_np,resize_np,free_np};
    PyObject *newcap=PyCapsule_New(&ndarray,"mem_handler",NULL);
    if(!newcap)return NULL;
    PyObject *last=PyDataMem_SetHandler(newcap);
    Py_DECREF(newcap);
    if(!last)return NULL;
    Py_DECREF(last);
    PyMemAllocatorDomain domains[]={PYMEM_DOMAIN_RAW,PYMEM_DOMAIN_MEM,PYMEM_DOMAIN_OBJ};
    for(int i=0;i<3;i++){
        PyMem_GetAllocator(domains[i],&old[i]);
        PyMemAllocatorEx a={&old[i],alloc_py,zero_py,resize_py,free_py};
        PyMem_SetAllocator(domains[i],&a);
    }
    installed=1;
    Py_RETURN_NONE;
}
static PyObject *begin(PyObject *self,PyObject *args){
    if(!installed||active)return fail("bad meter start");
    pthread_mutex_lock(&lock);
    memset(records,0,sizeof(records));memset(counts,0,sizeof(counts));
    owner=pthread_self(); invalid=0;active=1;
    pthread_mutex_unlock(&lock);
    Py_RETURN_NONE;
}
static PyObject *end(PyObject *self,PyObject *args){
    if(!active)return fail("no active window");
    pthread_mutex_lock(&lock);active=0;pthread_mutex_unlock(&lock);
    if(invalid || !counts[2].n)return fail("invalid or empty allocation measurement");
    return Py_BuildValue("{s:K,s:K,s:K,s:K,s:K,s:K,s:K}",
      "live",counts[2].live,"peak",counts[2].high,"requested",counts[2].total,
      "python_peak",counts[0].high,"numpy_peak",counts[1].high,
      "python_allocations",counts[0].n,"numpy_allocations",counts[1].n);
}
static PyMethodDef methods[]={
    {"install",install,METH_NOARGS,NULL},{"begin",begin,METH_NOARGS,NULL},
    {"end",end,METH_NOARGS,NULL},{NULL,NULL,0,NULL}};
static struct PyModuleDef module={
    PyModuleDef_HEAD_INIT,"_plastic_v3_meter",NULL,-1,methods};
PyMODINIT_FUNC PyInit__plastic_v3_meter(void){
    import_array();
    return PyModule_Create(&module);
}
