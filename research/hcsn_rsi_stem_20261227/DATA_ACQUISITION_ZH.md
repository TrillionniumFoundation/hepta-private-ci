# HCSN stem 真实数据取得

2026-12-27，任务目录为 Pocket4 `/home/alex/hcsn_stem49878/data`。所有导出为隔离离线研究，原数据、生产模型及服务不变。

最终包 `stem_observed_combined_v3.npz`：3,843,719 B，SHA256 `d8acf5400b739f02de7d0723c6771e24d84d7e203ad5c9b8cea771ed71cb2293`。完整manifest同名 `.manifest.json`，本地摘要也在本目录。

| 数据 | 窗口 | train / development / test | Value目标 |
|---|---:|---:|---:|
| current100k v1 | 54 | 36 / 9 / 9 | 54 |
| attribution observations v2 | 6,276 | 4,898 / 126 / 1,252 | 0 |
| terminal combined v2 | 389 | 371 / 9 / 9 | 389 |
| 最终 combined v3 | 6,665 | 5,269 / 135 / 1,261 | 389 |

## 来源与校验

观测源为用户既有EUR.USD attribution归档：46个JSONL、44,601,224 B、6,278个独立REQUEST，每个24个有序quote。HEADER全部PAPER域。逐文件稳定性和SHA固定；只提取REQUEST数值history，模型RESPONSE/DECISION不提供训练目标。删除2个跨分区窗口后保留74,072个独立quote时间戳，重复时间戳价格逐项一致。

终值源为335行current100k-consumer冻结文件及54行既有weight-study冻结文件，源SHA依次 `af7158b9400a55e77ded1740195ec42b4d0704f39c99e6b2b2c27c3680e0ab46`、`cfd5d40c9979c5f4a3a4c0b2b14c731ba44663b9e6e3058553cec7feda37aa35`。每行验证settlement、fees、flat-to-flat、exact input、learning eligible、USD与行为绑定Value类；episode/request/command/reward绑定保留。两个producer代次保留，不称同一可执行策略。source自动训练与交易许可为false，本次明确用户指令下只进行隔离研究，不激活原生产自动流程。

## Schema与时间语义

`events_raw[N,24,8]`：bid、ask、mid各自相对窗口首值的bps变化；spread bps；log1p真实dt秒；age秒；仅末点selected side；仅末点action known。无选择信息的观测窗口后两维全零。`next_observation_raw[N,24,4]`是下一quote前四维，末点mask=false。Value仅真实终值episode末点mask=true，单位为报告执行佣金后的roundtrip USD；未知Value不作为零目标。所有quote时间严格递增且不晚于request started，标准化未拟合，runner只可用train拟合。

末点side是动作已知后的条件Value查询信息。quote时间数组不是action可用时间，不能解释成末quote到达瞬间已知未来动作。源command.created_at_ms可作为后续独立Value查询事件的保守可用时刻；冻结reward缺显式settlement observed_at，因此这里只进行回顾性Value拟合。因果next-observation早期位置看不到末点side，末点也没有next-observation目标。

## 分区与独立样本

时间边界沿用v1：1793137239082、1793153231677毫秒。跨界窗口剔除，最终三组时间戳集合交集全部0。335旧终值全部更早，保留v1原9开发和9测试Value样本。v3 source_kind/source_id/source_index/source_partition映射到不可变v2来源。

6,665窗口共159,960事件呈现，仅74,072个独立时间点。精确quote历史唯一6,276，重复389次（5.836%）；事件重复呈现率53.693%。训练组内重叠保留，呈现数不等于独立样本数。next-observation目标153,295次呈现，Value389，action目标0；没有随机标签或样本权重。

54个Value标签此前曝光；335旧标签及其余quote的历史曝光未穷尽，均不是fresh/blind或未来实测。源是IB PAPER观察与纸面执行，不能称现金实盘结果；Value不含融资、税和未报告费用，不提供反事实action value、最优决策、全局NDU或11类Cell的完整监督。

## 交付

`../../tools/hcsn/rsi_stem_20261227/data_export/` 下四个交易数据脚本对应v1、两个v2及v3，可复现固定源检查、导出与合并，拒绝覆盖既有输出。已执行并通过Python语法核查。本地真实v1副本 `/tmp/hcsn_stem49878/data/current100k_stem_retrospective_v1.npz` 可供CPU实验，SHA与Pocket4相同。原始prompt、逐条reward、NPZ和详细provenance保留私有目录，不提交Git。
