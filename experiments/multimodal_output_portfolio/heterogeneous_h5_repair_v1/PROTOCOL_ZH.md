# H5 独立参考修复：一次补充资格协议

## 冻结对象

从源 V2 blob 3b3ee4562d32d36d2e6f332e097fc1a76345976e 继承全部9源，唯一旧源改动是 reference.py 的 Oracle.root；另加 supplement.py。原 AFW、profile、完整目标/梯度、threshold、SLSQP/629顶点 body、配置、证据 writer 全文不变。patch 和 before 原文完整保存。

固定4个已结束 actual 文件为 RESULT、H5 qualification、H5 candidate、H5 oracle，所有 bytes/SHA256/Git ID 在新 SOURCE_FREEZE.inputs 中。它们保留原失败、已有 prefix 和实际成本，均为只读输入。supplement 核原9 case/242 checks/240 pass/2 Brent failure、原 candidate accepted 及两种实际第一查询策略等于旧 SLSQP_STARTS。这里的历史数字由保存原件读取，不由重新执行建立。

## 唯一新科学入口

固定模块 heterogeneous_control.supplement。只重做已明确失败且经版本化修复的两个 H5 SLSQP 比较，分别用原零策略与原 interior 策略。它们是新参考修复入口，不冒充原 job 的继续执行或原结果重标。没有 AFW、finite difference、seam、阈值或其他 profile 重跑；模型/encoder/媒体/训练均为0。

原价格/完整八事件 law/非线性 H/完整20维目标与约束、两个初值、SLSQP ftol=1e-13、maxiter=100、每 start 最多384目标调用不变。原Oracle值总帽900保留；新精确上界最多2*384=768次完整值、最多3840次H根、每根100 residual求值门；原 xtol=1e-14、rtol=4eps、Brent maxiter96不变。独立629顶点支撑只在各自完整成功的最终点求一次，最多2次。

原已保存 candidate final 仅作为比较对象，其 value/完整 policy/历史 gradient/raw计数被 pin 绑定并原样留存；本补充不重新调用 candidate.full/solve/reduced，也不重算原独立 candidate_final 或120项有限差分。新的20维参考最终梯度由实际 SLSQP 同一独立 evaluator 产生，用于完整 Γ 检查。

## 接受与失败

对每个 start：complete、optimizer_success、原可行性容差3e-10、Γ范围[-3e-10,8e-6]、与原保存 candidate value 的差绝对值<=3e-8，完全沿用原门。所有负比较保留。第一项科学比较不通过时，第二个仍按固定菜单执行；不是根据结果选新的 start。I/O 或绑定异常停止尚未开始的科学后继，已有 first_error 与 cleanup 分存。Oracle内部失败保该根已做的 residual 查询、counts、rhs/bracket/端点观测，不重新计算失败根。

新 RESULT.complete 只表示固定2个比较 case 的程序收口；passed 才表示它们全部门与前后身份通过。无论结果如何，原 RESULT.passed=false 和两个原 Brent failure 均不改写。报告应并列原一次9-case结果和本次2-start补充，不能将原历史伪造为一次全通过。

## 生命周期与归档

只由 Root 在新私有 root/key 唯一派发。固定已资格 ROG /usr/bin/python3.14，-I -B，NumPy2.3.5/SciPy1.16.3，不安装或回退。一个 fresh child，一次 runpy。480秒科学门从 supplement.main 的 started 开始；前导入由外层600秒覆盖，不能称内门覆盖它们。CPU100%、2GiB；原每文件16MiB与总输出96MiB上限不提高。达到原预算即保留失败，不换 key 自动重试。

源码10件、freeze、4份已保存 actual 都须在外层部署后逐字读回并前后物理身份一致。新目录不读取旧在用工作树，不写原源或 actual。6个正常科学文件固定为 INTENT.json、BINDING.json、H5.slsqp0.json、H5.slsqp1.json、H5.oracle.json、RESULT.json；另收原 child stdout/stderr、launcher/outer receipt与固定输入来源。有限 allowlist 压缩归档同时包括失败产物，不只保存成功项。

当前交付只完成源编写、AST解析和保存字节/原件比较；0候选import、0参考/优化入口、0H。新实际请求须在 Root 全文接受后由 Root 唯一派发。
