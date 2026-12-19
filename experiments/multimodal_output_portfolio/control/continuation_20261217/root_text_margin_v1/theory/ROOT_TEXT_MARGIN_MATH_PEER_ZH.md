# 离散 UTF-8 head margin：最终数学窄审

结论：PASS_STATIC_MATH_IN_REVIEWED_SCOPE。本稿明确假设下未发现需修改的公式或范围错误；不是新模型、求解器或接受门的运行结果。
全文对象 837ef47db7810e74571ea3d55f6ab50ea3945012（235 行／24363 B，SHA256 07309f8b3d1804cb9740a20216a43ca781b27f2a2a9c39449b284ad544a72923）。
原 13 处 delta ffa5da2b8f5af51b96f0db7f0f9494315e811f72 的正反核 fa0b5055b93083644b9b6155daf59d97f6611914 保留；最终再以唯一条件 delta 290ff86a1ce2b42ed8486e624b44bb52126eb2cf 正反逐字恢复 fc08，公式块未改，新核 dfc2a4712a77a4905211e210c79a0ed1fa069f48。
我全文读最终数学稿及 model d04a0e3519fa555361b0de2bdd6708120834cbaa／worker f68d986eab4690f0190275914694321b2f8c6361；本 peer 主范围是数学、实际接口范围和计数，不替代 control 的 solver 源码 peer 或另封的 parent 资源审。

## 凸问题与数值见证

式(2)可行域为有限盒中的闭多面体；非空时存在，平方范数严格凸给唯一解。式(3)的下界/上界乘子符号及互补项正确；多面体法锥不需要额外 Slater 假设。
C=[A;I;−I] 的 Farkas 方向为 Cᵀw=0、w≥0、wᵀr>0，和原不等式方向一致。半径可行性使用原最小值，不把局部 solver 超时变成不可行。
式(4)保持旧 soft 更新与新 head 编辑的交叉项；独立 R=8 不能冒充原 STEP=1/8 的总更新界。
式(5)每槽两类系数范数为 √2‖z‖，先对同槽取最大，再对不相交槽平方相加。相同 z 的相反正 margin 约束确实矛盾。
式(6)满行秩下为等式系统的最小范数解，仍须验证参数盒和半径。它不是原 margin 不等式的最小编辑；实际截断 gelsd rank 或小 residual 也不证明精确实数可行。
式(11)是先在盒上极小化拉格朗日函数得到的 dual 下界，clip 的符号及 λᵀb 项正确；数值 gap 仍须真正有向界。

## 实际 F32、grammar 与有限树

命题二按目标前缀归纳，只比较原 grammar 的全部合法类别，并包含 EOS；严格优势避免有利平局假设。目标只在训练/evaluator 构造约束，不进入 target-free actor。
式(7)用实际系数仍在 [−4,4] 的新增前提，分别界定 34εw、128εx 与两个 kernel 误差。没有把 torch.float32 自动当作已知累加误差界。
F32→整数单位 2^−149 的规格含 subnormal、符号与非有限拒绝；γ=2^−8 对应 2^141，R²=64 对应 2^304。109225 个盒内变化的平方和严格小于 2^321，与字符串保存口径相符。
路径计数 1+6+36=43；8 contexts 的分母为584。numeric 模态只有“先 text 后该模态”的四条路径可能因本次纯 head0 编辑改变，故式(9)的4/73界成立。
static 忽略 feedback 时 numeric 值及 policy/count/费用不变。最终 5.1 另要求旧 checkpoint text μ<43/73；结合新 text μ≥43/73 才推出相对旧点的严格 text 改善。soft text μ=0、其他三 μ 严格改善、全树正常完成等原条件仍保留；真实 CE 相对 soft 不降，不预填实际严格区间门通过。
一般非 static 的反馈、policy 与重新量化不可用根 margin 外推；原完整 CE∧四模态严格门仍是唯一实际接受判断。
同一 F32 格点不保证任意小非零编辑；缺实际邻域、kernel 误差或断点余量，不得把连续局部公式扩成全参数、全反馈或自然总体保证。

## 代码对应和保存范围

实际新源先原 soft step，再临时25槽等式候选，再 F32 盒/合并半径、独立 trial 的实际 root logits/bytes，最后原完整树门。rank/finite/box/radius/margin 的完整返回拒绝与异常/期限向外终止已准确分开。
完整16 proposal需400次 solve；trial最多使新增 initial/head/decode各256次。17024只属于原完整树发射，原 soft surrogate 及本修正的额外工作不能隐藏在它内。
逐锚 hash、payload 与最小 margin 摘要不能重建全部 logits/anchors；未保存完整 soft checkpoint 也不能独立重放相对 soft 的半径或 Gram/KKT。最终稿明确这些限制。
成功修正是有限训练锚的字节条件，仍可能无法通过原四质量或 CE 门；不声称 solver 找到不等式 QP 最优、不声称实现总体收益。
本审阅无 AST/import、候选/数学核运行、H、模型执行或 ref 操作。数学手推与纯原字核不替代未来实际耗时、内存和输出回执。

## 原 peer 的更正记录

原 41bcf5bfc10e5d22d3601448135d87f99dd3c362 没有指出 5.1 缺少旧 checkpoint 的 text 上界。ROOT 后续独审指出这一实际条件缺口，结论有效；仅有 soft μ=0 不能比较新 text μ 与旧点。现稿补上旧 μ<43/73，已独立复核必要的比较方向。旧 peer 保留为历史，由本稿作为最终数学结论；源码不因这条证明修订而改变。
