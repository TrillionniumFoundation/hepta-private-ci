# Source-only 接口与失败合同

## API 与实际算子

本包新增 tools/hcsn/ndu_initial_state_20261228/，不覆盖任何既有文件。

配置必须是 exact NduProfile，普通数值字段先验有限；非法配置在owner构造前拒绝，不执行模型。
NduProfile(mode, step_cost=1/64, kappa=1/16, temperature=1/8)
InitialStateNduAttempt(model, profile, source_freeze_sha256)
- capture(features, observed) -> 深度分离的 JSON report。
- value() -> 同一图的单个冻结目标 report。
- backward() -> 一次实际 root.backward 的 report。
- gradients() -> 仅完成后、从当时已保存 clone 再复制的 detached 参数梯度。
- report() -> 不输出可重导入 tape；没有 import_logits/import_seed/retry/reset API。

NEW -> CAPTURING -> CAPTURED -> VALUING -> VALUED -> BACKWARD -> CONSUMED。
已进入阶段的异常进入 FAILED，first_error 首次保留；错误后不得 recapture/backward。
不匹配状态的请求只记录有界 rejection 并拒绝，不能恢复旧计算图。
capture 的唯一神经入口是原 InitialStatePortfolio.costs，内部原 enumerate 保留所有参数路径。
实际 module hook 只能观测/保留，不替换任何返回值。

actor 实际输出五件都是 live Tensor。重建 conditional logs 后用原 PATHS 顺序逐字对应原 path_logs。
新 value 不再次调用 encode/refine/decode/log_policy/costs。相同 inputs 不足以代表同一次 tape；对象/version/内容和原模型绑定都核对。

## 参数与源身份

允许原 exact class，dimension 1..4、width12、CPU float64、eval、全部参数 requires_grad、无原有梯度、无 foreign module/parameter hooks、无 buffer。
固定14个 Linear 的名称、输入输出维度、原 forward 函数及6个原模型方法检查。
model.py/upstream model.py/config.py、复用 evidence.py、四个核心文件与后继两个runner都需外部 source freeze 验证；data.py/train.py 仅只读审计输入，不作为新入口。

参数 words = 80W²+12DW+77W+4D+10。
D=4,W=12 时为13046，29个参数 Tensor；上限14000不扩张。
内部状态转换与 readout 全沿原 forward，不新增 initializer 或 actor。
全局 hook/monkey-patch、并发参数写入及任意篡改私有字段不在可信宿主合同内；source digest 不替代权限或物理来源。

## 数据与公共信息

输入 features:[B,4,D]，observed:[B] int64，1<=B<=4，D<=4；CPU float64、有限、abs<=1。
复制前先核固定 shape/dtype/domain；拥有自己的输入副本。
根公共 key 只用 observed modality 和该模态的实际 feature words；重复 key 拒绝。
原始隐藏 target features只参与 terminal assessment，不进入 actor/state 输入。
公开 roots 之间的平均只代表固定有限人口，不认证 iid、真条件律或自然数据代表性。
下一版本若需共同公共根的多 hidden atoms，必须先聚合条件终值再优化，不能简单放宽重复key拒绝。

结构固定21 stopped prefixes、5决策节点、25合法动作行、20 refine边、16深度2 forced stops。
每个原 stop cost=MSE+step_cost*depth 减一次；不能再在 flow 外减相同fee。
κ是本新数学profile声明值，既不是 neural dt，也不是原owner的真实elapsed time。
待接真实媒体/物理服务时，完整prepay/等待/信息披露/费用/unknown/ACK必须走原owner；本模块不为它们制造凭据。

## 数值与微分

costs 的每一项必须位于[0,4]；否则保留原costs返回并拒绝。Phi/每节点结果也查[-4,0]。
无 clamp、重标定、模型参数替换或自动重试。
policy 是原条件actor law；normalized_bellman 是另一个冻结的 soft inner-control 目标。
S 的 actor.weight/bias 没有路径，允许且要求 None；未观测 encoder 模块也允许 None。
零数值梯度与无路径的 None 不混淆。
完整归一化概率的 softmax/logit 导数由实际图保留；第一profile physical P=1、κ/fee固定。
general physical P/dκ、active-set JVP、媒体assessor VJP不在当前执行API内。

所有导数是实际浮点Tensor程序的AD语义。原channels的clamp/where、near-gap分支保持原字。
不把 ordinary AD、实数连续扩展、原生量化参数导数互相替代。
float scalar oracle只独立核全局种子，再使用同一原body AD；不以其匹配证明body解析正确或 interval enclosure。

## 真实返回、清理与错误

costs 返回元组先留在owner再核shape/调用数；actor每次返回先保存原Tensor后记录pin。
forward/postcheck失败仍保留实际参数、输入、hook计数、返回与已有actor前缀。
所有已安装hook逐一remove；清理错误单独记录，不能覆盖原primary异常。无primary时首个清理错误作为first_error。
value 的 terminal、部分values/action_values/weights保存在owner容器中；node_prefix仅标记已完成节点。
backward发生异常时不吞panic/异常；finally逐参数保留已产生梯度clone及pin。
每个观察/清理异常分别保留；不因一个观察失败跳过后续参数。
无primary且观察失败则该错误使attempt失败；已有primary则原异常继续传播。
外部report是深度JSON副本；改report不能改源绑定、profile、first_error或retained graph。

## 工作上限与资格缺口

每个B<=4的capture最多114个Linear调用，安装/移除各28个hook；原神经schedule的method计数是源级推导，Linear attempts/completions是实际观察口。
固定B4新计划每capture：encoder4、initializer1、actor5、rates20、readouts84。
后续目标运算还含5次conditional log_softmax、path重建、至多21个值节点与所有source/metadata读。它们不是免费工作，只是不另算神经forward。
source级计数不是autograd峰值内存证明，不继承native EpisodeCounter/200M。
本后继保留429e四模块原字，另冻结validation_support.py与validate.py的单次函数入口及完整INPUT。没有H请求或环境安装/下载请求，也未获准运行。VALIDATION_PLAN的6init/6F/4B由新runner逐attempt/completed观察；仍须Root全读并另绑实际CPU环境、新独占目录和外层硬限额。RUNNER_PROTOCOL_ZH.md明确首错/失败snapshot、134预声明断言和候选增量允许非正。
任何将来成功只资格此小特征profile，不能称全基础模型训练、真实四模态媒体生成、真实law识别或最优参数收敛。
