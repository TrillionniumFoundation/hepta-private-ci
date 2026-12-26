# Gram v5：zlib 模块身份的窄修复

## 原失败保留

v4 已按实际提交 0539a701bff67e7f99b3541cf2aa4fae9e227ce2 首次启动。原 job 1a2b09aa98b-d253-2c27a 真实 exit 1、未超时；完整 stdout 476 B、stderr 0。child 在 environment_identity 访问 zlib.__file__ 时抛出 AttributeError，进入任何 codec case 前终止。完整 science FILE_MANIFEST 只有 FAILURE.json 与 PROCESS.json；0 case、0 QP、0模型。完整 ZIP 317456 B / SHA256 4615690f8d678ee70025c964cedb8d43b2571264fde597a72ba67903570e6e84 保持原字，不重称 PASS。

PRIOR_V4_CODEC_FAILURE.json 保存本次独立只读取得的真实终态、原日志与四个控制文件的精确文本/长度/SHA。已审的 v4 静态范围遗漏了 CPython 可把 zlib 编成内建模块这一环境 ABI，不是算法或压缩失败。

## 唯一 Python 修订

仅 gt_frame_format.py 的环境身份区域改变；其全部 wire 常数、元数据/路径验证、帧格式与 digest 均不动。其余 Python 包括 codec、decoder、Store、22-case harness、consumer gates、训练循环与三个实际 executor helper 均逐字保留。

新 _zlib_module_identity 借用已审 free-NDU v2 的 math_module_identity 分支规则。模板来自不可变 packet 489c688b9cf3d3aa238faf8628611bf34ee23b94 / assembly_coefficients.py；模板通过不等于本次 zlib 修复已经执行或通过。

* 共同要求真实 ModuleSpec、模块名 zlib、非 package、模块 __loader__ 与 spec.loader 是同一对象。
* built-in：origin 为 built-in；loader 必须 BuiltinImporter；zlib 必须列于 sys.builtin_module_names；has_location=False 且没有 __file__。绑定实际 Python executable 的完整 SHA/长度/路径。
* extension：loader 必须 ExtensionFileLoader，zlib 不在 builtin 列表，has_location=True，__file__ 与 spec.origin 解析到同一真实文件；完整记录扩展文件身份。共同外层同时记录 executable。
* 不接受冻结模块、Python shim、未知 loader，或身份不一致。不是忽略缺失文件的宽泛 try/except。
* 按 /proc/self/maps 的实际条目记录 libz.so 或 libz-ng.so 命名映射（若有）；0 个映射合法并明确记 none_observed，不据此声称静态链接，也不虚构一个扩展路径。
* 保留编译时 ZLIB_VERSION 与运行时 ZLIB_RUNTIME_VERSION。内建模块的旧 extension path/SHA 字段显式为 null。
* 身份读取仅使用普通运行时元数据：maps 最多1 MiB，命名 libz 文件最多16个，每个 executable/extension/library 最多64 MiB，流式 SHA。超界或真实 I/O 失败继续失败，不提高 CPU/AS 或任何科学预算。

同源 codec gate 与训练各次环境身份仍须精确相等；当前 helper 原字会进入新的 source manifest。模块身份记录不是对任意进程篡改的安全保证。

## 完全不变的合同

22 个纯 codec/I/O 用例、顺序、阈值与所有调用不变；不增环境测试，不运行 helper 来替代未授权资格。所有帧算法、level1/wbits15/raw fallback、每记录64 MiB、逻辑总1 GiB、物理总256 MiB、每请求64 MiB均不变。新逻辑1 GiB 仍是 v4 相对 v3 的明确存储变化，本修订没有再改变它。

86 个 vendor 与既有95个数学/报告依赖原字，原6项/84列证据继续按 INHERITED_V3.json 的真实 outer/science 双层 manifest 继承，不重放。原32 updates/96候选/1344列与消费者、20M Work、CPU/AS、19/37费、B19、原anchor、两个已曝光context及0读517均不变。

本版仅 source-only 写入、AST/compile-without-import、SHA、ZIP 与发布载荷准备。只有 root 完整发布并明确授权后，才可执行 v5 唯一首次22例；实际 PASS/完整原件准入后另授权新完整训练。v4 原 exit1 和 v3 原24完成迭代的失败前缀始终单独保留。
