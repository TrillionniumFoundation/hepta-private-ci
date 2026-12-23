# 批内共享正确文本图像：固定兼容资格

本资格只检验已发布共享子表达式的实现，保持原联合质量、完整路径费用、midpoint_q_integrand 的 p-score 部分梯度。原三fit、V2完整均值资格与旧九fit不重跑。没有优化器更新、全树前向、新数据或新统计样本。

## 固定案例与输入

- 8个合法forced布局 × 初始8207和已保存STEP600_8207，共16对；每对2输入行（旧训练数组索引357、8）、4lane。布局覆盖无T、单T、四T同初始token、不同初始token、混合行、正确TI、错误TI和union行号空洞。
- 另外2对分别重放原7103第1步和8207第421步；后者从MATCHED_BUDGET的420步闭合状态开始。32行和格点cells、采样RNG前后、route/token/leaf/实际部署费用均与原draw记录相等。
- 总18对、旧新合计768条selected路径、18×22=396个完整参数张量比较。每对独立构造两套模型/critic图，分别恢复同一保存参数、固定buffer、batch游标和RNG；不共享跨实现的有梯度中间量。
- 11个固定输入：原data/generator/actor；INITIAL_7103、INITIAL_8207、STEP600_8207、MATCHED_8207；后两状态的GLOBAL_RNG；原7103和8207的完整draws.gz。逐字节来源见私有SOURCE_BINDINGS_DRAFT，正式freeze记录完整bytes/SHA。
- forced正确/错误token是明确的合法历史夹具；它不声称从目标盲分布自然抽出。实际两回放仍只向draw_batch传公开输入与保存RNG，target/label只在随后评分/信用阶段进入。

## 对照和费用

选中路径全部字段、参数初态、语义uniforms、RNG和原调用序列逐字节比较。CF的actor仍使用原lane和T概率；其特征、logp、Q计数、detached质量与完整9568/14496费用逐字节比较。新图像值及reward、逐样本model/critic surrogate、scalar loss按固定atol=2e-9、rtol=2e-7比较。

18个模型参数分别对model_loss求导，4个critic参数分别对critic_loss求导；共享图像对encoder、draft image与image_refiner的全部链保留。未连接分量显式记名并填零作对照，旧新连接性一致。梯度容差同上，不随结果调整；所有张量原值、误差及末位不等数保存。数学共享函数恒等式不等于任意批形GEMM的F64逐字恒等，也不保证600步Adam轨迹相等。

Work的returned/attempted Linear库存及critic两层实际hook逐项核验。旧CF=5216N，新CF=288N+4928M，actor按lane不合并；M是本batch参与T的公共行号union，非按内容合并不同输入行。无T时零CF图像调用。两实现全部前向（含critic）上界12,595,200 MAC；实际值按调用记录报告。后向MAC未知。计时包括相应检查/hook开销，不作吞吐基准。

## 保存与失败

科学源码导入前由冻结目录门验证16源、11输入和非链接闭包；使用-I -B且禁止-O。PLAN从固定AST字面生成freeze，任何身份或范围变化直接拒绝。CPU单线程，复用已成功的Python3.14.4/Torch2.14.0+cpu/NumPy2.3.5固定环境。

成功科学输出为cases下18份JSON+18份NPZ、IDENTITY_BEFORE、IDENTITY_AFTER、RESULT，共39 payload，加自排除MANIFEST。每份NPZ保存原/新所有路径、CF、参数、梯度和RNG；JSON保留每项误差、位差、库存及计时。跨实现首失败即停止，保存当前partial、已有完整案例、FAILED和真实stderr；若失败在模型/路径创建早期，尚未获得的调用库存记为未知，不冒称已完整收齐。

整体通过须真实科学进程exit0、39成员完整且全部身份未变、18/396/768闭合，并另有外层真实wait0、ECHILD及上游工具实际成功；内部passed不是外部退出的替代。外层持有的进程组清理、超时和日志异常继续沿用已审机制；I/O不宣称绝对实时上限。

通过后才推进预先固定的三个共享训练fit。原未共享三fit及旧iid_zero保存结果继续作对照，不重跑、不选seed；同前向预算内的最后闭合状态与600步端点并列，所有负差、实际索引/图管理开销和费用都保留。
