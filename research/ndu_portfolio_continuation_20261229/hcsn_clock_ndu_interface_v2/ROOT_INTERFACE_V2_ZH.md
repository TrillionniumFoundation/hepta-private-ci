# 最新 HCSN 基座与 NDU 输出组合的状态、时钟和编辑接线增量

状态：源码与文档审阅完成；本稿没有新增模型、测试、候选或参考调用。本稿补充已经发布的 CONTROL_ARCHITECTURE_V2_ZH.md V7，避免把早期四维探针当成整个项目的当前能力。固定源码、已有执行记录与接线建议分别标明。

## 1. 本次读取范围与已有成果

本次读取 Library 中 Hepta_HCSN_Stem_Audit_20261230_ZH.md 的当前版本3，并按固定提交核读两个完整README、leased Stem 的完整 model.py，以及该文件在1ca1fefeb8d2adc5b60568a5f84cd629e53ae446中的完整当前版本。报告后半部分按相关架构、编辑与恢复章节读取；没有将100453字节报告中的所有引文都重新执行或独立复算。

[上游基座README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7df9370e0c632f2ddf4288cd02ab5cccf7231c2b/tools/hcsn/leased_stem_20261230/README_ZH.md)保存的基座为两层、宽64、32维显式数值输入、28维读出；实际参数为37380个F32及30个F64记忆参数。完整连续状态包含boundary、ready和theta memory，另有cursor、物理时钟和显式回执槽。这已经超出早期小探针。README也明确：当前第0输入坐标是已经识别的回执，而非从原始文字、声音或图像自动理解出的语义。

[ClockOrgan持久owner说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/30b15bf8799f198027663477703f2a422c3f2a03/tools/hcsn/clock_organ_owner_20261230/README_ZH.md)保留了一次机械运行：116次真实Stem.step返回，包含两次提交前丢弃的计算；连续与恢复路径保留完整回执及状态。该机械运行使用两个各含520个F32参数的cell；它不是37380个F32参数基座的116次运行。这里按上游已保存结果引用，不作为本次NDU会话新运行或新泛化数据。

[本次固定main的model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ca1fefeb8d2adc5b60568a5f84cd629e53ae446/tools/hcsn/leased_stem_20261230/model.py)相比7df9370版本，新增实存F32候选的有限性和更新范数检查，并记录stored_update_norm。实际forward主体未在这次文件差异中改变。不同源码版本仍须按既有runtime身份规则消费，不能因forward公式看似相同就把旧NPZ和旧状态直接视为当前版本已通过。

## 2. encoder初值必须接到完整状态

当前真实入口是
\[
 \mathrm{Stem.step}(x,s,\mathrm{elapsed})\longmapsto
 (\mathrm{outputs},s',\mathrm{features}),
\]
其中x严格为[-1,1]内的32维有限实数。启用exact_receipt时，x_0进一步限制为-1、0、1。返回28维有限读出和用于编辑的features，并没有自动生成文字token、声音波形、图像或视频。

因此自然模态encoder需要交付明确的32维投影/事件协议，而不能只截取一个向量。至少固定原始输入、模态与缺失标记、投影和归一化、回执坐标、encoder版本、流身份及事件次序。输出过程自身的隐藏状态、已生成片段、剩余预算和随机状态仍须加入共同控制状态。

当前State保留core_id、cursor、physical_time、boundary、ready、memory、receipt与receipt_cursor。NDU控制层若只保存boundary，无法正确重放theta记忆、回执与后续动作；若只保存28维读出，也没有证明其是控制充分统计量。状态压缩与统计充分性仍是独立研究事项。

## 3. 内部事件时长与真实等待时间不能混为一个时钟

源码 affine_coefficients 根据time通道和配置计算内部dt，并推进renewal的boundary/ready。step参数elapsed只进入theta衰减和physical_time累计。其关系是
\[
 s^{\rm renewal}_{n+1}=\Psi(x_n,s^{\rm renewal}_n;dt_n),\qquad
 m_{n+1}=e^{-r\,\mathrm{elapsed}_n}m_n+
          (1-e^{-r\,\mathrm{elapsed}_n})\,\Pi b_{n+1}.
\]

这里b_{n+1}表示完整的两层boundary；Π取最新末层的前4个通道，并向15个记忆mode广播，得到与4×15 memory一致的驱动。

因此调用step(elapsed=0)仍执行输入投影、各层renewal、读出，并增加cursor；它不是免费WAIT。把零资源份额映射为这种调用，会改变状态和计算账。

对NDU输出组合，必须分别定义计算事件、物理等待和资源分配：
- 一个实际生成/更新事件调用一次对应原模型推进，并计入完整MAC、宿主操作及状态费用。
- 没有计算事件时，不调用完整step来伪造空闲。若只需体现theta的等待衰减，可以采用经单独验证的惰性时钟累计或独立等待变换。
- 独立等待变换的目标固定点应依据所定义的连续时间驱动；不能默默使用下一个尚未发生事件的boundary。
- 查询如果按现有协议推进一次零输入core，就仍是付费且改变状态的事件，不能按纯只读查询计账。

现有step把整段elapsed的theta更新目标设为本次更新后的boundary。若新系统希望theta在上一事件到下一事件之间使用旧boundary连续演化，必须明确这是另一种时间离散合同，并核对先等待、再事件的顺序；它不是单纯给elapsed字段改名。

Merton式资源控制可以用于这些事件率或推进强度，但必须先写出实际受控生成元。把不同模态的调度概率、最终融合权重、内部dt和真实秒数统一写成同一个a_t，会丢失上述区别。

## 4. 28维读出不能直接充当联合概率或已校准价值

model.py 的读出是实存F32矩阵对features的线性映射，入口只要求结果有限。PRED、CTRL、VERIFY等族名并未附带概率非负、归一化或条件覆盖保证。因此不能把这28个数直接作为TV行概率、质量置信界或NDU value。

可复用的路径是：用明确角色头产生预测参数，再通过单独固定的有界解码/评分和校准合同形成条件联合律。NDU当前已完成的P256叶评分、完整联合行、矩形下界与同点gap可以消费这些合格对象；它们不会自动证明上游预测真实。

本次正在实现的H36图像/声音质量终值仍消费原JointForward与原JointOwner，并固定离线监督范围。这份上游增量不替换其decoder、权重或状态来源，也不把独立模态请求变成共享语义的全模态样本。

## 5. 直接读出编辑与NDU目标更新的接口

现有Stem.edit只修改所选族的四行读出，调用原保护线性求解器，并对实存F32候选重新检查目标残差、保护残差、有限性及更新范数。它可以作为固定特征下的局部编辑入口；没有证明对任意未来任务都保持旧行为。

在同一runtime内，readout替换维持同一core参数，并按实际F32读出重新计算model身份；相同F32字节可以保持同一model ID，包含原样替换或候选落回同一F32表示的情形。core、encoder、backend、exact_receipt或theta谱变化还影响core_id。NDU接线需要分别处理：
- 同core的读出变化：连续状态可能可复用，但旧预测、价值、校准与目标结果必须按新model身份重新核对。
- core或encoder变化：旧state的core_id不再满足原准入，需使用已有完整重放/迁移机制或重新初始化。
- 已锁定预测或待执行动作：不能在同一事件中途换成新读出。旧语义完成后，以新版本开始下一条合法事件链。

runtime_id读取model.py、memory.py、config.py和HIA相关源码内容及运行时信息；本次main已对编辑检查做源码修改。因此跨版本使用旧产物必须核对固定源码与原runtime，或正式生成新身份。本文没有执行当前main加载旧NPZ，不能把源码判断写成已观察到一次加载失败或成功。

## 6. 复用owner和HIA的真实位置

ClockOrgan已有forecast先提交、observe消费锁定预测、完整状态事务保存与幂等重取。相同已提交请求的重取不再次执行core；提交前已发生但回滚的计算仍出现在外部工作账。这些机制适合为NDU的预测器/信念状态提供一致前沿，但其输入、预测和动作语义需要重新绑定。

NDU动作选定、预算预扣、真实生成、状态提交和输出回执仍必须形成共同事件链。两个独立owner各自的事务成功，不能直接推成跨owner或外部设备的原子成功。应复用已有状态所有者与已保存回执，清楚规定哪一层拥有共同预算和待执行动作，避免另建一套看似同名但互不对应的状态。

当前HIA已用于binary64仿射状态更新。上游README明确，指数、矩阵投影、读出、事实规则和事务仍由Python/NumPy/SQLite承担。当前NDU精确区间核则使用P256整数和受限有理算术。二者的精度、失败语义和资源单位不同；“已有HIA模型状态核”不等于“P256 NDU、自然encoder与全部decoder已原生化”。

## 7. 对原目标的下一项可执行收口

| 接口 | 已可复用对象 | 还需完成的具体连接 |
|---|---|---|
| 自然输入到基座 | 数值32入口及完整State | 真实encoder投影、缺失/回执布局、输入与模型身份 |
| HCSN到联合风险 | 角色features和可编辑读出 | 有界预测器、条件联合律、实际质量/费用与校准 |
| NDU到真实动作 | 固定图数值核、完整同点gap、原JointOwner | 同一目标的真实后继估计、动作/预算/回执共同前沿 |
| 连续资源分配 | renewal内部dt和theta物理elapsed | 明确事件率/等待生成元与零资源动作语义 |
| 持续编辑 | 实存F32保护检查及版本化模型 | 新目标下实际消费、未来任务保持和失败回滚成本 |
| HIA执行 | 仿射状态原生核 | 其他算子、自然过程和NDU区间语义的端到端验证 |

本次新增的是最新基座与本任务的准确接口审计。来源中的长期稳定性、机械恢复与有限编辑结果各自保留原条件；它们支持继续实现上述连接，不替代自然多模态生成质量或统一训练收益的实验。
