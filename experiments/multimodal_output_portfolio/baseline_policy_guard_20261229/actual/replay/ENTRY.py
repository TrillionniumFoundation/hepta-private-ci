import runpy,sys
sys.path.insert(0,sys.argv[1])
sys.argv=['baseline_policy_guard_v1.replay','--stage5-root',sys.argv[2],'--stage5-freeze',sys.argv[3],'--input-manifest',sys.argv[4],'--output',sys.argv[5]]
runpy.run_module('baseline_policy_guard_v1.replay',run_name='__main__')
