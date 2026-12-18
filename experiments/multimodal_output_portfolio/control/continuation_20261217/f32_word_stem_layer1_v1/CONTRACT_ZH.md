# F32 原字 → Q24 → 冻结 MultimodalStem：第 1 层合同

本阶段是可调用的纯数值生产模块候选，未编译、AST、测试或运行。没有新 producer owner、daemon、模型调用或授权接线。
固定实际基线 90461558908c08db66fb93974956cbeab662ed1d / tree 1f479d5eff653b7ff6ef180abd5c26908280cdcd。
正常 compare 确认 ca42→fce247 仅工程门，fce247→该基线仅两次研究/原件提交；Neuron 产品源未变。
唯一旧源修改为 lib.rs 的私有 module 与显式 exports；新增 core/test 两个文件，不改原 stem、runtime、cfg 或权限。

## 输入、profile 与实际调用

F32WordStemProfileV1 只能接收已有构造器验证过的 MultimodalStemProjectionV1，要求四个不同 manifest id，各 768→4。
顺序语义为 text/image/audio/video；每个 present 的 modality id 必须等于其冻结 slot，不能按值相似交换位置。
没有默认 projector、随机权重、校准值或自动生产启用；调用方必须提供真实冻结参数。测试参数只存在于测试 fixture。
每槽为 Missing 或 Present；Present 保完整 Arc<[u32;768]>、Raw/Unit 标签、非零 source/producer digest。
标签和两个 digest 是声明事实，既不证明模型/媒体实际执行，也不验证 unit norm；内容哈希不是 producer 签名。
四槽有类型级长度，原字数最多3072；StableId 原上限128 B。Missing 无隐藏 words 或虚构来源。
project() 借用输入，失败时调用方仍拥有原件，返回原数值/形状错误；不伪造成功或成本 receipt。

## 精确数值语义

quantize_f32_word_q24_v1 只拆 IEEE-754 binary32 u32 位，不计算浮点或调用 libm。
先拒绝 NaN/Inf 以及原实数超出 [-8,8]，再 nearest-ties-even 舍入至 scale 2^24；不 clamp。
正负零和 subnormal 数值均映成0，但原始字包括符号/低位完整保留在新 binding 中。
normal significand 为23位尾数加隐含位，x·2^24 = sign·significand·2^(exponent−126)。
合法指数≤130；指数<102严格低于半单位，其余只需≤24位右移或≤4位左移，不做无界整数运算。
输入量化后真实调用一次原 MultimodalStemProjectionV1::project，不另实现一份投影。
原 stem 的 i128 累加、一次向零除法、[-8,8] 输出拒绝、缺失槽零向量及末四位 mask 语义全部保留。
最终20维：16个仿射输出＋4个缺失位，0=present，2^24=missing；Missing 不加 bias；全 missing 拒绝。
若 q=2^-24，对合法被接受输出，相对相同冻结 Q24 权重作用于原 F32 实数，逐行误差≤q+(q/2)Σ|Aji|。
此界只覆盖该数值变换，不是生产校准/OOD、完整物理内存、一般 NDU 或自然任务误差界。
20维仿射/mask profile 与原 typed16 F32/tanh 神经初值不是同一算子；本包不主张二者等价。
原 runtime/neuron_feature 的512 cap、shared/stem 的4096 cap均未改变。

## 私有只读结果及身份

输出字段私有，无 Default/Deserialize/公共 DTO 构造器，只能经真实量化及 stem 成功调用形成。
完整 frozen profile 和原 slots/words 由不可变 Arc 保留；getter 只借用。调用方随后 Arc::make_mut 修改自己的副本不改变结果。
profile digest 绑定明确舍入/slot/shape 版本与原 manifest；原 manifest 经真实 projector 构造器绑定 generation、id、全部权重和 bias。
word_input_digest 对 index、长度前缀 id、present tag、Raw/Unit、source/producer 和全部 u32 big-endian 原字逐项哈希。
旧 stem source_digest 仍只代表量化后的数值；新 result_digest 同时绑定 profile、原字 binding 和实际 stem digest，避免同Q24值吞掉原件身份差异。
authority 恒为原 DENY_ALL；没有 grants、receipt 认证、owner activation、持久账本或 runtime prepare/commit 的隐式升级。
真正 producer 接线、失败/unknown 成本持久化、clock/budget/innovation、校准及受权 runtime 消费仍待后续阶段。

## 必要工程验收（未执行）

七个测试叶覆盖正负 halfway/邻点/边界、非有限与超界、实际负向零投影、missing bias/mask、全缺失拒绝、身份替换、Arc保留及原输出超界。
测试使用真实 ModalityProjectorV1/MultimodalStemProjectionV1 构造器及投影；没有复制算法作比较 oracle，也不把测试 fixture 当生产权重。
遵循原 pretty_assertions 依赖及独立 *_tests.rs；后续需 ROOT 对固定源执行正常 whole hepta-neuron test→fix→fmt，保留原前后像。
现有所有已通过 CI 绑定旧源码，不能作为本候选通过证据；本稿没有运行任何候选或修改 ref。
