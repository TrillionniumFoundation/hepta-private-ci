# 固定四轮风险 partition 训练：唯一执行协议

状态：未 AST/import/RNG/候选运行；这是预先固定的合成有限训练子问题。
目录建议：experiments/multimodal_output_portfolio/control/continuation_20261217/partition_gradient_gate/
Git只存未引用blob；ROOT独占实际首跑与ref。已有实验/原件不变。

## 1. 冻结来源与计划输入

| 文件 | Git blob | bytes | SHA256 |
|---|---|---:|---|
| train_partition_gate.py | c197d97c57e81414aa15bcdaf1f32fe34feb5bf4 | 12718 | 7a53aa07b5aa3e143400506bcb55cc7eaeebf8145ab2f66b89a38ff60db278b4 |
| PARTITION_GRADIENT_GATE_ZH.md | 463857c6d2a48bcfbf51648a1039dea874fc75db | 8173 | 3f33379545dbf8e88ad3847f3f16f040d28abdadadffa386c08e526dc7fc2c00 |

除两份冻结源外没有外部数据依赖；执行依赖 Python3 stdlib。
主入口实际只执行第一份279行源码；Markdown证明不是执行依赖。
本例明确固定费用0、η=ln2、两阶段共享独立Bernoulli p、路径R∈{0,2}；不声称自然生成law。
没有driver/score学习、tensor、encoder、CDF/LP、native/VM或旧门调用。

## 2. 唯一执行命令

在新source目录工作，run_01必须不存在；父层先核本页两份输入原字节。
推荐Python绝对路径由ROOT选定并保存，不自行安装新解释器。

python3 -I -B train_partition_gate.py --out run_01 --expected-source-sha256 7a53aa07b5aa3e143400506bcb55cc7eaeebf8145ab2f66b89a38ff60db278b4

不接受自选N、seed、epsilon、初始p、轮数或学习率。
不得把超时、拒绝、负收益或hold当作理由换seed重跑。
子进程若被强杀或抛异常，此次执行失败保留；不补造剩余轮次。

## 3. 首跑前资源合同

父启动唯一子进程，1CPU affinity，CPU软8/硬9秒，whole12秒。
设置RLIMIT_AS=134217728，RLIMIT_CORE=0，单文件FSIZE≤262144；含父回执／日志的新输出总额≤262144。
whole包括启动、import、module/source hash、采样、Fraction、序列化和父验收；清理另最多2秒且不扩大成功期限。
子源码不自行宣称已设置这些限制；parent receipt须记录实际rlimit/affinity/exit/signal/wall/CPU/peakRSS/group清理。
AS是虚拟地址空间限制，非硬RSS隔离；记录RSS观察值，不把它等同AS。
本例无Torch或子孙进程，但父仍要核组消失；不依赖源码没有显式spawn就宣称回收。
Python的randrange内部拒绝可能消耗可变次数；8/9秒是验收门，未从静态计数证明一定能完成。

## 4. 固定工作量与决策

p0=1/4；4轮，每轮N=65536；seeds为17001、17002、17003、17004；epsilon=1/8；L=3。
每条路径调用两次randrange(p.denominator)，用严格整数比较与p.numerator产生两action。
计数顺序00、01、10、11；每轮恰好65536完整路径、131072次已返回公开调用。
共262144路径／524288公开调用；MT内部随机字数未知，不能以公开调用数替代。
Fraction只在四计数汇总和gate时使用；全部采样参数／梯度／候选／margin／提交策略保存原精确分数。
只当−ĝd−epsilon|d|−3d²/2严格>0才提交；等0也hold。
hold之后仍执行余下固定轮数；没有optional stop、补样或事后筛选。
每轮决策固定后才算真实多项式Z/Z′，这些值不决定本轮或下一轮提交p。
所有四轮后再核事前固定的非随机计数反例；不是第五个抽样cohort。

## 5. 输出与失败

子只写run_01/rounds.jsonl与run_01/summary.json，分别≤196608B／65536B；父最终另核含其日志／回执的总256KiB门。
这两个子文件上界不是已测尺寸，也没有承诺同时取满仍能容纳父元数据；原件实际超总额就失败保留，不抬限。
每个完整round保留两份完整RNG状态与hash、实际seed、原counts、exact梯度/候选/gate/p，以及决策后审计。
完整行write+flush后才进入completed_rounds；报告另存该行bytes/SHA256。
普通异常保留pending_round及当前RNG、半路径／已返回调用计数；已有原行不会重写。
OS强杀不保证最后内存／缓冲区；父保留全部实际可读前缀、stdout/stderr和资源终态。
若summary发布超限或出错，不能靠截断精确分数伪装成功；父以实际异常/缺失判失败。
需要父独立核：4行JSONL、顺序seed、每行counts和N、2N公开calls、提交p链、源前后SHA及两个文件总额。
父不重新采样，也不重放旧例；真Z和gate可由保存原分数独立核查。
源报告module路径/hash仅属实际实现身份，不证明PRNG为IID或自然采样同law。

## 6. 结果解释固定

complete=true是完整执行状态，不等于所有策略都严格改善。
update_accepted仅是当轮误差门；candidate_accepted=false、production_authority=false恒保留。
all_four_simulated_error_events与all_accepted_steps_actual_improvement按全部4轮另报；False不得删去。
若误差事件成立，已接受步由精确二次式保证改善；概率8e^−8要求真正条件IID，而不由固定PRNG推出。
源码不计算CE浮点log；partition的精确下降足以说明本合成fixed-η目标同序上升。
class optimum Z=5/8是共享独立p类；历史可适应策略Z=1/4属于更大类，不称本轮达到完整反馈最优。
结果不能外推为大模型/NDU一般driver训练、天然IID置信、无误差自然闭环改进或BP替代。
当前未观察任何seed结果，验收不预置“至少接受一步”或“最终p必须等于1/2”的事后目标。
