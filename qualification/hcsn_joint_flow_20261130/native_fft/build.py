"""Compile the CPU shared library against the installed FFTW3 runtime."""
import argparse,ctypes.util,os,shlex,shutil,subprocess,sys,sysconfig
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
lib=ctypes.util.find_library('fftw3')
if not lib:raise SystemExit("A double-precision FFTW3 runtime is required.")
choices=[os.environ.get("CXX"),sysconfig.get_config_var("CXX"),"c++","g++","clang++"]
compiler=next((cmd for choice in choices if choice for cmd in [shlex.split(choice)]
               if cmd and shutil.which(cmd[0])),None)
if not compiler:raise SystemExit("A C++17 compiler is required.")
if sys.platform=="darwin":link=["-lfftw3"]
elif sys.platform.startswith("linux"):link=["-Wl,-l:"+Path(lib).name]
else:raise SystemExit("The native reference currently supports Linux and macOS toolchains.")
args=compiler+["-std=c++17","-O3","-fPIC","-shared",str(Path(__file__).with_name("native.cpp"))]+link+["-o",str(a.out)]
subprocess.run(args,check=True)
print(a.out)
