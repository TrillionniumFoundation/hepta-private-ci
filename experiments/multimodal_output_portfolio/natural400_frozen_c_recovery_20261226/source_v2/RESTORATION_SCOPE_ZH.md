# 资格 C 原件恢复接口（源码候选，未执行）

Recovery(binding, retain=callback).load("train") 只展开五个 train C snapshot：observations、actual_static_tree、actual_complete_emissions、actual_hard_scores、actual_static_objective。返回 FrozenCInitial。先以真实成功47的完整 science FILE_MANIFEST、source/executor、原frames、PROCESS/EXECUTION和独立正常host终态作门；缺真实身份即拒绝。当前不填写将来的原件SHA、不读取bank、不运行恢复。

owner与kernel由原参数字经过原有构造器恢复并逐字/原identity核对。没有sin初始化、物理/head forward、C0、codec。旧Tree不重建，不对任何对象重新伪造seal。Observations用原Memory字和原identity经只读验证恢复；没有新decode。objective_record保留原字段/数组，除去不可执行的tree/adapter引用，历史CE/NDU直接消费原字并与原RESULT一致，不重算指数矩。

FrozenCInitial字段：owner、kernel、observations、parameter_words（17块）、root_state（四数组）、root_features（8×16）、root_head_outputs（4数组）、input_output（8×5）、emissions（根路径8行完整32payload）、score_tree（完整8个exact gross）、objective_record、historical_ce、historical_ndu、provenance。原source/root/frame/capture和owner/input/head/kernel身份完整绑定。

完整原目录hash/成功JSON解析可能读取eval字节及公开摘要；train-only恢复绝不展开eval的typed observation/Tree/emission/objective/target，也不使用eval值选择。没有声称未读取完整archive中的eval字节。实际新pilot必须重新完整8行static生成和emit_all后，按原Bank.reward_targets读目标；不得把旧Tree资格当作新生成。

输入binding必须由root在真实47成功后冻结。字段schema=natural400.successful47.frozen-C-input.v1；root、source_commit/source_manifest/executor_manifest固定；files含代码REQUIRED列表每项真实bytes/SHA；outer_receipt/normal_terminal均{path,bytes,sha256}；normal_job_id、baseline_frozen_before_training=true。normal_terminal是原h状态/日志的明确派生摘要，必须绑定真实state=succeeded/exit0/complete/durable、timed_out=false/cancelled=false及两流完整，并保留其原始来源。不得把计划回执填成实际PASS。训练会进一步以冻结CLI输入SHA绑定整个binding。

ntrain_parameters.py定义原完整参数布局和纯提案函数；此处恢复只使用from_owner与identity，不运行gradient/trial。它也供后续训练共用以免布局漂移。所有模块尚待AST/source review；此包不自称资格。
