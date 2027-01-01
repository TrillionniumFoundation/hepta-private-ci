# 从 28 案源码计划到 32 案资格入口
本包是新资格 V2，不覆盖父 bridge V1，也不覆盖已存在的 M9 多模态资格。
原 bridge36 件整体保存在 parent_source，所有 SHA256 和 Git blob 均复用并再次逐字读回。
新增四个 quantize_rows 案与其预算值在候选执行前冻结；原24+4输入和参考正文不变。

## 有实质差异的项目
1. 新 batch_fixtures.py 定义 P29/R30/R31/R32：完整64行、第二行域错、共享预算4398、batch_final注入失败。
2. 完整入口记录32 public calls、135件预封存、10参考、207正常与250允许原件名。
3. 采用 8MiB单件/64MiB总/256文件的新资格保留帽，以容纳完整64行typed原件；原28纸面建议保留历史，不偷改。
4. old M9 的 clock/failure/Decimal关系代码逐字复用；capture只扩名义字段/visits，point reader只扩新8192梯度盒。
5. IO原语仅更改保留帽；旧未调用 inventory/manifest helper 原文字节其余不变，新 Store 独自实现本名单。
6. source admission 改用新 V2 freeze 与新namespace，并列两个 fixture alias 和两个 reference alias。
7. candidate/check/reference/row关系/批次累计是本次新源码；所有 actual 属性和失败工作均来自单次真实调用。
8. 未冻结草稿曾修两处读回字段接线：active.attempted_by_kind；expected-refusal的JSONnull不走typed decoder。
这两项是作者写作期自检修正，没有候选执行、没有实际失败结果，也不是对旧父 core 的修订。

## 不变
F64门、输出2^24、最小2340计数、无uniform、13shift、8192梯度、M9闭盒、beta/rho/lambda、两份参考与原28输入不变。
原模型、自然数据、原旧 actual、UNKNOWN 与失败收据不动。
原计划 source-only、此次 source-only、后续 actual 三种状态分开。
