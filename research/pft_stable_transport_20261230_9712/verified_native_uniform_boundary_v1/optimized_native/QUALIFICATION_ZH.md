# 优化候选原生 scorer：执行前冻结与资格

本包只准备既有优化候选的一次原生 scorer 回放。候选 NPZ 原始字节 SHA256 为 `579ea3716bd21974a1d8eda2fe368993b689ffb63ba7f76bf966ed35a75c8a13`；没有重新构造候选、求解标量、解码 rank2 因子或生成第二候选。资格阶段没有读入真实 NPZ 数组。传输包按原始文件字节核验和封装，不解码其中的 NPY 数组。

## 科学范围

协议绑定十个原始 F32 参数字段、全部十五个候选数组、原始输入、构造 seal/结果、全域 freeze 和严格计算通过记录。原始 `native_forward` 只按 AST 提取该函数原文，函数体不改。每次输入 shape 为 `(1,7,768)`，先进行六次包含 LayerNorm 的原生 baseline scorer；所有捕获的 h1、z、h3、logits 逐位相等后，才可开始六次 candidate scorer。Encoder 前向为零。历史数据是三个已见样本的两种排列，不是新持出数据。

新候选十字段直接读取已封存 F32 值，不从因子重建。未选中的 body/head 位以及另外八字段必须固定。原始参数归档复用此前执行主机上已 SHA 固定的原件，不重建也不下载。实际参数 readback 与结果数组另存，失败也保留已经开始/返回/核验的调用计数和部分结果。实数 softmax 严格界留给保存 logits 的另一个只读审计，不在原生回放中提前声称。

## 已通过资格

`MOCK_CONTROLS.json` 24/24 通过：22 项 API 检查和两项通过真实 runner main/stdin.buffer 入口的 CLI 检查，后端为明确 mock。覆盖无效行、重复行、非选字段与 signed-zero 变化、非有限值、非法 u、dtype/parent/source/protocol 身份、严格记录/u 绑定、基线异常、候选异常、基线不匹配、候选结构变化、实际参数变化、超额 counter。真正 Torch 前向和真实输入/候选 NPZ 解码均为零。

资格 operator 一次运行 wall 7.461129589 秒，child CPU user 6.21001 秒、system 1.091572 秒，peak RSS 53,776 KiB；返回码零、无 timeout。部分失败测试保留已发生前向：baseline 异常为 started 3 / returned 2、candidate 0；candidate 异常为 baseline 6、candidate started 4 / returned 3；baseline 不匹配为 started/returned 1、candidate 0。上述都是 mock 调用数，不是实际模型前向。

## 正常通道前置核对

第一条只读 precheck 的五份既有原件 SHA/bytes 全匹配，十三份目标材料缺失，native 输出目录不存在。其读取原件共 3,716,668 B、零数组解码、零前向、零业务文件写入。脚本随后额外检查不需要的 SciPy distribution metadata，因未安装而以退出码 1 终止；该失败原文、权威终态和实际成本原样保留，不能写成 precheck 成功。

第二条独立补充检查只核对实际依赖 metadata 和 cgroup，不重新读取上述原件。已确认 NumPy 2.4.1、Torch 2.13.0+cpu、有效 CPU quota 1 core、memory.max 536,870,912 B，无科学包导入；返回码零。实际 adapter 不依赖 SciPy，因此不安装或添加该非必需依赖。两条 precheck 的 helper 内计时分别 0.013214822975 秒、0.004722512036 秒；各自 self CPU user/system 分别 0.024798/0.006676 秒和 0.021879/0.004972 秒，peak RSS 分别 25,388/18,320 KiB。此 wall 从 helper main 内开始，不是 SSH 或 supervisor 端到端时间，货币费用未知。

## 执行约束和交接

实际 source/protocol 已获 root 全文复核；记录在 `ROOT_SOURCE_REVIEW_V1.json`。冻结 actual key 不变。先以正常 binary upload 提交总 SHA 绑定的原字节包，再由独立标准库 restorer 检查全部十三成员和五份既有引用，只对缺失文件以 create-only 方式发布，拒绝链接/冲突/现有 native 输出。外层 transport ZIP 展开不称为模型数组反序列化。

在原样传输身份核验与 Library 备份完成后，允许唯一一次原生 actual：CPU1、512 MiB、单线程、亲和 CPU1、child 110 秒、runtime supervisor 120 秒。Torch 不加 512 MiB RLIMIT_AS；在导入前核实外部 cgroup 限额。任何失败不自动科学重试。原 unknown exact-head Colab 与 greedy fetch 状态不因本任务改变，不释放或重提。

本资格包保存时 actual native 尝试数为零。原输入和旧参数归档不复制进本包；其精确身份与已知执行主机引用在私有 manifest 中固定。新材料包含原候选字节以及本次所需十三文件，可用于丢失 tmpfs 后无重算恢复。公开 Git 仅接收去敏的 source、协议、资格和结果 projection，不上传路径、任务路由和私有数组。
