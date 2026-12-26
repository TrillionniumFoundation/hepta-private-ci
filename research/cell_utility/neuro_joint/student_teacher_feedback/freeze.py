"""Freeze the learning algorithm, scoring code and a fixed practice stream before seed release."""
from hashlib import sha256
import json
import platform

from . import train as t

FILES = ("PLAN.md","client.py","server.py","train.py","evaluate.py","freeze.py","test_sealed.py",
         "../student_fresh/live.py","../student_teacher_optional/graph.py","../student_teacher_optional/rules.py",
         "../student_teacher_optional/results.json","../student_teacher_posterior/population.py",
         "../student_teacher_posterior/certificate.py")


def build():
    demo = t.run(t.DEV,(8,32),1)
    return dict(files={k:sha256((t.HERE/k).read_bytes()).hexdigest() for k in FILES},
                n=t.STREAMS,steps=list(t.STEPS),fee=str(t.c.FEE),budget=t.c.CAP,
                candidates=[list(v) if isinstance(v,tuple) else v for v in t.c.POLICIES],
                rehearsal=t.c.z.p.g.root(demo),python=platform.python_version())


if __name__=="__main__":
    print(json.dumps(build(),sort_keys=True,indent=2,allow_nan=False))
