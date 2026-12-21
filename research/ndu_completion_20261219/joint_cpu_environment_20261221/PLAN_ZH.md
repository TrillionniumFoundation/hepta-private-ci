# ROG 专属 CPU PyTorch 环境：执行前方案

当前仅审阅源码、AST 与官方元数据，没有创建 venv、下载 wheel、安装或训练。固定系统 CPython 3.14.4/Linux x86_64/GIL；实际任务目标为 `/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv`。

installer 157 行，lock 14 行；本方案与二者合计小于 200 行。新任务根目录必须不存在；碰到已有目录立即拒绝，不复用、清理或覆盖旧 venv。系统包、驱动、Rust gate、认证与其他任务目录均不修改。

## 固定安装输入

[PyTorch CPU 官方索引](https://download.pytorch.org/whl/cpu/torch/) 提供 `torch-2.14.0+cpu-cp314-cp314-manylinux_2_28_x86_64.whl`，SHA256 `f152f41dc5dc462afe0de780e451ebb47ea8b4451f8f919f9537aa8e2cbe1d7e`，196,260,719B；实际 URL 是索引指定的 download-r2.pytorch.org。CPU metadata SHA `6e6cbfdc8067a91fe9fa5068191574caef6d04c743da805707b849396a8834f6` 已匹配 PEP658 声明。
[NumPy 官方 PyPI 元数据](https://pypi.org/pypi/numpy/2.3.5/json) 提供 CPython3.14/manylinux x86_64 wheel，SHA256 `fffe29a1ef00883599d1dc2c51aa2e5d80afe49523c261a74933df395c15c520`，16,597,350B。
12 项固定版本：torch2.14.0+cpu、numpy2.3.5、pip25.3、filelock3.20.0、typing_extensions4.15.0、setuptools80.9.0、sympy1.14.0、networkx3.6.1、jinja2 3.1.6、fsspec2025.10.0、mpmath1.3.0、markupsafe3.0.3。
`WHEELS.json` 固定全部 URL、文件名、精确大小及 SHA256；总计225,161,770B。其余文件均取各项目官方 PyPI 声明的 files.pythonhosted.org wheel。已按 Python3.14.4/Linux/no extras 静态核对九条必需依赖边及全部 Requires-Python；不装 CUDA、torchvision、torchaudio 或任何 extras。

## 执行合同

先校验 installer/lock 的外部预期 SHA，再新建专属目录；逐文件 HTTPS 下载只允许上述官方域名和受检查的跳转，文件大小/SHA不符即停止。完整下载后用系统 `venv` 建立不含 system-site-packages 的新环境；若 venv/ensurepip 不存在，原样失败，不安装系统组件、不换解释器。
pip 仅从已校验 wheelhouse 离线安装：`--no-index --only-binary=:all: --require-hashes --no-compile --retries 0`，并保存完整 `--report`。不使用镜像或 extra-index；固定 pip25.3只进入新venv，venv初始 pip 来自系统随附 ensurepip。
随后执行 pip check、pip list 与仅模块导入的验证，要求 Torch/NumPy 版本准确、模块路径位于新 venv、全部12个版本匹配、Torch CUDA/HIP build均为空。没有张量计算、前向/反向传播或训练，也不把成功安装当作训练/性能通过。
内部总预算600秒；子命令超时时只向其尚未reap的专属进程组发送一次SIGKILL并等待最多5秒，超时与未闭合状态保留。HTTP单次等待≤30秒；正式h任务外层设660秒，不自动retry。外部强制中断仍以实际终态为准，不凭内层JSON宣告成功。
拟定h启动：host=rog，`/usr/bin/python3 -I -B <已固定install_cpu.py> --source-sha256 <固定值> --lock-sha256 <固定值>`，唯一idempotency key，timeout660、MemoryMax4GiB、CPUQuota200、请求nice10。只有root审阅/发布并明确授权后执行一次。

## 留存与来源

保留源码/lock副本、每wheel原件和download receipt、每命令实际stdout/stderr/退出/时长、pip report/check/list、模块路径验证、首末源码身份、RESULT和全evidence清单；首次失败停止，半成品不覆盖或自动重试。另保存h launch/terminal/read完整原件；不打印secret或环境变量。
原始官方HTML、12项目元数据、CPU METADATA及HEAD、静态闭包检查位于本方案原件目录。有关隔离和安装选项依据：[Python venv](https://docs.python.org/3.14/library/venv.html)、[pip固定哈希与wheel](https://pip.pypa.io/en/stable/topics/secure-installs/)。
