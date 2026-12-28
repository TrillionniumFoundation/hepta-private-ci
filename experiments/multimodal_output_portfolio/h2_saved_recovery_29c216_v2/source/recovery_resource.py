"""One read-only live admission, not a memory reservation or resource repair."""
from fractions import Fraction
from pathlib import Path
import os,time
import h2_saved_io as io
import recovery_contract as R


def proc(path,cap=65536):
    # procfs reports size zero; do not use regular-file identity helpers here.
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        out=b''
        while True:
            b=os.read(fd,min(4096,cap+1-len(out)))
            if not b:break
            out+=b;io.require(len(out)<=cap,'bounded explicit resource metadata')
        return out
    finally:os.close(fd)


def evaluate_saved(stage,memraw,psiraw,observed_unix_ns):
    mem={}
    for line in memraw.decode('ascii').splitlines():
        key,value=line.split(':',1);words=value.split()
        if words and words[-1]=='kB':mem[key]=int(words[0])*1024
    full=[x for x in psiraw.decode('ascii').splitlines() if x.startswith('full ')]
    io.require(len(full)==1,'one actual memory full-pressure row')
    values=dict(x.split('=',1) for x in full[0].split()[1:])
    avg10=Fraction(values['avg10']);avg60=Fraction(values['avg60'])
    minimum=R.RESOURCE[stage]['as_bytes']+R.RESOURCE_GATE['additional_available_bytes']
    report={'schema':'ndu.H2.recovery-live-resource.v2','stage':stage,'policy':R.RESOURCE_GATE,
        'observed_unix_ns':observed_unix_ns,'mem_available_bytes':mem['MemAvailable'],
        'mem_total_bytes':mem['MemTotal'],'swap_free_bytes':mem.get('SwapFree'),
        'shmem_bytes':mem.get('Shmem'),'required_available_bytes':minimum,
        'psi_full':values,'memory_reservation':False,'guarantees_completion':False,
        'passed':mem['MemAvailable']>=minimum and avg10<=Fraction(R.RESOURCE_GATE['full_psi_avg10_max'])
            and avg60<=Fraction(R.RESOURCE_GATE['full_psi_avg60_max'])}
    return report


def admit(stage,writer,checkpoint):
    checkpoint();memraw=proc('/proc/meminfo');psiraw=proc('/proc/pressure/memory')
    observed=time.time_ns()
    writer.raw('RESOURCE_MEMINFO.original.txt',memraw)
    writer.raw('RESOURCE_MEMORY_PSI.original.txt',psiraw)
    report=evaluate_saved(stage,memraw,psiraw,observed)
    writer.json('RESOURCE_ADMISSION.json',report)
    io.require(report['passed'],'current explicit live memory/pressure gate; no automatic retry or host modification')
    checkpoint();return report
