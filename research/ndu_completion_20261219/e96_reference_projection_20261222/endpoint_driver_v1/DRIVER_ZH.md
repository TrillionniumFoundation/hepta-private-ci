# 固定保存输入 → 24 个 mixed96 字值候选

## 入口及承诺

这是复用已发表 byte/runtime/NPZ 门的单进程薄入口，不是新模型或稀疏求解。独占新输出根，原科学、原 strict 24 槽和原 sparse 结果只读。rho=r=1/16、seed=7103/8207/9301、每 seed k=0..7 已由 Root 在本次候选形成前固定，USPS 不参与选择。程序没有模型/Torch/AD/LP/exp 或稀疏构造器/checker 调用。

Root 需发布并完整读回本源，写真实 AUTHORIZATION，再唯一调用 REQUESTS 原 key。AUTH 的发布字段沿现有 GitHub connector 语义，不伪造 Git 子进程 exit。上游实际 sparse H0/双 EOF 投影在授权中精确绑定，不重新派发该 job。

## 实际数据和核验顺序

先全字节读取 51 份 JSON 共3640573 B，并绑定所有旧33件、3个 E96 reservation、sparse 四件/seed、两原 manifest 和 actual sparse RESULT。INPUT_PLAN 给完整绝对路径/原 SHA；大整数由 Python lossless JSON 解析，入口暂设十进制限额10000并最终恢复。

沿原 strict_contract.index_check/publication_check 与原 backtrack_math.admit/candidate，重新核3个完整 proof和24个原 slot；费用仍按原30个 ProofArithmetic 实例分别保存。它不运行旧 LP，也不改变旧 proof/slot。现有 owner Book 负责读取；不继承原 Reader 的潜在 close 首错覆盖行为。

随后只读3个原 STEP600 NPZ 共1473050 B，复用未改 e96_input_io.ReadSet 和 e96_arrays.npz 的全部 ZIP/NPY界。每个保留原21 role的 actual E96 reservation，对两个 bias逐字核 SHA。新32字准确成员 parameter::model.theta.image_refiner__0__bias；旧64原字必须与该 seed全部原槽相同。不构建 JointLowCost，不导入 Torch，不读取或试用任何 USPS 数据。

每槽调用一次已发表 mixed form，先将完整 CANDIDATE_k.json create-only/fsync，逐字读回后调用独立 verify。VERIFICATION_k.json 保存两次费用、partial word轨迹和真实 qualified。失败保留当前失败与其余 not_run；不能重做本 key。形成完整但 qualified=false 不是执行失败，也不是几何全局不可行。

## 来源与资源

入口复用原 qualification owner 的 Book/save/inventory/runtime/modules/publication，不复制调度器。所有本地 Python 模块都从已核 SHA 的原字节按固定顺序 compile/load；源目录不加入 sys.path。只使用固定 NumPy2.3.5和标准库路径，逐模块核来源，前后读同一 NumPy/stdlib profile。该范围不声称遍历所有第三方依赖，且不依赖 Torch/libc10 恢复。

H180s/512MiB/CPU100；程序work150s、final170s。单个 mixed API仍原10s；每次先预留12s，后置总时限继续核，因此不能保证48个上限10s的调用都能完成。任何超限实际非零/未完，禁止自动加时或换 key。

owner Book512MiB/4000读与 JSON Book64MiB/256读分别记账；旧 ReadSet 单独记3个 NPZ和首末6次实际读。51 JSON首末102读，24候选逐字回读另计。源/运行库读、NPZ header/解压和登记 Fraction 的单位不混并。

完整成功56件：AUTH/START 2件、OLD_ADMISSION 1件、ORIGINAL_WORDS 3件、CANDIDATE/VERIFICATION各24件、RESULT/MANIFEST 2件。最终32MiB/64文件，单JSON4MiB，stdout64KiB；最终库存包含 RESULT/MANIFEST。RESULT写完、manifest读回、最终扫描和stdout flush后均核时限，实际H0/完整持久confirmed/双EOF仍由Root独立核。晚期失败不能以此前 passed 字段当成功。

## 完成含义与下一步

本阶段 passed表示固定48调用、来源/恢复/库存均完整；all_slots_qualified单列，可为false。parameter writes=0，实际endpoint=0，推理策略未变。实际96 Armijo必须采用候选全根斜率/4；两角色修改与恢复、19角色不变、五真实门、完整父端读取和baseline复用仍是后继独立冻结范围。

必要有限边界入口另交，不在此程序中偷偷增加或自动链式运行。原 source-only 数学核独审已完成；本薄入口本身尚未执行。Root可先审本源，再决定先调用边界检查或本固定候选阶段。
