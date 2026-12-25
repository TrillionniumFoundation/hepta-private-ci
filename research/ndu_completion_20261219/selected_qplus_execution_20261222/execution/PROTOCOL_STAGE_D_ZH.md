# D 组：科学 import 前字节门

仅 SOURCE ONLY；本组没有运行 metadata helper、加载 NumPy/Torch、解 NPZ 或调用模型。A/B/C 原件保持不变。

`bootstrap.py` 只用标准库。第一次加载任何本地 helper 前，入口必须先核其固定 hash；bootstrap 再核整个 frozen root 的精确普通文件集合、SOURCE_FREEZE 及根实际 Git 内容/blob/ref 回读收据。40 位 publication 字符串单独不够。source 与 execution 目录不接受额外模块、链接或已有 pyc。

两个实际进程均采用 `-I -S -B -X pycache_prefix=<各自新路径>`，禁用 `-O`。每个 cache 在该进程首次验证时必须不存在，create-only 建立后首末为空。元数据准备同样独立 cache；不能从 `-B` 推断不会读取已有 pyc。

运行时复用原 RUNTIME.json：CPython 3.14.4、CPU Torch 2.14.0+cpu、NumPy 2.3.5 及已保存解释器/libpython/指定入口和 native 库身份。legacy_gate.py 完整原字节复制，仅使用其已有 runtime/identity 方法；不改旧 helper。原解释器与 libpython 明确 symlink 链、两既有 hardlink 数仍强制。

后继获准 metadata-only 准备将绑定 `/usr/lib/python3.14` 内普通 `.py`/`.so` 清单与每个文件链接链、最终 target、SHA、size/nlink，以及固定十一份 NumPy RNG 文件。允许元数据记载发行版 symlink，不执行 sitecustomize；运行时必须与封存清单完全相同、无 stdlib zip、无目录链接。NumPy RNG 文件集是固定九扩展加两个 Python 入口，包含 PCG64/SeedSequence 实现。metadata 收集仍不导入 NumPy。新清单不是整个第三方 distribution 或全部 loaded native/OS 来源证明。

首次科学 import 的 `sys.path` 为固定 source/reference、元数据保存的原 isolated 路径、最后显式追加固定 site。科学前后都拒绝已导入 sitecustomize/usercustomize。源模块全部核 actual file 位置；数值模块/PCG64/SeedSequence 的 actual 入口检查由 worker driver 闭合。不安装、热替换任何包。

输入只 hash 不解码：九份原 STEP600/generator/actor 与旧 freeze 相同；MNIST input/target 与原 complete manifest 相同；三份 BATCH_00000 与旧完整 export manifest 相同。读取该 manifest 不声称重 hash 其余 936 batch。仅科学返回后才解 target/三 batch；source gate 的原字节 hash 不等于提前解标签或 oracle。

原 data/export 两次 H actual_job 按固定 request/start/terminal/连续双 stream EOF 核同一作业；eval_evidence.py 完整原字节复制，不调用其数组输出方法。q+ 已通过的 315/4548/4863 与派生 actual-exit 投影、component 源字节再次核对，不重跑原资格。派生投影不写成这次重新读取原服务状态。

新 INPUT_BINDINGS.json 仅组合已读 pins 与原 REQUEST 中的 actual-job 合同；旧输入、旧计划、旧接纳结论均不改。模型恢复验证与实际 tensor 内容检查仍由 B 承担。

后继 E/F 负责首次文件/import 失败的计时/首错、固定时限、实际 Owner 终态与 manifest。D 静态通过不能写成已完成运行时或科学资格。
