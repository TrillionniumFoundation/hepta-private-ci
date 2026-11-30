from pathlib import Path
import argparse,ctypes.util,shutil,sys,subprocess
p=argparse.ArgumentParser();p.add_argument('native_fft',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
compiler=next((c for c in ['c++','g++','clang++'] if shutil.which(c)),None);lib=ctypes.util.find_library('fftw3')
if not compiler or not lib:raise SystemExit('A C++17 compiler and FFTW3 are required.')
if sys.platform=='darwin':link='-lfftw3'
elif sys.platform.startswith('linux'):link='-Wl,-l:'+Path(lib).name
else:raise SystemExit('Use Linux or macOS.')
subprocess.run([compiler,'-std=c++17','-O3','-fPIC','-shared',str(Path(__file__).with_name('adjoint.cpp')),
                '-I',str(a.native_fft),link,'-o',str(a.out)],check=True)
