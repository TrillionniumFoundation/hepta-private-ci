# 实际本地格式门

原命令已在代码提交 674f68f215c734ceb552ce0a7ae0a14f586685cc 上执行，base 为 c48dc9df0021443679094df8d0fbedfa1fdf134e。真实 just 1.51.0 来自固定官方 wheel；完整字节数和 SHA256 先核对，随后通过普通 uv 从本地 wheel 安装，未关闭 TLS、安装源码依赖或替代原 recipe。

最初 no-checkout worktree 尚未写入 index，源物化前检查正确失败，formatter 没有执行；原失败保留。之后只在这个新建且仅有 .git 的工作树上完成正常 read-tree，物化全部 582 个当前变更路径及 recipe 依赖，并逐文件核对 Git index blob。执行前工作树干净。

实际从 codex-rs 运行 just fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e；exit0、耗时0.279852113秒，stdout73B，stderr0B；执行后所有检查文件未变、工作树仍干净。完整 argv、582路径身份和实际输出在 local_actual/ 中。

原输出是：No changed files need formatting. Use --all for a full repository check.

这是原配置下的范围检查成功：选中的 formatter 输入为零。experiments 下的研究 Python、MD/JSON 和工作流 YAML 不属于此 formatter 的处理集合，因此此结果不声称这些文件已经经过 Ruff/rustfmt，亦不声称全仓格式全部通过。此前源静审和实际科学/接口执行仍由各自原件支持。

此前已经准备但未发布/触发的格式专用 Actions 候选没有执行。这个实际本地结果补齐原 just 命令的要求；没有启动另一个排队任务或重新运行科学实验。
