# PR8612 内部期限修补：候选与验证

原始失败 job 为 [154983934930](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50242554054/job/154983934930)，冻结 head `2fe0d15cd02b06e7378b75f0a05da7f37b3c24ef`。实际回执 `timed_out=true`、命令返回 `-9`、执行器返回 `124`，elapsed 为 3600.800774455 秒。

工作流已经给 shard 0 配置 120 分钟，以保留完整 workspace、feature-unified 回归；内部 `hepta_ci_exec.py` 未收到 timeout 参数，仍使用 60 分钟默认值。三次辅助二进制构建报告 10m34s、2m26s、3m00s，测试编译报告 25m38s。08:49:34 UTC 开始 20,878 项测试、410 个二进制，其中 69 项 skipped；09:07:27 UTC 被内部期限终止，测试阶段约 17m53s。

原始 job 日志中存在 8,891 条普通 nextest PASS 进度行，最后一条为 09:07:26.979 UTC；没有匹配到 FAIL/TIMEOUT/XPASS 进度行，也没有完整 Summary 行。执行器的 `observed_passed_tests=0` 只代表没有完整摘要可计数，不能解释为没有执行测试。部分 PASS 进度不能代替全套测试完成；解析规则与 failed 状态均保留。

## 唯一修补

候选提交 [72d5e971372bf6f46df372ced08aad03ac6090c2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/72d5e971372bf6f46df372ced08aad03ac6090c2) 的父提交就是 PR 原 head。只修改 `.github/workflows/blocking-ci.yml`，为 shard 0 显式传入 6,600 秒；其他三个 shard 保持原 3,600 秒。Shard 0 的外部 7,200 秒预算不变，剩余 600 秒用于其他步骤与回执上传。

所有包、测试、feature selection、per-test limit、完整 workspace fallback、执行器失败规则、required fan-in 保持不变。候选 workflow blob 为 `0d7411d3ae2bfc872d2f90c79253a8197b86f6d5`，SHA-256 为 `7755574049738721fdf5fef8c9e7582de568071678a358638df437f8239036d7`。

## 实际验证范围

独立 sparse worktree 中现有 executor、command-binding、deadline、output suite 共 45 项测试通过，框架计时 13.765 秒；现有 blocking fan-in suite 9 项通过。没有新增仅重复静态常量的测试。VALIDATION.json 保留真实工具结果的紧凑观察，不伪称它是完整原始回归日志。

用 YAML parser 比较完整工作流对象：移除新增 timeout env key 并恢复该步 run 文本后，旧新对象完全相同。去掉新增的两个 timeout argv tokens 后，全部原参数完全相同。command-binding 回归覆盖原 consolidated-source 工作流；改变的 blocking 工作流另做上述语义/argv 比对，没有混淆两者。

`git diff --check` 通过。`just fmt` 返回成功并报告此 YAML 路径没有 formatter owner；没有声称执行 YAML formatter。没有运行 Rust 全套测试或模型实验。

## 未闭合事项

子代理只创建不可变 Git 对象，没有更新 ref 或触发 CI。该补丁修复期限不一致，不能证明完整 suite 必然在 110 分钟内结束。须由主代理审查发布，并在正确的新提交和当前基线上完成真实 required CI。09:58:53 UTC 同批查询观察到 PR 仍是原 head、未合并、mergeable_state=behind；旧 run 有 1 个失败、9 个运行中、1 个排队。保存证据、创建提交与本地 54 项回归均不构成 required 全仓 CI 通过。
