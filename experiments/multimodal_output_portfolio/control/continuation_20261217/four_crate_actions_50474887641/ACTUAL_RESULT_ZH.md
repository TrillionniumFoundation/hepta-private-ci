# 四 crate 正常 CI：691 项通过，后处理补丁审阅并应用

固定产品源 `8bb7cbbd3a7f6febd787b23226546614663a245c`，tree `ababcc866f75f6a965f6c2412b4d185b2755acd3`，事件 `b16de36239db44f9feddb5aa0fe320b65ec431d8` 的 [Actions run 50474887641](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50474887641) 完成；其工程 gate 为通过。

| 阶段 | exit | 实际 elapsed 秒 |
|---|---:|---:|
| CLI 构建 | 0 | 1080.283710718155 |
| 原 just test 四 crate | 0 | 1175.5886278152466 |
| 原 scoped just fix | 0 | 594.171745300293 |
| 原 just fmt --base | 0 | 0.41518449783325195 |

实际 JUnit 为 **691 个通过项、0 failure、0 error、0 XML skipped**；nextest 原配置另有 **7 项 skipped**。完整 XML 与原日志分别保留，不把“691 通过”改写为“698 全部运行”。691 项覆盖旧固定源的实际 agentd、infer-core、infer-worker-host 与 intelligence；它不覆盖后来新增的三项 worker observation 回归或 NDU 菜单回归。后续 worker 固定 c911 的 150 项通过另有独立原件。

## 完整原件

`ndu_four_crate_originals_50474887641.zip` 为 Actions artifact 17307944369 的完整 9,826,033 B 原包，SHA256 `74e729a791f78bad8604e7420a4d26275cbbaea4324c917716579f0efe89e564`。ROOT 核全部 2,477 ZIP 成员的 CRC，并核内部 manifest 2,471 件的大小、SHA256 和 Git blob SHA；展开总量 41,091,445 B。原 source 快照、工具身份、完整日志、JUnit、1.2 MB execution receipt 和阶段补丁均在包内。

原 gate wall 2866.100126218 秒，self 与已回收子进程 CPU 合 2884.1949839999997 秒；未把最大 RSS 相加，也不由这些观测声称物理内存或全进程树 CPU 硬限制。

## 实际后处理改动

原 `patch_requires_review=true`，且 `postprocessed_content_tested=false`。五份后像现经独立完整补丁审阅与 ROOT 对当前前像的再次核对后并入。唯一 clippy 改动将无捕获闭包换为同一个真实 inherent 方法引用；其余为格式、导入展开和单表达式 closure 的格式变化。ROOT 严格重放全部 25 个 hunk，正向所得与 CI 后像全字一致，逆向恢复当前前像；未覆盖并发源码。

修复和格式化后不重演原 CI。上述 691 项通过仍绑定原测试前像；本次静态语义审阅与实际应用有独立身份，不冒充对后像的新测试成功。详情、两份原补丁和五个源码身份见 `postprocess_review/` 与 `ROOT_APPLICATION.json`。
