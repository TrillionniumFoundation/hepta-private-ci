"""Require a visible memory controller and spare RAM before any large allocation (Linux only)."""
import os
import socket
import fcntl
import resource
from pathlib import Path


def free_budget(proc=Path('/proc'),fs=Path('/sys/fs/cgroup')):
    ram,=[int(x.split()[1])*1024 for x in (proc/'meminfo').read_text().splitlines()
          if x.startswith('MemAvailable:') and x.split()[2]=='kB']
    rooms=[]; groups=0
    rows=[x.split(':',2) for x in (proc/'self/cgroup').read_text().splitlines()]
    legacy=any('memory' in x[1].split(',') for x in rows)
    for number,names,member in rows:
        if not ('memory' in names.split(',') if legacy else number=='0' and not names):
            continue
        if not member.startswith('/') or '..' in Path(member).parts:
            raise ValueError('unresolved cgroup')
        base=fs/'memory' if legacy else fs
        path=base/member.lstrip('/')
        while True:
            used='memory.usage_in_bytes' if legacy else 'memory.current'
            flags=['memory.limit_in_bytes'] if legacy else ['memory.max','memory.high']
            if (path/used).exists() or (path/flags[0]).exists():
                current=int((path/used).read_text().strip())
                if current<0:
                    raise ValueError('negative usage')
                for flag in flags:
                    raw=(path/flag).read_text().strip()
                    if raw!='max':
                        rooms.append(max(0,int(raw)-current))
                groups+=1
            elif path!=base:
                raise ValueError('invisible ancestor')
            if path==base:
                break
            path=path.parent
    if not groups:
        raise ValueError('unavailable memory controller')
    return ram, min(rooms) if rooms else None,groups


def capacity(stage,allocation):
    reserve=1<<30
    need=allocation+reserve
    ram,room,groups=free_budget()
    limit=resource.getrlimit(resource.RLIMIT_AS)[0]
    if limit!=resource.RLIM_INFINITY and limit<need:
        raise RuntimeError('insufficient process address space')
    row=dict(stage=stage,host=ram,group=room,visible=groups,required=need)
    if min(ram,ram if room is None else room)<need:
        raise RuntimeError(('insufficient RAM',row))
    budgets.append(row)


def isolated(target,entries,f,assets):
    global budgets
    budgets=[]
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as lock:
        lock.bind(b'\x00hcsn-local-owner-wal-single-width-v1')
        record,=[v for v in entries if v['size']==target]
        capacity('before-build',2*WEIGHT_BYTES)
        return f(record,assets)
