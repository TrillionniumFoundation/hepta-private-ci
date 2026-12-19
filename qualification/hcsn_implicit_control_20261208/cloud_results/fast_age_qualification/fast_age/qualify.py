import runpy,sys
sys.argv=['qualify_cloud.py','--device','cuda','--profile']
runpy.run_path('qualify_cloud.py',run_name='__main__')
