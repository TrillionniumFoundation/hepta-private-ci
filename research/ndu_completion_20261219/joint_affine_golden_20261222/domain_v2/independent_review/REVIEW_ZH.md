# Golden14 NumPy/Rust affine 一致性方案：独立源审与定义域阻断

## 判定

**原 v1 不可派发：真实 fit11 模型的有限表域与原 fixture 冲突。** Root 在派发前接受此阻断，原方案没有运行。不能把源码中的 14 条循环或已有 6436 参数 loader 当作实际一致性已通过。随后按 Root 指派编写的 v2 属于另存修订；本报告的独立审阅对象仍为 v1 及必要原源，不把作者自核当作独立 peer 或实际资格。

本轮完整读取并首末核同 42 个不可变对象、1045368 bytes；其中真实模型运输件完整解码为 413193 bytes，SHA256 为 `18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d`。源范围、每件 pin、normal-ref 复核和语义范围见 READ_IDENTITIES。全程 0 H、0 宿主写、0 Python/Rust 导入或执行、0 Git ref 变更。会话 JS 仅做文本/hash/保存模型结构检查及差分/费用算术。

## F1：缺失 (dt=1.0, drive=0)

原 `joint_inference_package.py`（ffe807050e13924b0d97f39e776f4c97dd99cc8b）L67–87 用 [.25,.5,1.,1.5,.5,.25] 与 drives[−1,1,0,−1,1,0] 构造 14 条历史。实际模型却只有 dt∈{.25,.5,.75,1.5}×drive∈{−1,0,1} 的十二张表。

原 NumPy `joint_deploy.py`（2932f1207d7a4a70e5eaddc976f23d088daa0de6）L69–74 的未来 forecast 在第零条状态就查第三段 (1.0,0)。因此不是“前两条能预测、第三条才失败”，而是首次 predict 的未来 bank 就遇到缺表。该路径的源级前缀含两次 33×33 表向量积与三个 threshold 计算；没有实际执行该前缀。原 Rust `joint_native_policy.rs`（e528f353efa2ddefd6d00d4c29c8126ced946c7a）L263–278 更早在 validate 中逐一检查六对键，确定返回 `missing public transition context`。

这项错误与 BLAS 数值差、误差容限无关。提升时间帽或放宽 5e−12 不能修复缺表。原模型中的完整 generator 也不会被这两个部署 predictor 动态用来补表。

固定训练来源链另见 DOMAIN_SOURCE_TRACE / DOMAIN_REVISION：36e9ddd… 的 train=[.25,.5]、OOD=[.25,.75,1.5]，导出显式使用并集。因此十二张表覆盖原正式协议，而较晚 fixture 快照 23bb5274… 引入了模型不支持的工程状态。本审不宣称已定位 fixture 的最早历史 commit。

## 其余已审范围

| 环节 | 本次可确认的源码事实 | 实际仍需确认 |
|---|---|---|
| 真实 artifact | 原始完整 JSON，affine_markov / fit11 / 6436 参数；head 为 w1[48,85]、b1[48]、w2[4,48]、b2[4]；所有数组有限 | 固定目的路径的实际读入和运行库身份 |
| NumPy 路径 | 原 public43 + mass33 + bank9 拼成 85；原 tanh48 / linear4 / sigmoid；固定模型数组含非整数实值，np.asarray 形成 float64；不创建 Torch 模型 | 原库执行的有限输出和 Runtime 首末 |
| Rust loader | 完整 JSON schema；原 6436 计数分支；网络维度/finite、confusion、generator、33×33 表、行和与 domain 校验 | 真正编译出的 artifact 与这份源码一致 |
| 数学状态 | 原 initial/due/successor 构造 observation=0/1 两条七边界历史；不实例化 ContentAdapter、不读取 packet 或 cohort | 修订 fixture 的真实 NumPy/Rust 值 |
| 数值门 | 新 affine helper 要求 14 个有序 index，无空过滤；每条50值，共700，全部 finite，abs差严格小于5e−12 | 门是否实际通过；不由公式相同推出 |
| Rust 负例 | 原计划保留空 predictions、重复 index、错误 family、改变 history、bank 长度、模型摘要六种拒绝 | 两个 exact test 必须实际各跑1次，不能仅 exit0 |
| 来源与 I/O | 15 payload + freeze/MF=17 文件；38 次正常命名读取；固定源与模型双读；输出四件及独立 late failure | 真正 H 的完整持久终态、EOF、首末身份与完整输出 |

原模型结构检查得到表的最小值为正；会话 JS 行和偏差最大约 5.20e−14，generator 行和约 2.07e−14。它们仅是对固定保存数值的读取检查，不是新矩阵指数、Rust validator 实测或误差区间证书。policy 的质量/效用也没有在这项资格中被评价。

NumPy 的矩阵向量乘由其实际库完成，Rust 使用原标量循环；sigmoid 两支的浮点表达式也有差别。既定 5e−12 是实际比较门，不是本审推导出的全输入误差界。所有不利数值或拒绝必须保留。

## outer 与预算

入口 `run_affine_golden.py`（bd150d9177c1a79811ee7a5434244a6ee7ec3671）相对实际 due12 父逐字重构为 12 hunks、+57/−137；Rust 候选相对原43行测试为 1 hunk、+133/−0，正反重构均相等。原 Rust loader/task/store/digest 及五 Python 来源的 normal ref 均与所读 blob 逐字相同；digest 只核保存对象身份，不涉及密码分析。

原 outer 在模型前完成固定14关键文件及 libc/libm、两 Torch 虚拟定义的 preflight，导入全部固定 helper 和 NumPy lazy modules 后取 before。Torch 只为复用 Epoch 的虚拟 singleton 合同而导入，无 Torch model forward。模型求值后核数值设置，随后 after/module/maps/kernel 内容集合、模型和源码重读。旧 profile 是来源证据，不代替本 H 的 preflight。proc/maps 的原字符串允许变化，实际比较其规定的文件/内容集合，不能扩大为整个系统不变。

原 60/45/55 秒、512 MiB、CPU100 单线程和 I/O 上限都是拒绝帽，不保证未来运行一定能完成。正常 source 命名读取预算 1355328 bytes、输出最大6901257 bytes，加一次65536字节晚期记录仍小于8 MiB。Runtime 的2 GiB读账独立；cleanup、首错和 late output 错误可导致最终非零。原有审批与正常ref发布不等于实际运行已完成。

## 修订与开放边界

按 Root 指派，v2 新 fixture 副本只添加 third_duration 参数，默认1.0保留；正例传.75，并通过原状态转移重建历史。额外一个有限表域检查明确拒绝原1.0 public，0负域 predict；原 Rust model.validate 同样要求精确拒绝。原14次正预测、700值、155720 MAC、672 tanh、14 scalar exp 和5e−12门不变。完整 v2 源、精确差分与新范围在另一个交付索引，旧v1和本阻断证据不改。

当前业务若需要任意 0<dt≤2 或1.0，原 artifact 的支持缺口仍真实存在。可从原 generator 用原确定 matrix_exp 另行导出新表，但须建立新模型身份、实际计费及资格，不能称本修订已提供该能力。工程 fixture 对照也不替代递归 NDU、真实 decoder、物理时限或全模态资格。
