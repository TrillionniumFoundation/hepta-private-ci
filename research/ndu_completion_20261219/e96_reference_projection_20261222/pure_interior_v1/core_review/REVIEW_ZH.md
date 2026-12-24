# Pure-interior 固定 alpha=0：37 行小核独立静审

## 结论与范围

限定范围未发现确定源码阻断。新核、协议、bindings、manifest 共 4 件 9,611 B 完整静读；原 dyadic_vertex_check.py 和 vertex_lp_check.py 共 18,290 B 完整读取。上述 6 件首末完整 bytes/size/SHA 全部相同。
没有运行、import、AST、算术扫描、H、模型、AD、LP、word 形成、provider 或 Git；没有读取三份实际 proposal、矩阵或未来结果。来源 bindings 内的 actual 记录是被审声明，不是本审重复取得的实际回执。
源根：/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/core_review_v1。
源 manifest：709 B，4183c5edd29a0b06b685669e8dff5efd36e4fc6194851a7feaecc68f837f88d8。
pure_interior_witness.py：2,204 B、37 行，a6092e2475c3c6ba8e3cc09b0fd270b56faed1a131f8366cf2adcab8d79437bc。

## 1. 确实采用单个原内点

新 verify 把 primary 显式传 None，把唯一 proposal 传作 interior；原 checker 的 input_proposal 仍核 mode=strict_interior、seed、96 个有限规范 binary64 word、原 infinity box 和原偏好/维度合同。
因此原 P 分支不会存在，repair_alpha 和 mixed 第三扫描均不可达。若返回 positive_direction_verified，唯一可用分支为 interior_certified_only；新核再核 alpha 的类型敏感规范分数恰为 0/1，并要求完整 candidate scan 数为 1。
新核不将旧 mixed point 换名字沿用，不复制旧 mixed gap，也不声称选择原内点已自动满足真实端点。
未证正方向时保留原 checker 的完整分类、负行和 None 字段；不预填 positive。原位帽/操作帽、原记录准入、2048 行与 uniform g 包含运算仍由未改 checker 执行。

## 2. 目标和上界没有偷换

原 scan 对全部 1536 hard 行核上端≤0、512 root 行核下端>0，并要求 uniform g 下端>0；本核没有删除任何行或替换为平均行。
primary=None 同时使 upper_bound 的 dual 列表为空；它重新由原 g 的 160 位有理包围形成零乘子有效闭问题上界，不消费旧 primary 的非零乘子或旧目标间隙。
这只是可行参考方向与上界，不证明纯内点使 uniform 目标最优。新 reference_optimality_claimed=False、actual_endpoints_evaluated=False 等范围与协议一致。
后继 RN-even/最多一次向内修正、实际 s 的全行核验、原八步、原五门和固定 epsilon 保存诊断都仍须独立实际完成。

## 3. 来源与失败边界

PINS 对 7103、8207、9301 的固定 bytes/SHA 使用原 strict same；bool/字符串不能冒充整数 seed，额外/缺失 pin 字段不相等。
这个函数不从文件读字节，source_pin 本身不是完整来源证明。其 docstring 明确委托 caller 核真实 whole bytes、原 H/result/API 与 matrix IDs/ORDER；当前小核不能单独作为完整可执行准入。
原 checker 先完整 admit，再检查 proposal 与 matrix seed，失败由 observation 保存。新核的后置检查或 checkpoint 出错也将 complete=False、status=unresolved_incomplete，重新抛出。
fresh observation 的前置条件不符合时在 try 外拒绝；它是调用合同，不是可被当成普通负方向的结果。薄入口须像原 API 保存器一样保留该异常与实际费用。
核心本身没有新增自动重试、fallback、USPS 输入、外部调参或新的 owner。

## 4. 尚待薄入口验证

协议明确新增 3 次全行 reference-check API；原 54 API 后继变 57、完整输出由 63 增为 66。文件上限 64→68 已显式列为新声明，不是本审证明已执行或原上限自然适用。
协议中 3 个 proposal 总字节、流数、读预算和新增包含乘积是后继计划；本审未读取其原件或独立执行费用统计。正式入口仍须核真实 source closure、全部分账和最终输出。
本小核完成后仍为 complete_thin_entry=false。不存在新 actual_H、witness、F64 形成或科学接受结论。
