# 保存输出提取 V2：固定 Torch 默认注册项的兼容修订

## 已发生的失败及范围

V1 唯一实际为 rog `1a2d394932e-5600-2bcb`。父子都退出 1，H 原 stdout/stderr 完整、持久化、终态确认。worker 的 `work_entered=0`、`work_returned=0`，尚未调用 `torch.load`、曲线提取、优化器或模型。首错是 `ValueError("no caller-added deserialization globals")`。完整 worker RESULT 为 25331 字节，SHA256 `5e7081733a8d47d5fdf30b7f0522540b99c07c18240befe9f5a11727ebc37eb2`。

V1 全失败原件及最初 source 保留于 Git `7d9660a89579a4142c604baa60aadc930d83a751`、`966d6c93d201a53af1bba2d64f3c1dc53786f725`。没有重发 V1 key、修改旧结果或回填未执行的行。

## 本安装的实际原因

独立固定只读观察 rog `1a2d39852f2-5600-2bfb` 已退出 0，全双流完整，0 torch.load、0 Tensor 构造、0 模型调用、0 注册表修改。原 RESULT 6071 字节，SHA256 `e053f119a93105f2943a227f9c5293dacd826f6fec6f32cb2d70f8ee33546946`。

它观察到 `torch.serialization.get_safe_globals()` 恰有以下两个对象，且分别与当时已加载的 `torch.nested._internal.nested_tensor` 模块导出对象以 `is` 相同：

| 对象 | 实际类型 |
| --- | --- |
| `NestedTensor` | `torch._C._TensorMeta` |
| `_rebuild_njt` | `builtins.function` |

同安装五份完整源码均已取回，完整大小/SHA 见 `DEFAULT_REGISTRY_SOURCES` 及诊断包。Torch `__init__.py` 第 2223 行导入 nested；nested 的 `__init__.py` 第 21–24 行导入这两个对象，并调用 `torch.serialization.add_safe_globals`。serialization 的 getter 委托已读 `_weights_only_unpickler` 的集合 getter。这是固定库的正常 import 行为，原“非空必为 caller 增加”的断言错误。

## 修改内容

仅两份执行源变化。codec 在 fresh Torch/NumPy import 前后，使用原 `read_pinned` 读取并验证五份固定源码；每个读取在 fallible 操作前先挂入 journal。随后要求已加载模块路径与这五份源码相同，并只接受上述两个模块导出对象组成的精确身份集合。顺序可变，数量必须为二；额外对象、同名字但不同对象、元组别名和重复对象都拒绝。没有调用 clear/add/remove safe globals。

worker 只新增 caller-owned `runtime_admission` 并传给 codec；既有首错、终态、资源、输入与结果保全路径不变。五份源码的 before/after 范围是这次 runtime admission；整条第三方传递闭包仍未重新证明。代码是在固定独占进程、固定已核库和无外部回调的受信调用图下运行，不声称抵抗任意同进程反射修改。

原 `GLOBALS` 五项、`OPS`、完整 `inspect_archive`、`load_words` 与字段/形状/CPU/权重加载要求逐字不变。两个默认项的名称不在允许的 GLOBAL 集合，且没有可绕过这个名字检查的 STACK_GLOBAL/EXT/INST 等 opcode；本输入在进入 weights-only loader 前仍不能直接引用两个 nested 全局。这个范围论证不把 weights-only loader 宣称成任意恶意文件沙箱。

六个很小的 stdlib identity-helper 检查已执行：精确集合、倒序集合成功；额外项、同名冒充、元组别名、重复项拒绝，并保留全部已观察项。它们没有导入 Torch，不能当作 12 个实际保存件已经加载。没有新增 24 项 Torch 菜单。

## V2 独立执行合同

20 个原输入的名称、路径、全字 pin、生产 job 与训练回执完全不变。新 binder 仅在新输入目录复制原字，生成关联 V2 源 pin 的新 manifest/receipt；不得复用 V1 失败执行身份或覆盖 V1 文件。新的 source/input/execution 目录分别以 `source-282018-r399-v2`、`inputs-282018-r399-v2`、`extract-282018-r399-rog-v2` 结尾；新绑定与提取 key 分别为 `ndu-saved-output-bind-282018-r399-rog-v2`、`ndu-saved-output-extract-282018-r399-rog-v2`。

7 生产模块中仅 codec 变化；3 owner 中仅 worker 的 journal 接口两行变化。原 optimizer V3、20 输入、128 等权语义、validation 选重/持久化后 test 固定评价均不变。当前包中 V2 提取未启动；先审完整差分，再按 root 已给的独立后继权限启动一次。

资源保持原合同：单 CPU、nice15，CPU900/960 秒，AS4GiB，worker wall1200 秒，parent1215+10 秒清理，H1260 秒/MemoryMax2GiB；FSIZE64MiB，RESULT64MiB，自有执行产物逻辑总帽200MiB，256MiB free floor。增加的成功 admission journal 只有五份源码各 before/after 元数据与两个对象描述。若源码损坏，read_pinned 单行最多保留4MiB；第一次 before 失败即停止，finally 最多再五行，故新增原始 prefix 合计最多24MiB，hex 编码最多48MiB；超过原总输出门仍严格失败并留实际文件前缀，不删字段争取 PASS。

原成功准入不保证一定完成；任何新的 codec/schema/算术失败继续保留真实首错，不能自动重试或放宽输入要求。所有新 source pin 与 freeze template/prepare 请求需一并冻结。
