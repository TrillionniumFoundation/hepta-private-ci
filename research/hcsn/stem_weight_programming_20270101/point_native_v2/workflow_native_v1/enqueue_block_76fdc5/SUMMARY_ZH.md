# 首轮原生 Workflow 排队阻塞及普通合并

PR 8951 从 `0583697510166c60384088d26f08fd06e7ba1144` 更新到 `76fdc5d74812604c9e919e0ac6b3080fe56bbcee` 后，GitHub 返回 `mergeable=false / dirty`；按该精确 head 查询的 pull_request runs 为 0。原始 API 文本保存在 original/，逐文件身份见 API_RECEIPTS.json。

这是未排队事件，资格执行数为 0；没有测试失败计数、job log 或 artifact。原九项资格尚未获得运行结果，37 次 Program transport 与 24 次 Point transport 仍只是冻结预期。

## 普通合并

共同祖先为 `583b4e6e07868eafb8f701e5fa7de2ed9a2cb1cf`，本次固定 main 为 `a0dfd107ccdd9e5ce439e41afd1d2a0ba27e6ef5`。
从 main 的完整树逐项并入 95 条已审 branch 路径：92 条新增，allowlist 和 Session 的 main 前像与祖先相同，唯一 add/add 冲突是 Workflow owner。
main owner 逐字等于已审旧 07af 版本；解决只使用已冻结的 33 行原生后端接线，`_clock` 起至文件末尾完全相同。10 条独立锁依赖的 main/branch blob、mode、size 全部一致。

正常双亲 merge 为 `f04265171860c8cd394f756a1a28d0a59fcd5f0c`，双亲分别为 76fd 和固定 main；Git compare 实际返回精确 95 条预期路径，所有其它 main 路径保持原树身份。逐路径前像和结果见 MERGED_PATHS.jsonl。

## 执行前触发修复

独立提交 `86fab6f1650ae4f356ba172fd3ec841bac26fefb` 只把一次性 synchronize guard 的 before 从 058369 改为未排队 head 76fd，并更新 WORKFLOW_SOURCE_LOCK 中这一 workflow 的 SHA-256。
资格代码、九项案例、协议、两模型、原运行时和已资格原生画像均未修改。旧 freeze 与 STATIC_PRECHECK 原件保留，新增 STATIC_CHECK 只解析 YAML/JSON 和核对文件身份，模型导入、原生调用和资格执行均为 0。

只有根代理后续正常 CAS 产生的新 synchronize 事件才可启动首轮。没有手动 rerun、reopened、新 PR、重编译或旧 4716/11/22 面板重跑。
