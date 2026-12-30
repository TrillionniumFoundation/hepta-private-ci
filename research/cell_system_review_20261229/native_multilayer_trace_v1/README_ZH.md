# 新的两层 HCSN 精确数值轨迹

本目录保存一次新 Colab 执行的完整原件，以及可供独立有理区间检查器消费的逐 token 轨迹。它使用新初始化的同一份未训练权重，运行原 float32 路径和既有 Q24 商见证 HIA 消费者。模型、输入、全部权重和中间值均保存了可精确恢复的 IEEE754 字节。

采集本身已成功。独立检查器随后对这份冻结轨迹给出 `qualified_for_frozen_trace`；它没有重新执行模型或 HIA。其范围是本次保存的输入、权重和轨迹，不是未来输入上的通用保证，也没有建立任务改进或 RSI。

## 固定身份与实际执行

| 项目 | 已核对的值 |
|---|---|
| 执行前冻结 commit | `c256658982b2d25a8e41ab06865272cc15ccc945` |
| Request | `cell-rsi-bready-multilayer-1596-v1` |
| Colab adapter job | `5f93ae0c-7739-4b49-adf2-e3786d47a019` |
| 账户、资源 | sunfo；CPU；`public-ml-600s-work1g-art32m-v1` |
| 模型种子、独立输入种子 | 2026122901、2026122902 |
| 形状 | batch 1，8 tokens，input 4，width 4，2 layers |
| Heads | CE 3维 `audit_logits`；MSE 1维 `audit_regression` |
| 模型参数 | 200个参数；22个 state_dict tensors；两路径位模式一致且前向后未变 |
| 原生执行 | 64个通道状态对转换；128次真实商见证调用；退出后 session 已关闭 |
| Runtime 终态 | `COLLECTED`；release 的 phase 为 `released` |
| 实际环境 | Linux x86-64；Python 3.13.18；PyTorch 2.14.1+cpu；float32；单线程；确定性算法开启 |

`COLAB_RECEIPT.json` 保留官方 plan、allocate、bind、submit、run、collect、release 的来源和时间关系，绑定实际提交源码及归档 SHA。它明确是去除运行端点和位置字段后的派生公开回执；4份原始 runtime JSON 的长度、SHA 和保留位置另列，原字节仍留在授权 ROG 任务目录。脱敏不影响本目录原科学归档和 TRACE。

待提交源码为 47,514 bytes，SHA256：
`d82c215ce71939b9bb30e55feaec73e9aa7e28afc2ace9221472b3ec1893e3c2`。
`frozen_input/submission.py.gz` 解压即为该原字节。输入 manifest 绑定10项文件，包含采集器、打包器、计划/schema、实际 model/config、driver/domain/managed API 和原 HIA ELF。执行 recipe 使用 `python -B -m ...trace`，cwd 为解包根目录，因此 namespace imports 有明确来源。

## 保存的数值和实际观察

`cloud_result/TRACE.json` 为 174,922 bytes，SHA256：
`ea488816c2f188b498ef11803f9fd7e3cbac873a22d848282512220745b758f4`。

其中保存完整 state_dict、输入、两路径 embedding、两层全部 cache、hidden、全部8个 token的 heads，以及实际系数、Q24 初态、每一步整数分子和状态、六ABI参数及原生返回。配置和通道常数另以 binary64 原字节保存。整数状态转换由原 HIA ELF 返回；系数生成、系数量化、商生成、状态容器和网络其它算子仍由宿主实现。

| 相对同权重 float32 的实际观察 | 值 |
|---|---:|
| logits 最大绝对差 | 2.384185791015625e-7 |
| regression 最大绝对差 | 5.21540641784668e-8 |
| 8个 token 的 argmax 变化 | 0 |
| capture 计时 | 7.523796931秒 |
| 完整采集子进程 wall time | 11.626133621秒 |

这些观察来自原 `RESULT.json` 和 `EXECUTION.json`，不能单独充当相对理想实数网络的误差上界。capture 计时包含记录 I/O，也不能解释为原生内核基准。外部计费成本没有由 runtime 报告，记录为 unknown。

独立检查器的执行回执位于
[`numerical_contract_v1/execution_v1/EXECUTION_RECEIPT.json`](../numerical_contract_v1/execution_v1/EXECUTION_RECEIPT.json)。
其原 RESULT 为 83,521 bytes，SHA256
`381cdbe93517c3a97e48cbc53f522afebda2fd7d34f2341923f260d0eead43a3`。
该检查对本次实际权重、局部 RMS 常数、浮点算术缺陷及跨层传播做有方向保证的有理包围；32组 state/hidden 加16组 head 端点检查均通过，8个分类 token 的严格 margin 均通过。检查器新增模型调用0次、原生调用0次，未执行训练。其原结论和限定范围由该独立目录负责，本采集器不改写原 `whole_network_contract_certified=false` 字段。

## 原件与公开副本

原 ZIP `rsi_native_bready_multilayer_1596_v1.zip` 为 161,711 bytes，SHA256：
`1c2522baff330b3ae093fd7c4d76143e6392ac9d4f39996fcc2a8cceadaf3137`。
归档共214个成员；`OUTPUT_MANIFEST.json` 自身之外的213项长度和SHA均已核对。原归档没有重新打包。

`cloud_result/` 是便于审阅的9个精确抽取副本及两份外层 provider 日志的无损 gzip。其 `OUTPUT_MANIFEST.json` 描述完整 ZIP 的213项成员，而非声称这个精选目录已经展开所有成员。其余浮点 .bin、TENSOR_INDEX、源码快照、采集子进程原 stdout/stderr 和构建环境文本都保存在 ZIP 内。外层 stdout 原858 bytes，外层 stderr 原0 bytes；gzip 的原长度/SHA在交付 manifest 中绑定。

可仅验证并解包原件，不运行模型：

```bash
python3 -B tools/hcsn/native_multilayer_trace_20261229/verify_archive.py \
  --archive research/cell_system_review_20261229/native_multilayer_trace_v1/rsi_native_bready_multilayer_1596_v1.zip \
  --sha256 1c2522baff330b3ae093fd7c4d76143e6392ac9d4f39996fcc2a8cceadaf3137 \
  --output /tmp/hepta_multilayer_trace_verified
```

输出目录必须不存在。工具先核验完整归档、成员集合、路径、每项长度与 SHA，再写出原字节。已有的 `ARCHIVE_VERIFICATION.json` 是本次实际回程核验记录。

## 适用范围

本次没有重建旧实验未保存的权重，没有重新执行之前的384-case HIA服务评估或两次旧 Colab 资格实验。128次新调用只属于本次新轨迹。原 HIA ELF及四项证明保持原身份，没有新增 HIA proof，也没有训练、owner adoption 或生产发布。

本次闭合的是一个明确的数值证据缺口：已保存的真实两层执行能绑定全部权重、宿主浮点计算、商见证原生返回及独立有理误差检查。未来输入、其它尺寸、训练后的权重、长时闭环、任务收益、七族生产图和 RSI 仍需要各自的实际合同与证据。
