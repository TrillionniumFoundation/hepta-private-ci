"""Run the bound, archival diagnostic with a private local configuration."""
from pathlib import Path
import subprocess as sp,sys,argparse
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('arm',choices=['family','geometry','edit','second','packet','frontier','crossing','dual_check'])
 parser.add_argument('config',type=Path)
 opt=parser.parse_args()
 src=Path(__file__).resolve().parent
 body=(src/'pocket.py').read_text()+'\n'+(src/(opt.arm+'.py')).read_text()
 sp.run([sys.executable,'-B','-c',body],input=opt.config.read_bytes(),check=True)
if __name__=='__main__':main()
