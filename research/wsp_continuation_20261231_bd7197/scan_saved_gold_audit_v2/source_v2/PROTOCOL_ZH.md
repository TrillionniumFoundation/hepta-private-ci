# SCAN 20 份已保存预测：独立金标重建与整数评分协议 v1（r2）

## 范围与授权

本阶段只补充既有 SCAN exposure 实验没有随包保存 test gold 的证据缺口。固定使用 Gen-Verse/Weight-Intelligence 的 commit 401fe225f9553156a6f34bfa723dc965ee33a096、原 SCAN 原始文本、实例 ncc5c260f 的 private.json、既有 predictions.npz 与 RESULT.json。它是**新的一次数据重建/评分运行**，不是原实验零成本的附属结果。

唯一新根为 /home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-gold-audit-bd719729-v2。Root 唯一派发：元数据物化一次，独立数据审计一次；失败保留，不自动重试或换 key。源码审核者不执行数据。历史原件、旧独审与 test 暴露事实均保持原字。

本阶段没有模型构造、模型权重读取、forward、梯度、训练、优化器、候选生成、HIA VM/native 或子进程。NumPy 本身的机器码、PCG64 排列和数组编码当然会实际执行；“HIA native=0”不能扩大成“没有任何 native CPU 工作”。

## 固定输入与原字闭包

INPUT_BINDINGS.json 含 20 个固定外部文件：五份官方数据/评分来源代码；private.json；tasks.txt 与 addprim_jump 的 train/test 文本；八份原 Python/NumPy 关键运行时文件；原完整 INPUT_FREEZE；原 RESULT；原 predictions。

五份官方来源逐字来自上述 commit，并与原 111636 B INPUT_FREEZE 的 SHA 相同。只有 data/scan.py 的完整数据模块会执行；examples/scan.py 只提取其唯一 test_rows 函数 AST、四个固定常量，**不导入其顶层模型/回放入口**。identity.py、metrics.py、scanskill.py 只作只读语义锚，不执行它们的评分或模型入口。新源码的 canonical hash 按官方 weightcode.params_sha256.v0 字段顺序独立实现。

原 predictions.npz 固定为 2,110,626 B，SHA256 3b84f23fe8588367987d651dfe231665bafc4741f60e2f7d6c6a0b70232c98cf；canonical 为 fa8e99ee242ac560343f3534c47448d847a78e1d7498e168db4a9dbda3f7734b。只消费其 20 个 int8 数组，不读取任何坐标/模型 NPZ。

运行前后核所有外部固定输入及全部源码原字。Python 固定为原 3.12.3 完整版本，NumPy 2.3.5；八关键文件之外，原 NumPy RECORD 自身有固定 SHA，按该 RECORD 对所有已导入 NumPy 模块（包括 _pcg64 / _generator）逐字校验。stdlib/OS 不是完整镜像闭包，不声称具备整个系统调用沙箱资格。

## 金标、mask 与顺序的独立来源

原 test_rows 调用不改 body；传入代理 S 的唯一 build_condition_splits 入口调用原数据函数一次。原函数会：

1. 校验三个 SCAN 原始文件的 SHA，解析原文件动作，并逐条验证官方语法 interpret 一致。
2. 由 tasks.txt 的全部命令定义固定 command id；旧命令排除原 jump 单词行。
3. 创建一个 NumPy PCG64 Generator，seed=[100,1301]；先排列 old 索引，再排列 new 索引。旧第三个 1000 条块与新三分割的第三块组成测试集，各块按 command id 排序。
4. 构造原 train/private/sealed 数组（这是新数组工作，未声称只构造 3568 行或零解码）。
5. 原 test_rows 逐一核 private 中 V_select / old_select 的原 canonical hash，核 sealed canonical 为 32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a，并核 new 2568 在前、old 1000 在后。

代理只记录原生成器返回的两个排列、其调用前后状态和复制原返回数组，不修改排列值或 builder 数学。成功必须实际出现 generator attempts/returns=1/1、permutation attempts/returns=2/2。raw PRNG words、NumPy 导入时可能的全局随机初始化/熵读取未完整插桩，明确填 null/未完整计量；绝不宣称全程 0 RNG。

输出 GOLD_MASK_ORDER.npz 保存原 sealed 六数组 x/y/idx/part/n_cmd/n_act 加 supervised_mask。原六数组 canonical 单独与官方 test hash 比较；额外 mask 后的归档 canonical 自然不同，不能混称原 sealed hash。每行固定 48 个 OUT 标签，动作结束后所有 END=6 仍计分，非 OUT 的 y=-1 忽略。TEST_ORDER.jsonl 保存 part、局部行号、command id、命令、n_cmd/n_act、48 位置与每行原 gold 字节 SHA；BUILDER_PERMUTATIONS.npz 保存两个完整排列；BUILDER_PROOF.json 绑定以上与原选择集哈希。

这是独立于预测和报告分数的 raw→gold 来源，但仍复用同一官方数据语义，并非独立标注数据集或新的未见测试集。

## 20 数组的独立整数评分

固定 10 臂：
base、published_child、两 lr（0.001 / 0.01）各 step10/30/100/300。
每臂 _new 为 [2568,59]、_old 为 [1000,59]，dtype |i1。NPZ 必须恰有这 20 个成员、禁 pickle/加密/额外成员，并有固定压缩前上界。

新 integer_score 用 Python 整数循环比较全部 59 位置，所有预测均需在 0..6；只把 y!=-1 的 48 位置记入 token 分母。每行 EM 等于这 48 位置全部正确。没有调用原 rows_right、token_accuracy、part_summary 或 numpy.mean，也没有把保存报告当正确性 oracle 来生成 gold/正确位。

成功固定工作：
- 解码 20 数组；
- 评分 35,680 行、1,712,640 个被标注位置；
- 另核所有未标注位置预测范围；
- 由逐行整数计数生成 20 个整体摘要和 70 个 construction 摘要，共 90；
- 核 paired fixed/broken 与 correct_child-correct_base 的整数守恒；
- 最后以原展示顺序转 float：整数/n、再 child-base、再乘100。这个展示转换用来逐字段精确比较原 RESULT，不是浮点归约评分。

INTEGER_ROW_COUNTS.npz 保存每数组的逐行 EM 与正确 token 数；RESULT 同时给所有整数分子/分母和原展示格式。任何 hash、mask、顺序、类别、计数或已报告字段不一致均失败，不补样本、不重算预测、不选新参数。

## 监督与失败

进程从首个 time.monotonic 起：
- 成功绝对 deadline 45 秒，覆盖输入哈希、NumPy 导入、data-module Python compile/exec、原测试构造、评分及最终 fsync。
- CPU soft/hard 30/31 秒；AS 512 MiB；每文件 16 MiB；全部输出 16 MiB / 32 文件。
- 无子进程。SIGALRM 失败只保存一次失败快照，在固定 47 秒硬边界前尽力落盘；CPU 超时可以没有失败文件，不能因此重放。
- 外部 H request timeout=47 秒，CPUQuota=100%，MemoryMax=512 MiB，nice=10。
- terminal 文件在最后 stat/deadline 前写为 completed_pending_final_stat_and_deadline。只有外部 authoritative exit0 + complete/durable terminal + 无 FAILURE + 固定结果资格通过，才可验收。最后输出 stat 包含 RESULT/manifest/terminal 自身，不能因文件声明 completed 盖过外部非零 exit。
- Python audit hook 拒模型包/网络/子进程、非冻结 task 输入和输出目录外写入；原数据目录和原件只读。允许显式运行时依赖，非 OS 全调用跟踪。

中断的 counters 是已完成操作的下界，不用 0 返回数声称零前缀工作。文件打开计数在各 JSON 写入时是快照，不冒充覆盖之后所有哈希和 fsync 的最终总数。

## 解释边界与发布

新审计可证实或反驳这 20 份保存预测对这份固定 gold 的 EM/token 和分组摘要。它不验证原训练全过程、优化器公平性、teacher 输入/标签重叠的 producer 计数，也不重启那些任务。原教师命令对测试输入的已知暴露和整例已公开的事后设计事实继续保留。没有新增未见泛化、一般梯度失败、真实金融收益或 NDU 改善结论。

源 freeze 不包含任何 private.json 内容或模型权重。元数据报告只列原件身份，不公开原运行 capability/nonce。真实结果待 Root 单次执行，不预填成功值。

## r2 修订

标准库 urllib.parse 与网络访问导入已分开，原失败与唯一诊断见 [PATCH_R2_ZH.md](PATCH_R2_ZH.md)。固定输入、数据构造和评分方法未改变；新 root/key 使用 v2，仍须新 metadata 与实际完成证据。
