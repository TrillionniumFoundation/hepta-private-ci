# Native Workflow 与持久计算预算：正常项复验

首轮固定源 `703718b8808df99c9e36f888d806ea12d1e6aa20` 已实际运行两项，结果为 **1 项通过、1 项失败**。原件在 `attempt1/`，其中原 ZIP、SQLite、完整 TRACE 和日志均保留。本修订尚未执行，只选择失败的 `test_native_handoff`；已通过的 `test_native_future_start_fenced` 不再次运行。

## 修正依据

首轮资格代码把冻结点头误写成中心点。原 PARENT 的四个非零 F32 字节及其精确值是：

| 字节序列（little endian） |                系数 |
| ------------------------- | ------------------: |
| `6666663f`                |   7549747 / 8388608 |
| `d0cccc3d`                |    838861 / 8388608 |
| `3333333f`                | 11744051 / 16777216 |
| `9a99993e`                |  5033165 / 16777216 |

在原 bounds `(10,20,91,93)` 上，独立 Fraction 推导得到 `x=151833821/8388608`、`y=702965365/16777216`，对应 F64 字节 `000000ba991932400000803a33f34440`。所有非零乘积及其部分和在这一固定例子中都能被 binary64 精确表示。

`expectation_repair_v2/derive_point_expectation.py` 只读取原 SHA256=`7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d` 的 PARENT 和原整数 bounds；不导入 Model，不调用 Python forward、原生函数或旧资格。我们在推导前已经看过首次错误输出，但该输出不作为推导输入。两个点位断言改用独立推导的精确十六进制常量；没有改权重、生产接口或预算规则。

## 本次唯一执行合同

本次只运行正常两阶段交接：预约 `1+3+2+3+2=11`，五次操作；预期真实 Program 6 次、Point 轴 4 次。每个实际 ctypes 入口前仍通过原 owner 的新 SQLite 连接核对已扣额度、pending 操作和完整 ticket。两阶段必须保留原 proposal 绑定并使用独立 Session 身份。

首轮正常项已实际消耗 2P+2Q、预约 4 后因测试断言停止；首轮故障项已实际消耗 3P+2Q、预约 6 并通过，含一次 FFI 前注入及两次闭锁拒绝。不得覆盖这 9 次实际原生返回或 10 单位预约。新的验证实例不会恢复旧 Workflow、重绑定旧 pending 或退还旧额度；它是针对失败资格用例的复验，不是生产任务自动重试。

## 固定来源与一次托管入口

仍复用原 23 件输入、22 件 Point 原件、最终 compute 三源和四个原 ledger 文件。17 个运行文件保持原字节；旧原生九项、计算预算七项和 Session 十一项都不运行。生产 owner、模型、原生镜像和 Session 没有修改。

工作流仅接受 PR 8951 的一次 synchronize：before=`703718b8808df99c9e36f888d806ea12d1e6aa20`、run_attempt=1、同仓库 head。没有 dispatch 或自动重跑；required CI 规则不变。根代理审阅后正常 CAS 触发，不在本候选中更新引用。

唯一入口仍为：

```sh
python -B research/hcsn/stem_weight_programming_20270101/native_compute_v1/run.py \
  --repo "$SOURCE_CHECKOUT" --expected-head "$REVIEWED_HEAD" \
  --prepared "$ORIGINAL_INPUTS" --output "$NEW_ATTEMPT_DIRECTORY"
```

完整 SQLite、CASE、TRACE、stdout/stderr、PROCESS 和源码／输入前后身份继续保存。SQLite payload 仅为计算收据，未实现跨进程 Workflow 恢复；fixture 反馈不是设备真值，proposal 不授予设备权限。
