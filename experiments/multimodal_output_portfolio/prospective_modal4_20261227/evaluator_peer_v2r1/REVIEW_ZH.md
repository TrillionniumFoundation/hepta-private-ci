# N7 V2R1 费用表示修订：独立增量审阅

## 结论

本次已核验的 V2R1 关闭了 V2 的 N7-B01 费用序列化阻断。未发现本次增量范围内新的确定源码阻断。该结论允许根继续进行源码发布和后续实际准入审查；它不代表 N7 已运行、GPU 已可用、前瞻目标已获释放，或任何质量结论成立。

新科学源清单为 `0ed9c9a501ba99170fb92fbc84375fb8197a59a52d22b21e193d6a92618758a3`，177 成员；执行器清单仍为 `1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505`，3 成员。旧 V2 的 `735052e0…` 清单及原 HOLD 收据保持原字，不能追溯标为通过。

## 已检查的实际变化

唯一运行逻辑变更是 `source/n7_score.py` 的两行：导入原 `mm4_public.project`，并在比较费用记录 digest 前采用该投影。生成端保存的费用已经经过这个原投影，修订因此比较同一公开表示。它没有将 Fraction 转成近似浮点数，没有删去费用身份门，也没有替换原 F64 费用字、价格、评分或目标。

另外两个变化成员为 `source/n7_contract.py` 和 `PLAN.json`，仅变更 profile、独立远端根及四个幂等键。全部 174 个其余科学成员和 3 个执行器与旧 V2 逐字相等。18 份模板经独立结构比较，仅替换相应 root/key/source-MF；真实 commit、tree、成功和准入字段仍为空或 false。旧 G/R/T/S 的预算、顺序、来源以及目标边界没有放宽。

本次独立只读检查实际退出 0：583 项原件和接线检查通过，128 个 Python 仅 AST 解析；未导入或执行候选，未重跑纯 ABI 八案。完整检查及逐文件身份保存在 `IDENTITY_AND_PURE_ORIGINAL_CHECKS.json`。

## 已保存纯 ABI 结果的核验范围

作者的一次本地纯回归实际 exit 0，八案结果完整保存。独立审阅读取了回归源码、请求、进程记录、两流、八个返回和源前后清单，并核对全部实际 pins。fixture 与已经保存的 B2 公共结果中两行 `fee_records` 和 `fee_policy` 精确相等；没有读取新的 payload、目标、媒体或 F32 输入。

两行原表达式均保存了 `TypeError: Object of type Fraction is not JSON serializable`。修订表达式的两个 mismatch 值均为 false；分子改一字和跨行替换的 mismatch 值均为 true。可见计数 16459 与 16455 的两行保持区分，旧 emit/refine 的 F64 费用字也没有被名义有理价格替代。

纯回归只 AST 提取固定函数和比较表达式，使用显式计数对象提供费用所需字段。它没有认证真实 packet 准入、数组投影分支、模型、codec 或完整 N7 图。原结果已明确这些限制，本审阅保持同样范围。

## 继承范围及尚未成立的实际条件

完整 V2 新接口的逐源语义审阅记录在 `repo_audit_n7_evaluator_peer_v2`。本次以 174 个不变科学源和 3 个不变执行器的实际字节相等继承该范围，没有声称重新逐行阅读所有继承依赖。另全文阅读了本次两个变更 Python、完整差分、冻结脚本和本地 source-preparation 驱动；源准备实际 exit 0 是本地 AST/物化结果，不是远端科学 normal。

当前四臂仍为 baseline mask 0、shared mask 9、Direct mask 9、development-selected 与 shared 重复。G 为 735 named calls、35 phases、28 bundles、112 payloads；S 为 353 named calls、30 phases。该实际冻结选择没有物理 tick 或 native session，不能据此声称动态控制收益。P17 四视频与 P37 三视频仍只有两个 participant 聚类，历史整 CSV 暴露和预训练未知边界保留。

完整执行仍要求：正式 GPU V3 的真实环境与十源锁、固定七窗口及 28 组 raw/unit F32、各阶段真实源码发布与 normal/归档身份、G 全产物封口后独立 R 读回，再由根授权 T 的 35 原件处理，之后才可进入 S。当前修订没有把尚未冻结的 desktop CUDA 后备混入原 Colab 来源。

本审阅没有 START、模型、codec、native、目标调用或 Git 写入；没有修改任何冻结源或旧审阅原件。
