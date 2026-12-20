# Known-noise 研究完整源码独立复核

静态复核通过，可交 root 发布冻结。本次读取 14 个研究源与 3 个固定依赖；仅 AST/JSON 检查与源码审阅，未导入生产模块、生成 fixture/正式样本、拟合或调用 native。完整 pins 和源码快照见 `FULL_SOURCE_REVIEW.json`、`final-source-at-review/`。

## 已核实的执行边界

入口以标准库核外部 manifest SHA、精确 17 文件闭包、每个字节和固定依赖哈希，再从刚核过的 bytes 编译到新的私有包；不从任意 sys.path 或 pycache 导入项目 helper。阶段结束重新核源码和 INIT 所绑定的库、build、协议。

fit 每 seed 只生成一份干净单步训练集合与四符号流，各 A 共享它；普通方法取真实 native LS 的系数与统计，host 比值仅核验。噪声修正和 IV 函数只接收其声明输入，IV 不接收 A；拟合无评价生成器调用。

seal/evaluate 验证 8 个原拟合 RUN、对应 seed record、32 个 case INDEX、128 个非零参数文件及所有来源。evaluate 先核 root 外部 FIT_SEAL pin，完整恢复并匹配原收据，才运行 data.evaluation。缺失或失败 case 不能进入确认。

每个预测器从共同零初态自由 rollout，下一状态来自自身真实 native 输出。目标只用于评分，没有注入预测隐藏态。相同参数、同库、同输入面板、同初态可复用一次实际预测；完整 alias 保留，重复结果不能当新样本。

主终点仍为 corrected−ordinary：每 seed 内等权平均三个非零 A，再汇总八 seed。IV 仍是预声明次终点；A0、source/zero、HOLD、clip、参数误差与弱矩全部保留。统计使用整数 SSE/Fraction，显示用 float 不参与选择。

## 两处源码缺口已关闭

首次审阅时，评价只在入口核 fit，结束只复核源和 INIT。现 `fit_postcheck` 再次加载外部 FIT_SEAL、32 case 和 8 原 RUN，与内存模型及原 seal 对比；成功路径先通过此门才写最终 INDEX/RESULT。已释放评价的失败路径同样复核，分别保留原错误与复核错误；连失败日志也无法持久化时，以 BaseExceptionGroup 保留全部错误。重复恢复的计数进入同一成本字典。

首次审阅时，score 消费的预测/目标行没有算法计数。现计 attempted/completed calls、rows、两数组坐标读取、误差配对、平方和与绝对值项；alias 不重复 score。loss、A/seed、参数、候选选择、终点均未改变。

native fit/prediction 尝试数与 ns 在 finally 通过 runtime 计数差累计；返回前异常保留 unknown/failed upper bound。教师、输入哈希、host 折叠、ratio、restore、score 与阶段 CPU/wall 分开保存。模拟失败 fixture 的假计时没有混入真实 native 成本。

最终 evaluate/reporting/fixture SHA 分别为 `24b973d2e559286a904085aab85bf7f6fa1e41556ecb20dff626620931363f25`、`326c30e4786b7db79a35980c4444daace503229f953ba9c74c7909da096c4552`、`dc4c77906b1552a9621b44b779f9dde8ee83eed41a918aaa16db38f697563df9`；协议仍为 `24862179ffe42f080af75df64678b1b43f0b7836d966d7e071d56cfb31c79dd7`。

## 尚需实际证据

本报告不是 fixture 或正式研究 PASS。固定夹具、17 源外部冻结、拟合、root 封存、评价与离线复核仍须真实执行。最终 RUN/退出状态及末尾完整性检查是阶段成功依据；不能仅凭 evaluate 内部先写出的 RESULT 判断整个进程成功。

已知噪声方法多得到预置方差信息，IV 是 Python 任意精度 host 原型；二者不继承 128 位 OLS 的原生资格。有限 hash 激励不证明理想 IID，单个已知二维家族也不关闭原宏观新任务 NLL、通用 NDU 或 RSI 的问题。
