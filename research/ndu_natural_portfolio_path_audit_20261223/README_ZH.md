# 保存策略的独立逐路径概率核查

本目录只核保存原件中的公共条件图概率。它不导入6f921的 solver、project 或任何 producer、posterior、Torch、NumPy、codec；不执行模型、优化器或新训练。源码/协议冻结、审阅并取得具体执行门之前，没有运行本候选或15项合成资格。

## 1. 与原状态前推不同的计算顺序

原 project 先按公开状态合并访问质量，再将其分配给动作和后继。此 reader 先完全展开每个根、每个动作和每个条件原子，得到每条终端路径的

$$p(\gamma)=\rho(h_0)\prod_j\frac{k(a_j\mid h_j)}{16}\,K(e_j\mid h_j,a_j).$$

展开阶段没有全局 state_mass，也没有复用原前推实现。随后才对所有完整终端路径求和：终端质量按末端key相加，状态访问质量对包含该状态的路径相加，occupancy对包含该状态及所选动作的路径相加。由于每个条件核与策略都精确归一，未来分支的概率和1，所以这三种求和分别等于物理 terminal、visit 和 action law。

所有输入和运算使用标准库 Fraction，未使用浮点 tolerance。核对完整 namespace、每一项保存的 state_mass/occupancy/terminal_mass、全部已有物理指标；baseline另核原 actor counts 和模型保存的 original_projection。每个条件原子都必须出现在展开中。

**这些是保存公共条件图的乘积分解路径，不是原隐藏 occurrence 的逐条轨迹重演。** 多个带私有来源标签的上游原子可以进入同一公共 child；child 应取该公共历史的完整条件后验。每条来流先乘其自身质量，再乘完整 child 核，最后相加。跨原子分解时出现的组合不能改称原模型实际采样过的隐藏轨迹或独立样本。

## 2. 固定作用域与有限界

自然输入仍是a237固定公共图：648个条件来源原子、584个终端来源、64个非终端原子，最多两个决策步，每核最多32原子。最坏展开终端路径数不超过64×(5×32)+584=10824。该界很松，但不依赖尚未读取的实际分组。

每个动作保持正整数计数且总和16。source公共输入字节不可重复分裂为私有决策状态，所有后继必须严格减预算，STOP/最后精修终止。奖励仍由保存的四质量与原完整终端fee核对；这不等于重新解码媒体或重新评估语义质量。

每次CLI只读一个外部SHA封存的图，核baseline与FREE两种保存策略。原三个arm各五图需要十五次完整一图回执，共三十份策略核查。这里不会以一个图成功代表十五图，也不读eval图或新a16 schedule。FREE仍扣原路径fee；本reader不认证最优动作、指数包围或CE gap。

## 3. 上游来源和输出保留

request固定原arm、graph_index0..4及对应train prefix，包含：

~~~json
{
  "schema": "independent-public-path-audit-request-v1",
  "arm": "plain",
  "graph_index": 0,
  "prefix": "train_initial",
  "original_output_root": "ABSOLUTE_ORIGINAL_DIRECTORY",
  "upstream_inputs_sha256": "ORIGINAL_INPUT_SPECIFICATION_SHA256",
  "upstream_gate_exit_code": 0,
  "upstream_process_exit_code": 0,
  "upstream_gate": {"path": "ABSOLUTE_GATE_STDOUT", "bytes": 1, "sha256": "FULL_SHA256"},
  "binding": {"path": "ABSOLUTE_BINDING", "bytes": 1, "sha256": "FULL_SHA256"},
  "model": {"path": "ABSOLUTE_MODEL", "bytes": 1, "sha256": "FULL_SHA256"},
  "baseline": {"path": "ABSOLUTE_BASELINE", "bytes": 1, "sha256": "FULL_SHA256"},
  "free": {"path": "ABSOLUTE_FREE", "bytes": 1, "sha256": "FULL_SHA256"}
}
~~~

示例中所有占位路径、字节数和SHA必须由完整原件替换；exit数值必须来自真实控制回执。request整体另以外部SHA绑定。上游gate原字节必须来自56f8，明确其原七批、五训练图、十份结果的完整完成；本reader不重新执行该gate，也不将保存的exit字段说成新进程证明。caller仍须保留真实原gate/进程回执和完整原目录，不能凭一个 passed=true JSON 替代它们。

四个图文件必须处于原目录的固定graph子目录，其完整bytes/SHA与BINDING描述一致。原模型、checkpoint、原科学ZIP/audit身份亦交叉核对。scope是外部已经准入原件的附加算术审阅，不替代原完整artifact gate或重证posterior构造。

reader输出新建于原目录之外。完整源和全部检查过的原件按原字节复制；输入/源在结束时再次核字节及stat。保留两份全部路径和重算投影，不只输出最大误差或通过计数。

每图非最终化最多24MiB/48次写入，总门32MiB/64次写入，给最终化预留8MiB/16次。每份路径证据最多4MiB。有限预留不保证任意长度异常或存储故障都能完整落盘；任何不完整写入、最终化失败或实际进程非零都不算成功，原目录/部分前缀及完整stdout/stderr均须保留。

AUDIT_CONTENT故意保持passed=false和pending。完成全部实际文件清单后另写TERMINAL；FINALIZATION_FAILURE始终否决残留成功terminal。外层还须核真实exit0、完整manifest及全部原件，不只读取终态中的一个布尔值。

## 4. 手算合成资格

三个状态包括两根和一个公共child。根质量为1/3、2/3；每个根精修都有两原子1/3、2/3且进入同一个child。根计数分别为(12,1,1,1,1)和(1,1,1,1,12)，child为(1,2,3,4,6)。因此child访问质量为

$$\tfrac13\tfrac{15}{16}+\tfrac23\tfrac4{16}=\tfrac{23}{48}.$$

每根有一条STOP终端和八条到child的原子；child有九个终端原子，故总展开2+16×9=146条，折叠后是11个来源终端。各终端都采用固定手写质量(1/2,1/3,2/3,1)，joint G=23/48。baseline深度质量为(25/48,23/128,115/384)，fee=435/2048，净reward=1639/6144。

另一个预定公共表的两根都取STOP计数12、child取text计数12；child质量1/4，fee=195/1024，净reward=887/3072。它故意不宣称最优，用于说明本reader认证概率而非优化器。

资格还改变根的text/image计数却保持进入child的总质量，因此终端law不变、根occupancy改变；reader仍必须拒绝旧occupancy。其余预定失败包括状态质量、terminal来源交换、bool或遗漏policy、核不归一、未知动作、budget cycle、非canonical rational、浮点JSON、外部SHA、费用scope和新输出保全。15项及所有第一次失败原件完整保留；这些都是合成资料，不是实际自然结果或上游数值审计。

这15项只执行 pure model/policy/path reader 与原件/输出 IO 检查，不执行实际CLI的 request、check_bindings 或 run 完整接线。实际CLI目前只有静态源码接线审阅；不能把这15项合成资格称为实际CLI集成已经通过资格。

## 5. 使用接口和限定

~~~python
model = read_model(model_raw, expected_model_sha256)
proof = audit_projection(model, saved_policy, saved_projection, baseline=True)
~~~

真实CLI不开放synthetic入口；allow_synthetic只供明确fixture。4096 bit 门限用于规范的有理数输入、显式调用 bounded 的路径乘积，以及最终编码保存或显式核对的投影 Fraction。fold 和物理指标中的多项求和没有逐次加法的位数门，因此不宣称所有中间算术都受 4096 bit 全域资源上界约束。计算保持精确有理数，不量化或截断；外层时间和完整保留门仍需分别执行，并如实保存超时或失败。

~~~bash
python -B audit_portfolio_paths.py \
  --request SEALED_REQUEST.json \
  --request-sha256 REQUEST_SHA256 \
  --source-manifest-sha256 READER_MANIFEST_SHA256 \
  --output NEW_PRIVATE_DIRECTORY
~~~

完整路径和逐终端标识均是私有研究原件。公开报告可以给源、计数和核验边界，不能因此公开媒体、embedding、逐context输出或私有路径。本文不宣称一般NDU、联合生成训练、共享NN全局最优、BP-free或HIA全模型已完成。
