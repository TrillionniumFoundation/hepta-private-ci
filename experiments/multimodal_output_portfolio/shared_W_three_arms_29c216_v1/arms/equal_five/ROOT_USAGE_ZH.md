> 本修版仅适配 V5 F/R 执行身份与新 namespace；准备仍是 V4 的真实成功原件。本轮没有新候选/模型/词核/目标/H执行。数学、费用、步长、资源与原质量门不变。旧来源及证明里的部署说明属于其历史版本，当前接线以 `V5_ADAPTATION_ZH.md` 和新模板为准。

# 根独占的实际执行步骤

本包尚未运行。source-only核查和同行不能代替两个新normal的实际准入。

## 1. 先完成真实前置

同一 baseline 必须具有两个原W fresh F、一次原 `same_point_v1r1` 真N2和十个同点 R。J两R可以先完成，但本固定五列提案不能以缺失的H列补零。root须先保存每个actual normal的四原件、完整archive/typed报告及真实源身份。

本包完整继承MF58b6…，F/R provider固定DesktopV5 MF08d556…。任何后续provider源码或实际baseline变更都需要另版，不在模板中任意放行。

## 2. 单独安装新源

解开本包完整 `SOURCE_ORIGINALS.zip` 到新canonical source根；核每成员bytes/SHA、完整MF、无未列Python、regular single-link文件。旧 same-point、GC、F/R source和实际输出保持原字。新源码根可迁移，实际provider根必须是新DesktopV5的真实source根；准备环境仍是原V4。

推荐新根：`/home/qian-qi/HeptaRuntimeTasks/ndu-shared-projection-endpoint-29c21622-v1r3`，源为其 `source_package`。output必须事前不存在，分为 `project_once_v1`、`trial_once_v1`；不把源目录当输出根。

## 3. project 真实 binding

从 `metadata/PROJECT_BINDING.template.json` 在源根外填actual文件。所有null/false是未准入，不是“可直接运行的成功占位”。

- `baseline`：原 point 的 RESULT、完整INDEX、BINDING和evidence根。BINDING wholeSHA必须等于原run identity。
- `stage_input.replays`：按J/H_T/H_I/H_A/H_V、row0/row1填十份原完整store、journalbytes/SHA、gradient_reference。
- `stage_input.preparation`：原DesktopV4完整真实准备binding，含request/start/status/logs四原件和report/inventory/receipt/archive。
- `root_review.actual_origin_records`：完整source、actual normal、全档及资源准入的已存在小原件；不得前瞻绑定将来archive。

root review 的 `input_identity` 是binding去掉`root_review`字段后，`json.dumps(sort_keys=True,separators=(',',':'),allow_nan=False)` 的ASCII bytes SHA256。review写入后回填其descriptor，再计算actual binding wholeSHA；这样没有输出/来源SHA循环。

使用原DesktopV4 prepared Python，独立新normal执行：

```text
<prepared-python> -I -B -u <new-root>/source/run_once.py
  --stage project --root <new-root> --source-sha <new-MF-SHA>
  --binding <actual-project-binding> --binding-sha <whole-binding-SHA>
  --output <new-project-output>
```

入口在`-I`下自行只引入其真实source目录，再按固定MF准入继承源；不修改原provider import或unit_config。normal模板字段来自现有desktop CLI schema，资源3300s/16GiB/1CPU必须实际支持；模板本身不授权H。

## 4. project读回后才允许trial

root独立核完整normal、receipt、source before/after、所有typed返回/完整archive，以及五次原aggregate/十R来源、W完整词、八Linear/八pool和两个新tickets。若`NO_WORD_CHANGE`则结束此固定候选，无trial；若失败则保留失败，不重跑旧key。

新ticket schema与旧fresh-F不同，不能送给原`ep_entry`/R验证器。它们只能由本版trial的新边界接受。后续想对新W求梯度，需要另外定义真正同点新反向，不得把旧R票据换W。

## 5. trial 真实 binding及正常请求

从 `metadata/TRIAL_BINDING.template.json` 填入project RESULT、两个ticket和完整候选W；加同一原观察/58数组checkpoint、当前NDU环境、native实际binding/完整binary与已实际成功的R2资格原件。只允许原旧export paths relocation，bytes/SHA不变。

`current_environment` 的完整声明必须与baseline相同；其Python/NumPy/module文件仍实际核查。该进程不得导入Torch。准备环境Python不是默认强制的trial解释器：root必须选择原NDU baseline真正使用且当前核同的解释器，模板因此保留null。

新normal入口同上但`--stage trial`，资源4800s/3GiB/1CPU。project不调度trial。本次只生成一个完整N2端点、18bundle/72payload先封存、再读三旧导出、8LINEARIZE、0VJP、全J4H。完整会话HELLO+8LIN+QUIT为10条命令。

## 6. 验收与对外交付

source/normal/full archive/typed/fee/source/旧target law都通过后，才读 `sw.endpoint.complete_decision`。`passed`是执行闭合；`HOLD_ENDPOINT_COMPARISON`可以是完整正常结果。只有实际词J严格增且四H各自不降，才记本新profile的有限样本词接受。raw J不能替换成另一normalized J。

不覆盖安装权重、不自行部署。保存baseline、candidate、完整梯度、全部新outputs和负结果。两条已曝光开发输入不是holdout，未包含foundation tower训练或全IEEE/硬codec可微声明。
