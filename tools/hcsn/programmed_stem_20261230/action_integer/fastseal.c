/* CPython-only producer adapter. Must be invoked by PyDLL with the GIL held. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>
#include "rows.h"

static Py_ssize_t count(PyObject *obj) {
    return PyList_CheckExact(obj) || PyTuple_CheckExact(obj)
           ? PySequence_Fast_GET_SIZE(obj) : -1;
}

PyObject *pack_checked(PyObject *records, uint32_t k) {
    const Py_ssize_t n=count(records);
    PyObject *out=NULL;
    if (n<=0 || n>65536 || k>=7) goto bad;
    out=PyBytes_FromStringAndSize(NULL,32+n*16);
    if (!out) return NULL;
    char *buf=PyBytes_AS_STRING(out);
    memcpy(buf,hashes[k],32);
    for (Py_ssize_t i=0;i<n;i++) {
        PyObject *row=PySequence_Fast_GET_ITEM(records,i);
        const int width=k==6?14:18;
        if (count(row)!=width) goto bad;
        uint32_t w[4]={k,tags[k],0,0};
        unsigned b=0;
        for (int j=0;j<width;j++) {
            PyObject *obj=PySequence_Fast_GET_ITEM(row,j);
            if (!PyLong_CheckExact(obj)) goto bad;
            long v=PyLong_AsLong(obj);
            if (v<0 || v>100) goto bad;
            if (k==6 && j==1) w[3]|=(uint32_t)v;
            else if (k==6 && j==2) w[3]|=(uint32_t)v<<7;
            else if (k==6 && j==10) {
                if (v>3) goto bad;
                w[3]|=(uint32_t)v<<14;
            } else if (k==6 && j==13) {
                if (v>92) goto bad;
                w[3]|=(uint32_t)v<<16;
            } else if (k!=6 && j==15) {
                if (v>63) goto bad;
                w[3]=(uint32_t)v;
            } else {
                if (v>1) goto bad;
                w[2]|=(uint32_t)v<<b++;
            }
        }
        memcpy(buf+32+16*i,w,16);
    }
    return out;
bad:
    Py_XDECREF(out);
    PyErr_SetString(PyExc_ValueError, "strict integer event required");
    return NULL;
}
