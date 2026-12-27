# 后续真实阶段的成本并入规则

本文件仅描述现有冻结源码的记账语义，供实际回执到达后对账。没有执行任何科学阶段，也不把下列工作量上限当作实际发生值。历史基线保持原件不变，新阶段另存总账。

## Wrapper 与子进程

冻结 wrapper 的 `wrapper_wall_seconds_through_receipt_construction` 从进入 main 开始，覆盖 plan/SHA/环境检查、create-only STARTED、precheck、子进程、postcheck、日志 SHA 和 receipt 对象构造之前的工作。receipt 的最终 JSON 序列化、fsync、发布与回读在这个计时终点之后。

`precheck_seconds`、`child_wall_seconds`、`postcheck_seconds` 是该 wrapper 窗口内的三个子项。汇总一个阶段时取 wrapper 窗口，不能再把这三个子项叠加；差额只标为未单列 wrapper 开销。若另有更外层真实进程窗口，它又是包含前述窗口的另一视图，不能重复相加。

子进程 wall 包括启动/import、内部 worker 和科学结果序列化。内部 worker、候选、逐臂、model load、observer forward 等均为更细的嵌套视图。CPU user/system 与 RSS 保持单独单位和范围。

如果 precheck 失败，该字段可能为 null；wrapper 总耗时仍要保留。若没有 terminal receipt，阶段不是零成本。可读的 start/precheck/partial log 和 supervisor 状态单独保留，不把轮询时长当成科学进程 wall，也不通过新 identity 重发运行。

## 新 Newton calibration

主新成本字段为 `total_newton_calibration_worker_seconds`，其内包括 `shared_reconstruction_parent_oracle_and_cache_validation_seconds`、`newton_calibration_candidate_seconds`、model 的内部载入/资格计时及其余未单列工作。

`newton_calibration_candidate_seconds` 必须等于九个记录的 `calibration_candidate_seconds` 合计。每候选的 installed diagnostic、calibration、安装/恢复、head readout 属于候选窗口内部，不再相加到候选总耗时。`actual_head_seconds` 和 `head_readout_work.*.attempted_seconds` 是相互重叠的诊断计时视图；后者会在失败的 finally 路径保留已尝试耗时。

全部九候选完成、每个 adaptation 512 行和 protection 128 行、原 16 行 chunk 时，预期 18 个 head stage、360 次 head batch、5760 行已完成 readout。应对每个 stage 分别核对 attempted/completed，不只看总和。这个工作来自缓存 hidden 的 head 计算，不能记为新 backbone token visits。成功 loader 的 32 个合成 probe token 另列；失败 loader 的实际探针 token 未知时保持 null。

训练计数 208、训练独立候选审计 9 和 calibration 安装 postcheck 9，若全部实际发生，则候选混合计数为 226；其中类别不等成本。原独立审计共享 parent check 1 和新 calibration 的共享 parent 检查 2 单列，不藏入候选预算。未来保留的检查只有在 attempted 字段递增后才变成实际工作。

`newton_training_costs_preserved`、`independent_training_audit_preserved`、qualification 与所有 original preserved 字段是历史引用，全部不能算成这次新增工作。外层失败回执中的 completed records 和 current incomplete record 按 candidate id 去重，保留当前候选耗时与已尝试 oracle。

## 原四臂与新两臂最终评估

原四臂为 parent/D/B/C，B 选择回退到 parent 仍然有一次独立实测 arm，不因为预测相同而删除耗时。新两臂为再次实测的 parent/N，parent 重复验证也是实际工作。

每个完整 arm 的主测试工作为 512×128 + 128×128 = 81920 backbone token visits。batch audit 额外执行 16×128 + 16×128 = 4096。生成的每条序列长度 L 在 1 到 12 之间，原 kernel 每一步完整输入 context，因此实际生成 input-token visits 为 `128L + L(L−1)/2`，逐条相加；不能把生成 token 数 L 当作前向 input-token visits。

每个 arm 的最大生成前向输入为 32×1602=51264；所以每 arm 上限 137280。原四臂上限 549120，加原 fit 376832 后上限 925952；新两臂最多 274560，全部累计上限 1200512。这些都是上限，真实总账须由每条 generated IDs 的实际长度和 observer 记录重算。

原 `scientific_input_token_visits` 已含原 fit。新 `cumulative_scientific_input_token_visits` 已含原 fit、原四臂和新两臂，不能再把这些累计值相加。正确科学总数是原 fit observer + 原四臂 observer + 新两臂 observer；calibration head readout 单独计量。

原 final 的 `loader_qualification_input_token_visits_separate=64` 已包括原 fit 和原四臂的两次 32 probe。若四个 loader（原 fit、新 calibration、原四臂、新两臂）都成功，完整 loader probe 合计为 128；不能再叠加历史累计 64。attempted、completed 和失败 unknown 分别保留。

原 final 的旧 fit/search/control 字段以及新 final 的 training/calibration/audit/original preserved 字段全是历史引用。新 final 的 `original_total_four_arm_evaluation_seconds_preserved` 也不能再次计作新阶段工作。

## 结果依赖与失败路径

新两臂必须以其实际报告中的旧 final SHA 和旧 per-example NPZ SHA 绑定原四臂完成结果，核对 parent repetition、row IDs、离散生成和跨臂 batch 对齐。这里的比较 gate 失败不取消已经发生的两臂耗时；质量结论是否成立与成本是否实际发生是两件独立的事。

若一个 arm 未完成，保留 completed arm 成本以及 active arm until failure，一次只记一个 active arm。observer attempted 工作与成功 counts 分别报告。外层 wrapper 包含这些部分，不再额外加到阶段总量中。最终科学结果缺失时，已有观测、NPZ、失败回执和日志仍留在证据链，未知值继续为 null。

部署、源文件传输、候选 NPZ 读回、归档、Git 发布各有独立范围；有真实计时才填秒，没有计时只报告字节/对象 SHA。任何完整项目成本或同质量速度优势的结论都必须说明这些范围是否覆盖。
