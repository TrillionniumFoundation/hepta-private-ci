"""One fixed read-only check of the original successful composed C."""
from pathlib import Path

ROOT = Path('/home/qian-qi/work/ndu-actor72-c-success-readonly-29c21622-20261226-v1')
PROFILE = Path('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1/composed_recovery_consumer_v1')
C_OUTPUT = PROFILE / 'first_composed_consumer_q1'
C_JOB = '1a2b583302a-d253-38eca'
C_COMMIT = 'e3e707e0fbd0faead25a2484d099adc43a6e2995'
C_SOURCE = '8b6d01faf34bcc445998721fae66f702ef3f8ab842711d1160fc6d8cc0dfe2f6'
C_EXECUTOR = '027da339884f0232cdb021514b9045a880c7d69bffdb5b5ac76c5af9045b4487'
OUTER_ARCHIVE = {'bytes':27740004,'sha256':'831ea38a301fa6eec6462af64c671f8b0ec696108b685803b841d81360a442ff'}
SCIENCE_ARCHIVE = {'bytes':13505500,'sha256':'532cffddad3b5f5ec47afbad7315bf3a5e7ab399eee7248cfa56638851c3eede'}
READONLY_RESULT = {'bytes':6327,'sha256':'2d305a7fb6673d13d0a72a63030c59bec800d41020fd881083d6a1a221f403cd'}
SCHEMA = 'ndu.actor72.independent-C-readonly.result.v1'
LIMITS = {'work_seconds':180,'normal_seconds':240,'memory_bytes':2<<30,'file_cap':128<<20,'archive_cap':128<<20,'free_bytes':384<<20}
OPERATIONS = {'fixed_event_log':20,'actor72_actor':5,'actor72_moment_log':1,'actor72_path_ce':1,
              'actor72_context_ce':1,'actor72_path_mass':1,'actor72_floor_pullback':5,'actor72_merge_parameter_bars':1}
PATHS = ((),) + tuple(((a,s),) for a in (1,2) for s in (-1,1)) + tuple(
    ((a,s),(b,t)) for a in (1,2) for s in (-1,1) for b in (1,2) for t in (-1,1))
ACTIVE = tuple(p for p in PATHS if len(p)<2)
