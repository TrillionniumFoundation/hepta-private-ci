# 公共 cohort 执行前冻结

本目录保存已审阅 owner、唯一请求及 Root 独立源码接合；实际运行结果另行完整保存。

- 科学源：`dbc2a0730e53be1154b5d7863a396b745eaeaeda`，13 个源码逐字继承。
- owner：`1c63ea57e70b5f8478db0170699290343628d744`，38 成员，3,610,144 B。
- Root 完整阅读 655 行外层源码和 424 行差异，101 项独立源码检查通过。
- 2 seeds × 3 arms × 32 updates；预计 6 初始化、200 forward、192 backward、192 updates。
- 原始 16 个特征仅由 ROG 旧域只读复制到新域；目标不进入模型公共输入。
- 该任务使用 mode cue 与固定模板，八个隐藏世界在 assessor 中先聚合，再计算 cohort NDU；row-first 为固定比较臂。
- 不把当前粗化经验任务当作原 full-feature 任务；不预设正收益或全部参数可识别。
- 本次未加入 decoder cache 或末层折叠。

唯一原 H 为 `rog/1a2c0ef39b9-49c7-13b27`，key `ndu-public-cohort-c7fa-282018-v1`；请求摘要 `57b8cab099d952429319a8ce19cc98ef3df0103f1e1894f7cda538148cf39719`。首次启动已返回，科学完成与质量结论尚待原作业回收核验。

`ROOT_SOURCE_REVIEW.py` 仅做保存数据/AST 检查，无候选 import、模型、参考或 H 入口。原始 owner 同时保存成功与失败前缀；不得用额外重跑覆盖首次结果。
