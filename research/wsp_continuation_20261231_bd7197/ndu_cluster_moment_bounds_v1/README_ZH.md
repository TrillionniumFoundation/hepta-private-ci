# 完整收益 NDU 的总体矩区间界

这是纯数学与未执行参考源码交付。目标是补齐完整收益目标的总体统计误差，而不替当前负Brier、digest或有限面板补填真实收益范围、代理误差或统计改善。

## 阅读顺序

1. NDU_CLUSTER_MOMENT_EXTREMA_ZH.md：有界law可行矩域、精确上下极值、全有理分支判定、cluster联合Hoeffding证明、后选条件。
2. source/moment_region_bounds.py：只含定义的参考设计；返回单根表达式与向外有理区间，没有执行入口或数据读取。
3. INTERFACE_AND_FUTURE_CHECKS_ZH.md：输入前提、误差记账与未来有限核验覆盖。它不预先批准数值实验。
4. SOURCE_ONLY_STATE.json 与 DRAFT_REFINEMENT.json：当前状态和保留的未执行草稿修订。

## 关键边界

- R=0单独处理；R>0才归一化Y。空矩域返回不一致，不能推出改善。
- 极值在所有匹配矩区间的有界law上尖锐；受限策略族未必达到端点。
- 独立单位为cluster；同一cluster内的antithetic成员可以依赖。uniform成员law与uniform cluster混合在大小不等时不同。
- K包括parent，候选law事先固定或在独立训练信息下条件固定；联合事件允许在该固定族内后选。
- 同一矩事件可同时映射所有beta/Delta，但改变目标不能冒充原目标改善；参数若生成新策略，须覆盖新的law。
- 没有真实L/U、beta/Delta、epsilon/eta、独立性或部署law匹配绑定。本包没有执行/生产admission。

任何本地Python进程仅作文本、SHA、AST或归档元数据处理，不导入本模块、不运行Fraction/isqrt/log数值分支。完整最终交付清单、原字读回与Library包另附。Git只创建immutable对象，refs由Root统一处理。
