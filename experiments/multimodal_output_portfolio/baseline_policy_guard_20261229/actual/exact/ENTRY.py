import runpy,sys
sys.path.insert(0,sys.argv[1])
sys.argv=['baseline_policy_guard_v1.qualify_guard','--output',sys.argv[2]]
runpy.run_module('baseline_policy_guard_v1.qualify_guard',run_name='__main__')
