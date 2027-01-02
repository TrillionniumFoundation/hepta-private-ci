# 重试目录同步修复：独立冻结 profile

本目录是 F1 的完整、可独立启动版本。默认入口 `store_cli.py` 从**本目录**
加载 `bundle_io.py`，其 `ROOT/frozen_v1` 因而指向本目录下实际冻结的新
STORE_PROTOCOL；不会加载旧目录的冻结身份。

原目录 `tools/hcsn/composite_research_store_20270101/` 的源码、frozen_v1、
机械验证与新发布的 qualified-integration 结果全部保留。旧版本仍可按其原
身份读取自己的 store；本目录的新协议不是旧 store 的原位升级器。

## 修复与身份

原文件替换可能已经完成，但随后的目录 fsync 失败。旧精确重试只返回
历史回执，不能证明该目录项后来成功同步。新版本在同一原 flock 内、返回
精确历史回执之前重做目录 fsync。再次失败仍返回失败；成功后只读回执，
不追加状态、不重新评价、不重新激活已回滚的 bundle。

- 新 STORE_PROTOCOL SHA256：
  `29979a1f0d4d8ec2541268bb3d4c567b816b67da38e2f5cdd52f9554e20e8eb9`
- 新 parent bundle：
  `28d55cdfabefca8c0eadc16f2fadefce5caf1b5415c80e014e430e34e0a0f62b`
- 新 safe bundle：
  `9a016eac93fdfd07a3b1a6b8c36341ba3180d91e32d7c51ff5b13244cc5ca34e`

本目录 28 个源码和冻结输入来自原两项回归执行时的完整 candidate 原件，
逐字恢复；没有重跑 freezer、模型、科学面板或冷历史重放。源码与输入的
完整字节、大小、SHA256 和 Git blob 在配套 PROFILE_SOURCE_CAPSULE.json
中，PROFILE_PROVENANCE.json 列出与旧版本的精确差别。协议中的原冻结时间
是当时保存的身份字段，本次发布没有重新生成它。

## 显式入口

从仓库根运行，并为两次输出和 store 指定尚不存在的本地路径：

```sh
python3 tools/hcsn/composite_research_store_retry_fsync_20270101/store_cli.py create \
  --mode test_only --store /absolute/new-owned-store --store-id retry-fsync-profile \
  --output /absolute/new-create-result.json
python3 tools/hcsn/composite_research_store_retry_fsync_20270101/store_cli.py snapshot \
  --store /absolute/new-owned-store --output /absolute/new-snapshot-result.json
```

这两个命令仅用于检查新入口、固定工件装载和原 store 读取；不会执行
initial/observe/forecast、采用科学结果或重放历史。实际研究采用、冷重放及
新的科学面板仍须独立固定输入与预算，不能从这两个入口检查推导其通过。

`freeze_store.py` 在此完整冻结版本上会拒绝再次冻结，这是预期行为。
不要删除 STORE_PROTOCOL 或修改源码摘要来强行沿用旧身份。需要新源码时，
应新建明确版本，而不是覆盖任何已冻结的结果。

## 资格与剩余边界

原 F1 回归已实际执行：旧版两项预期断言失败，新 candidate 两项通过。
它们使用真实本地文件、真实 replace/file-fsync，仅注入目录 fsync 的 EIO；
分别验证新 owner 对象重开后的精确重试，以及回滚后迟到重试不重激活。
原公共结果 Git blob 为 `5c65a5e50b49b04a48a317a1276c28747987adbb`；
本次发布位置变化没有重复执行这两项回归。

本片仍是合作锁、单机 Linux、调用者自有目录的研究 store。它不提供
恶意主机认证、断电实测、生产部署或 Rust CellJournal 集成。科学资格读取
仍保留原 v1 行为；F2 的“FINAL 必须绑定完整原件集合”缺口没有在这里
隐式宣称关闭，也不把旧真实采用结果改写为新 profile 的科学验证结果。
