# HCSN RSI stem：三档事件／状态基座与权重编辑

本目录实现面向Hepta neuron／cell的共享事件基座。完整参数档位为100,780,041、503,599,113、996,582,409；输入条件化phase-type renewal主体（继承Erlang通道）、完整latent、typed角色头、可恢复局部编辑和实际权重制品均有独立来源绑定。当前角色与质量请读[审计总报告](../../../research/hcsn_rsi_stem_20261227/HCSN_Stem_Architecture_Audit_20261227_ZH.md)和[完整运行索引](../../../research/hcsn_rsi_stem_20261227/RUN_INDEX_stage64_128_192.json)、[实际模型索引](../../../research/hcsn_rsi_stem_20261227/MODEL_ARTIFACT_INDEX.json)。

## 模块

| 路径 | 功能 |
|---|---|
| `config.py`、`model.py` | 真实参数清单、输入条件化两状态流、scan、完整共享stem |
| `weight_edit_train.py`、`guarded_edit.py` | 显式局部目标、分列ridge、完整前向接受、固定TRAIN回放、rollback |
| `campaign_data.py`、`train_stem_campaign.py` | 真实24×8事件窗口、mask、train-only归一化、恢复、best／last |
| `evaluate_frozen_campaign.py` | 固定协议后的全分区评价，无训练更新 |
| `shared_latent_runtime.py`、`runtime_contract.py` | 完整D维Q24接口、scope／generation／profile绑定和typed输出 |
| `prediction_residual_phase/` | 原始观测旁路、FP32增量读出、同初值主体控制 |
| `prediction_residual_scale_extension/` | 完整500M成对证据、1B已完成部分和精确恢复来源 |
| `worker_cost_phase/` | 16维事前metadata、条件耗时／退出读出、三尺度初始主体控制 |
| `stem_bundle/` | 一份blocks存储、两个领域前端／头、原运行器数值等价 |
| `parent_parameter_audit/` | 指定step64父容器对真实step0的逐张量净变化；100M用last64，500M／1B用best64 |
| `worker_prospective_eval/` | 冻结100M与metadata的未来观测离线评分 |
| `worker_retrospective_eval/` | 六臂历史TEST的源／模型绑定、事前冻结、cohort与完整指标 |

动态状态FP32、当前主矩阵BF16；角色读出按各自合同。训练器无autograd／跨层BP／BPTT，使用显式局部导数与一步条件敏感度。源码中的可选语言wrapper没有用于本轮三档真实训练。Torch／NumPy及实际设备profile必须与回执对应，修改冻结源须另建阶段。

## 首轮完整训练与恢复

在当前目录、已取得授权数据的计算主机上，以下命令创建一个独立100M运行；0.5B／1B用各自scale和独立output。

```bash
python train_stem_campaign.py \
  --scale 0.1B \
  --dataset /home/alex/hcsn_stem49878/data/stem_observed_combined_v3.npz \
  --output /home/alex/hcsn_stem49878/runs/reproduction_0p1b \
  --steps 64 --batch-size 2 --eval-batch-size 4 \
  --column-block 256 --blocks-per-step 2 \
  --dtype bfloat16 --device cuda --seed 49878 --eval-every 16 \
  --guard --guard-episodes 4 --terminal-fraction .5 --save-best --arm all
```

`--steps`为累计尝试数；用相同输出和所有合同，添加`--resume /path/to/last.pt`并增加累计steps。`all`编辑input／body／heads；`head`只编辑heads；`body`冻结input／heads。相同候选数不是相同实际计算预算。已选best64与后续last分别归档。

固定test协议位于研究目录，原数据路径和源身份须保持一致：

```bash
python evaluate_frozen_campaign.py \
  --protocol /home/alex/hcsn_stem49878/EVALUATION_PROTOCOL_v1.json \
  --output /path/to/new_evaluation_result.json
```

重放已公开test不能再称新的盲测。该评价器独立于训练器的`--test`，按协议指定的checkpoint执行。

## 角色编辑与完整共享

价格增量阶段的协议与CLI见[说明](prediction_residual_phase/../../../../research/hcsn_rsi_stem_20261227/prediction_residual_phase/README_ZH.md)。worker最初四源保持冻结；500M／1B采用后续[候选资格门与控制扩展](worker_cost_phase/README_EXTENSIONS_V1.md)。1B另有已冻结的[TRAIN-only PCG候选资格扩展](worker_cost_phase/README_SOLVER_EXTENSION_V1.md)，真实新fit尚待执行。两种新schema不能resume旧报价训练器，主体、前端、读出分别记录改动量。

把同一父主体的两个已完成角色合为一份shared stem：

```bash
python stem_bundle/bundle.py \
  --market /path/to/residual_model.pt --market-sha256 MARKET_SHA256 \
  --worker /path/to/worker_cost_model.pt --worker-sha256 WORKER_SHA256 \
  --source /path/to/rsi_stem_20261227 \
  --output /path/to/new_shared_stem.pt --cpu-threads 2
```

SHA占位符必须换成已完成回执中的完整值。构建拒绝已有输出，并验证两边每个core张量与全部声明来源。随后用`stem_bundle/qualify_bundle.py --help`所列参数对真实制品作原运行器对照；其数值fixture不能算质量数据。加载API见[共享说明](stem_bundle/README_ZH.md)。同一领域事件可多头共享一次前向，不同领域输入仍各自前向，动态状态不互串。

## 验收与证据

不把meta参数计数、小模型fixture、特征采集或权重写入当foundation质量完成。首轮预测未击败persistence；当前增量、worker与初始主体／metadata／lag基线均如实保留。缺少监督的action／uncertainty／confidence不产生虚假输出。当前wrapper为advisory，生产owner admission、journal、原生HIA大矩阵后端与通用RSI能力另行验收。

私人逐执行、逐奖励数据及GB级权重留在原host；Git包含源码、协议、聚合结果与制品身份。请按schema、完整SHA、normalization、dtype、设备和chunk profile加载，不以相同参数规模推断制品互换。
