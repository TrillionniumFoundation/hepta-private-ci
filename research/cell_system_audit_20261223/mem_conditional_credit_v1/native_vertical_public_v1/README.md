# MEM–LEARN 原生组合：实际结果与最终源码

本片验证两份真实参数父版本经生产 Reader 和编码器进入持久 MEM/信用链的有限功能路径。

- 首次普通构建在编译期失败，测试未启动；两处测试接口用法修正后，完整 Worker 门实际 197 项通过、1 项原生集成入口保持 ignored，重试为 0。
- 随后只运行一次既有集成 ELF 的确切原生入口，21 次调用均有完整返回，未知上界 0：quarter 2、trace 6、MEM 13。两次同进程 drop/reopen 和六次精确重复请求不增加原生调用。
- 原 artifact checker 因混淆内部 MEM envelope 与 sidecar 外包装的文件名失败。修订只读 checker 后，618 份原 episode 文件逐字保持，完整原件验证通过；原失败及其成本保留，未重跑原生。
- 两份数值候选由真实生产编码器形成，未采用候选，未评估任务收益。验证不等同于任意学习轨迹稳定性或递归自改进。

原生调用时间总计 0.413298 ms，包含于 host transport 的 4.545817537 s，再包含于 episode 的 10.320283085 s；这些值不能重复加总。MEM 的 13 次原生 CPU 时间未完整记录，因此原生 CPU 总量和全进程树峰值 RSS 保持未知。

本摘要不提供 operator 路径、主机别名、私有原件包或旧库载荷。完整原件保留在受控环境。本次验收平台为 Linux；其他平台 CI 单独报告。

## 最终源码与发布

最终源码已推到产品提交 [541a00a2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/541a00a2fb357221db9dd912db5ff73a8b792beb)，见 [PR #8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)。四个小提交为 8b9a2f4a、f0b5a5da、f223c2ea、541a00a2，依次加入材料/证据、owner/参数、端口/传输及完整入口。共 11 个新增 Rust 文件及 Cargo.toml/Cargo.lock 两个测试依赖文件。发布前，产品父 daf747f8 的 38 个既有相关源与已测来源逐项匹配。

完整 Worker 门和 21 次调用之后，执行 scoped just fix 与 just fmt；最终 11,575 个源文件的范围守卫没有发现范围外变更。完整 tested→final 差分 129,678 B，经独立审阅覆盖 11 个文件的 30 段 hunk，并与实际 before/after 逐项重建核对。除格式、导入与模块排序外，只有删除多余引用、用同一方法指针替代闭包两处等价 Clippy 修改。catch_unwind 闭包改为含同一尾表达式的块，没有新增语句。既有 Clippy 警告保留。格式化后没有测试或重建；原结果绑定原已测源码。

两个实际候选为 15Q/32 与 −29Q/64，CURRENT 保持不变、策略为 DENY_ALL。[PUBLIC_SOURCE_MAP.json](PUBLIC_SOURCE_MAP.json) 给出最终公开源码的 Git blob，属于派生源码映射。

完整受控归档保存 1,060 个原文件和 168 个目录，原文件共 106,234,273 B；含五份生成的索引/摘要后为 1,065 个归档成员，压缩大小 23,478,838 B。包装前后原文件一致，逐成员回读通过。它保存普通门与 native episode 的原件；随后 fix/fmt 的独立原件另行保存，不声称进入此前归档。

## 下一步边界

精确历史窗口损失核、真实 accepted-prefix 消费及独立采用门仍须继续完成；其后需要在匹配总成本和信息条件下评估任务收益。MEM–LEARN 的这片功能组合资格不替代完整七类细胞系统验收，也不证明 I0→I1→I2 的自主改进。
