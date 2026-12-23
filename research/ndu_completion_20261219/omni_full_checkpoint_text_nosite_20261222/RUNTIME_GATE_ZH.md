# no-site v1 初始化与原字节合同

这是 science-worker-nosite-v1 的新科学子进程合同；所有旧R1至R9与零权重资格原件不改写。
原基础版本、十个固定私有 wheel、固定 Python 原字节、固定30项输入与 Loader/模型原源码继续绑定。原 dependency_gate 不修改、不省略真实 required_imports，不用 registry 成功替代真实模块导入。
唯一可修的 Torch Python 入口差异来自已保存 R2 130557B/e0a867…；官方完整 wheel SHA 必须先通过，实际 import 使用官方130530B/bd4a10ff…普通文件。其他 provider Torch 文件有任何非官方差异都拒绝。
overlay 是新 owned 树，四普通文件及逐个只读 symlink；不修改 provider 文件、RECORD、环境全局路径或已导入模块。新普通文件仍服从128MiB限制，不能复制/分片超限大库。它不是 pristine 安装。
完整官方 CUDA/声明包源码核验先于 Torch import；实际模块/映射闭包在真实模块导入后、任何模型构造前补齐。所有匹配必须来自官方完整 wheel，而非临时把 provider hash 当白名单。
纯初始化阶段可按原上限执行 root-owned ldconfig -p / ffmpeg -version，R2一次性同线程 Popen→posix_spawn 精确 executable/argv/env 规则保留；ABI阶段允许同一已经声明的只读初始化操作，上限仍全局8/1，不重置计数。
三个 provenance 阶段只允许已审官方 HTTPS 来源；模型 load 阶段仍只有固定 HF shard 调用路径。hook 的 DNS/phase 检查不是 IP 网络沙箱，socket.connect 不能被描述成完整网络隔离。
所有违规与日志 write/flush/fsync 错误永久锁存，不能因下游 catch 或后继成功而解除；所有正常/错误路径均走同一 Owner 收尾和实际退出核对。
模型前需要真实 NF4/QuantState、CUDA dot、TorchAudio fbank、TorchVision NMS 有限门；有限门不代表任意模型形状/所有操作正确。模型的真实四请求另行保留。
正式 source 集合21文件 + freeze，30输入固定不变；来自发布内容/Git blob/真实ls-remote的收据必须在首次科学import前核验。当前候选无新CUDA或模型执行。

科学worker使用-I/-S/-B/-X新空pycache，仅添加原provider包目录；初始路径和缺失site/指定预载模块是新门。来源仍按原official whole-wheel/RECORD/loaded closure核验，不扩大OS根。provider bootstrap、launcher与pip不被此改动追认为no-site；实际setuptools仅在完整官方字节资格后按主协议显式import，所有失败保持拒绝。
