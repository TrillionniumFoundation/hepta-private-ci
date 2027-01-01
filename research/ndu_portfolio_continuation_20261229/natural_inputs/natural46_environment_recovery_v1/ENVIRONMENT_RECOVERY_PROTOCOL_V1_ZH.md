# Natural46 隔离依赖恢复合同 V1

## 当前结论

本包是供 ROOT 审阅的候选合同。尚未运行安装器、创建新 ROG 环境或下载 wheel；Natural46 科学调用仍为 0。原 46 个科学文件、两个固定输入、2 次 fit、526 个计划特征批、每 fit 128 次更新上限及 540/600 秒科学合同均不变。

恢复成功后仍须按真实解释器、原输入和完整源另冻科学 RUN，取得新的独立 AUTH。旧科学 key 保持撤销，旧 metadata UNKNOWN 原样保留。

## 已有实际证据

唯一新 ROG 预检 job 为 `1a2cf2f16f7-13a23-63d9`，权威 failed/1，stdout 71,262 B 完整持久，stderr0。handoff blob：`dcf40e0c9945be181aac4c07a85725c1299625f2`；stdout：`551064e17b955273bb061369b56c5a727f303a0d`。

前后 65 个源、ZIP/书/private binding/负 AUTH 均 exact。14 环境文件中4个仍匹配，10个缺失，均属于原三个 UV archive 目录。依赖 import 子进程没有提交。旧版本成功记录不能充当当前可导入证明。

当次 free=30,120,226,816 B 是时点观察，不是空间保留；新恢复须 fresh 核身份和容量。完整 H 敏感控制原件已存 Library，公开记录不含 nonce。

## 新环境

新根固定为 `/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3`。子目录为 venv、wheelhouse、metadata、logs、receipts、tmp、locks。父链和 owner UID1000须验证；目标须不存在，无符号链接，mkdir0700及文件排他创建。失败 partial 保留，不复用为 fresh 根。

原解释器 `/usr/bin/python3.12` 为8,020,928 B，SHA256 `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`，Python3.12.3/Linux x86_64；另核实际 glibc 支持 manylinux_2_28。

使用该解释器的 venv --copies 和现有 ensurepip，记录 bundled pip 身份/版本，不联网升级 pip，不启用 system-site-packages。若 ensurepip缺失或必需参数不支持，留首错停止；无 apt、sudo、get-pip 或共享环境修改。新环境不复用旧外部 .pth。

## 固定12件依赖

| 分发名 | 固定版本 | 来源范围 |
| --- | --- | --- |
| numpy | 2.3.5 | 原科学依赖 |
| scipy | 1.17.0 | 原科学依赖 |
| torch | 2.9.1+cpu | 原冻结生产器依赖 |
| filelock | 3.20.0 | Torch必需依赖 |
| typing-extensions | 4.15.0 | Torch必需依赖 |
| setuptools | 80.9.0 | Torch在Python3.12的必需依赖 |
| sympy | 1.14.0 | Torch必需依赖 |
| networkx | 3.6.1 | Torch必需依赖 |
| jinja2 | 3.1.6 | Torch必需依赖 |
| fsspec | 2025.12.0 | Torch必需依赖 |
| mpmath | 1.3.0 | SymPy必需依赖 |
| markupsafe | 3.0.3 | Jinja必需依赖 |

九个辅助版本是新环境候选，不宣称等于遗失缓存中的辅助版本。PACKAGE_CANDIDATES固定12个wheel名称、官方来源和11个已核PyPI SHA256。Torch官方CPU index已列出精确cp312/x86_64文件，官方SHA和精确大小尚未取得，保留null，不能用第三方lock填入。

后续获准metadata阶段必须取得唯一精确官方CPU anchor和SHA后，才可下载Torch wheel；其它11件须与既定SHA一致。只用pypi.org/files.pythonhosted.org及download.pytorch.org/download-r2.pytorch.org。

已知三个extracted cache的必要文件确实缺失；不重造旧目录或假称同一缓存。若已有exact wheel并经官方hash核验可优先复用；目前没有这样的已验证身份，不全盘搜索。默认在新目录保留官方wheels。

源依赖关系来自对应版本上游setup.py/pyproject。安装前还须核所选wheel实际METADATA/WHEEL、Requires-Python、platform tag和所有active Requires-Dist，extras为空。任何未列必需分发、CUDA依赖或版本冲突均停止，不自动扩展。

## 下载与安装门

下载只限12个固定wheel；单件256MiB、总512MiB。metadata单响应2MiB、总16MiB；物理HTTP请求含跳转至多64，每逻辑请求最多3次跳转，socket20s，retry0。64KiB分块核容量/hash，不能无界读后再核。

wheel总成员≤100000，单成员≤1GiB，总展开≤2GiB。拒绝重名、路径越界、symlink/special/encrypted/不支持tag；逐块CRC/SHA与完整依赖闭包通过后，才生成12行带hash的离线requirements。

pip从新wheelhouse执行一次离线安装，固定 --no-index --no-deps --only-binary=:all: --no-compile --no-cache-dir --require-hashes，并存原install report。pip check一次。无sdist编译、额外CUDA/vision/audio/optional extras。

一个版本验证进程导入numpy/scipy/scipy.special/torch，打印完整版本、prefix、真实路径、threads与cuda。须2.3.5/1.17.0/2.9.1+cpu、thread1、cuda=null，包路径均在新venv；不建模型/tensor、不load权重/forward/fit。记录新实际native文件，不假定新官方wheel扩展SHA必然等于旧extracted cache。

## 有限资源与留存

CPU0、H quota100%、H memory2GiB、每进程AS16GiB；program900s/Houter960s。分段帽共享总截止，不能相加扩预算。新动作前free≥8GiB，运行free≥2GiB，任务根logical/allocated和目录块4GiB sampled-stop，每秒计划检查并报告真实间隔/峰值。这是检测与停止，不是硬磁盘quota；采样之间可能超出。所有TMP/cache只在新根。

单日志流2MiB/日志总8MiB，metadata原件及ZIP各64MiB。完整安装文件清单≤40000行/16MiB。wheelhouse和环境留ROG，metadata ZIP不宣称含全部安装二进制；超门保留失败，不静默截断。

所有exists/诊断写/fsync/close/after/archive都置于首错保全callback。首错原trace保留，secondary另列；停止owned子树、排空有限日志并reap至ECHILD后归档。程序receipt与H权威终态分别保留。

同次orchestration先把完整权威返回及metadata ZIP/carrier保存不可变Git并exact读回，再用正式Library helper保存独立归档。Library失败则明确TRANSFER_GAP，保留已有字节，不为转存重跑安装/科学。敏感H控制只入私有存储。

launch/terminal UNKNOWN时仅观察原request/key/job，不发新key重试、不覆盖其根、不以缺路径推断零效果。

## 下一步与来源

本包没有安装器或AUTH。ROOT审合同后，再冻具体installer/supervisor和H命令；当次metadata门通过才安装。环境成功不等于Natural46成功；后续新RUN/AUTH与全路由最多一次科学额度另核。

官方技术来源：
- [PyTorch CPU版本说明](https://pytorch.org/get-started/previous-versions/)及[CPU index](https://download.pytorch.org/whl/cpu/torch/)。
- [Torch2.9.1 setup](https://github.com/pytorch/pytorch/blob/v2.9.1/setup.py)、[Jinja3.1.6 pyproject](https://github.com/pallets/jinja/blob/3.1.6/pyproject.toml)、[SymPy1.14 setup](https://github.com/sympy/sympy/blob/sympy-1.14.0/setup.py)。
- 每包官方release/JSON URL和已核SHA详见PACKAGE_CANDIDATES；不使用第三方镜像或lock作为身份依据。
- [pip install](https://pip.pypa.io/en/stable/cli/pip_install/)及[Python3.12 venv](https://docs.python.org/3.12/library/venv.html)；最新在线文档不替代当次bundled pip版本/参数核验。
