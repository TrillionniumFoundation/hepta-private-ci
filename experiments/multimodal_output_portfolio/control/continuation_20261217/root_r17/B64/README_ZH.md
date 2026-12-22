# B64：生成、数值状态、证据与执行链逐文件审计

## 可复核结论

固定源码 commit `9b849ab60cb26677831b3fcac409317093e9585e`、tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本批 50 个固定树路径均已正常 full-fetch、逐份完整语义阅读，并核对内容身份：485,878 字节、12,822 行、57 个无缺口读取范围。50 路径对应 48 个不同内容 blob；两对历史开发路径内容相同，已在清单显式列出，不能把它们说成四种不同实现。

43 个必要祖先树按 Git 原始树对象编码重新计算并通过身份核验，50 个选定路径的 blob/字节数绑定全部通过。方法是正常完整递归子树清单重建直接子项，结合 B63 已正常取得的根树和 codex-rs 树；没有用搜索结果片段代替完整源码。三个支持文件只用于 manifest/类型声明对照，额外覆盖记零。此前被消息中断、未 dispatch 的读取没有计覆盖。

ROOT 已正式接收 B63：admission `edf91b4acbef9b7ad6511b92c64bef637d8a8672`，coverage index `b241e1460e604c268df221eb515426f6471d7564`（4,932,504 字节，SHA256 `18fa505b50642973885db8e03eb6f559b4e877c423c226c39c7dadb7ce25b669`），共 3,143 / 12,636 路径。本批与该 index 和 B63 范围的交集均为零。ROOT 接收本批后，候选数量为 3,193 已审、9,443 未审；本 agent 未自行授予正式覆盖，也未宣称全仓完成。尚待分类的 217 项不因本批而消失。

## 证据强度

本批仅做源码审计、标准对象身份核验和纯 JavaScript 的 fixture 结构检查。没有导入/执行项目源码，没有 H 调用、编译、native tests、模型 forward 或训练，没有 commit/ref 修改。十项问题均是 sourceconfirmed，nativeconfirmed 为零。归档研究脚本的问题不能直接写成当前生产故障；静态回归方案也不能写成已通过测试。

## 十项源码问题

| ID | 范围 | 具体问题 | 当前证据 |
| --- | --- | --- | --- |
| B64-01 | HNMF 独立 qualification crate | 根模块已导入 Reference*，三个子模块仍用未定义的旧类型名，存在构建阻塞 | 全部四份源码及 Cargo 入口核实；未编译 |
| B64-02 | HNMF recall | 扩展阶段过滤过期支持边，settling/contradictions 未沿用过滤，独立入选节点之间的旧边仍可贡献 | 路径条件直接可见；待两节点有界回归 |
| B64-03 | 历史 R12 Cell | transition 及梯度直接返回可变缓存，调用者修改会影响后续 predict | 缓存别名/复用链完整可见 |
| B64-04 | 历史数值 kernel | 有限输入只检查符号与 finite；大 log_distance 的 exp 和最终 dtype cast 可产生非有限输出，未校验返回值 | 输入到输出路径核实；未运行数值例 |
| B64-05 | 历史 R19 verifier | NaN 可在 max(previous, error) 聚合中不更新最大值；无统一 all-finite 关卡 | 未声称全部 gates 因此通过；native 本身另有 finite 检查 |
| B64-06 | admission service | 两处目录 open→fsync→close 在 fsync 失败时没有 finally，泄漏 FD | 与 executor 中正确 helper 对照 |
| B64-07 | executor 失败回执 | 启动前先将“可能接触”设为真，prelaunch 异常会被写为 contact/capture performed | 已有 Popen 故障测试未断言该字段 |
| B64-08 | codex-api 上传 | create/finalize 正文读取失败被 unwrap_or_default 吞为空串，丢失原始错误 | 两处生产路径完整读取 |
| B64-09 | rate-limit metadata | 自动发现只看 primary-used-percent，漏掉非默认 secondary-only 家族 | 单家族解析与枚举行为不一致 |
| B64-10 | 历史 audit v1/v2 | Python -O 会删除 identity/freeze/primal/finite 的 assert，而后续仍可填 verified 元数据 | 条件性源码问题；未观察旧运行使用 -O |

FINDINGS.json 给出每一项的完整路径、固定 blob、行范围、触发条件、影响、范围限制、最小修复方向和有界回归方案。次级观察单列，不伪装成已复现故障：上传 finalize 的 30 秒是重试检查窗口；bundle worker 的 poll 后阻塞 recv_bytes 不提供绝对硬截止；目录枚举/历史 dt cache/先分配整行再验长度并不等于全局内存界；paper 字节和句子绑定不证明科学命题语义；部分旧 provider 与 falsey authority 类型问题仍需上游契约。

## 与原研究目标的关系

历史代码确实包含有限 CTMC/native 数值实现、独立参照和逐项误差统计、分段路径/重启/状态一致性测试，以及只变 readout 的训练 fixture。这些进度应保留。读取到的早期 native bridge 输出五个固定数值特征，并不是四模态已训练 encoder；本批没有读取新 raw-encoder bank 的 producer，不对它作覆盖或架构判断。

QVI MANIFEST 的五组 parity 案例明确属于有限全状态数值对照，无任务训练或生产激活。TRAINED_EXPORT 绑定了已有 raw/anchored checkpoint 及导出模型，166 参数/模型，记录历史 Torch float32 accuracy 约 0.7592 / 0.9077；training_executed=false 说的是导出步骤，不能据此否定 checkpoint 先前已受训练。official_test_used=false 也不能改写成官方测试质量证明。

readout fixture 的契约明确 trainable_parameters 为 readout.bias 和 readout.weight，1 个训练 episode、12 个 held episode、7 个物理特征。使用保留十进制 u64 token 的解析方式做静态检查，避免普通 JavaScript Number 丢位：17 组张量的形状/元素数一致，48×10 held rows 的 f64 位模式均有限；9 个 flow 参数与 base 逐位相同，8 个 readout 参数发生改变。这个结果只是结构与身份检查，没有重算 loss、policy 或新训练效果。

从这些证据到 encoder 初值—受控 forward process—全局 NDU/组合优化，仍须分别接收真实 encoder producer、无目标泄露的状态和回报定义、共同参数对 forward/控制策略/utility 的训练链、因果 online policy 与未见数据评估。对象身份、有限网格导数或 readout fixture 不自动证明全局最优或自然人群语义质量；也不能抹去 ROOT 另一证据线已有的 64 次 encoder forward。该依赖图由 ROOT 与其他 agent 独立维护。

## 修复与接收顺序

ROOT 明确安排本批 DEL 后优先完成 B64-01 类型迁移和 B64-02 expired-support 一致过滤。后续将生成精确 before/after blob、最小 diff 和有限 unit regression，交独立 peer 及 ROOT native 验证。本审计包先保留未经修补的固定 base 事实；后续修补不会倒改历史覆盖身份。

全部密码学保护或算法弱点研究明确排除。代码中的签名验证和 hash 仅审其标准库集成、输入/错误/FD 生命周期与功能身份，不分析密码强度或破解方法。