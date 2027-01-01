# Chain 660：log20 历史原件与恢复能力调用点续核

## 结论

**原 manifest 指定的 log20 已找到，并与原摘要完全匹配。当前发布副本与原件之间也存在明确的仓库转换记录。** 因而可以关闭前次只读审阅中“原件/转换链尚未取得”的来源缺口；此前观察到当前副本与旧 manifest 摘要不等仍然属实，不能抹去两个文件身份的区别。

本次只读固定 Git 历史、原 manifest、转换记录与现有源码。没有执行任务、测试、模型、Cargo/host，没有改写日志、manifest、Git 或主 Page，也没有推断具体修改者。旧独审 Page 不变，本页是新增来源支持的续接说明。

## 1. 被测实现不等于证据发布提交

旧 qualification report 的 source_commit 为：

`242906bae4f281c738c60adbd2c053d2ded1eae5`

本轮对该 ref 的 `evidence/pon-v3/qualification/20.log` 返回 GitHub 404。它是被测实现身份，不能据此要求后来发布的证据路径已经存在于该提交。

对固定 660 的该路径查询历史，第一页恰有两个变更提交，第二页为空：

- `6cdbf9551aae1754e489773bac29bc0598e20a9b`：发布 v3 evidence。
- `4400136dd06ac9f6e96269719fc349331bb1b0da`：提交说明为 `privacy: redact verified raw evidence local paths, batch 26`；直接父提交为 `d7477d1cda16741f82e8b00337f401c56196cafb`。

[原证据发布提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/6cdbf9551aae1754e489773bac29bc0598e20a9b)

[转换提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/4400136dd06ac9f6e96269719fc349331bb1b0da)

这条沿革没有增加一次实验。API 日期/提交说明仅作已有记录，不用于推断实际操作者。

## 2. 原始字节与旧 manifest 的绑定已核回

在以下三个历史 ref 读取到逐字相同的原件：

1. 原 evidence 发布 `6cdbf9551aae1754e489773bac29bc0598e20a9b`。
2. 转换记录 source_ref `821b87f24c26478a6a29614a90dbbebe47647d22`。
3. 转换提交直接父 `d7477d1cda16741f82e8b00337f401c56196cafb`。

原件身份为：

```text
path: evidence/pon-v3/qualification/20.log
Git blob: 3365272c259159e398cc7a06ff8cc0c5cd25ad0b
bytes: 237693
SHA256: 892525020681b1c3c392b624b03214423cd21948c4aa2d5ca42b37aa2869fcf3
```

该 SHA256 与旧 manifest 的 qualification/20.log 条目精确一致。原发布提交的 manifest 和 qualification report 也分别与当前 660 的对应正文逐字相同：

- manifest：8,008 B / `ae24a1be50ee493bcaa438ee1561f9321d996cae3912bb1ecc60c41aaaba6357`。
- report：122,812 B / `259090b26c6e125c112a55bce4106b61cbbb6ba446d97a96bff737aa899098dc`。

原 log20 的可点击历史定位保留在私有原索引；公开版保留上述固定身份、原 SHA/blob 与正式脱敏副本的转换链。

没有从脱敏文本猜回任何路径，也没有生成替代日志；这些字节直接来自历史 Git 对象。本公开投影保留原身份，移去未脱敏历史日志的直接链接；原日志、原索引与 Git 历史均未修改，也不声称原历史对象已经不可访问。

## 3. 转换记录与当前副本完全对上

明确记录位于：

`docs/security/public-evidence-redaction-20261224-r004-batch-026.json`

- 固定 ref：`660e56ddb933c9a30740599d86ea932d07dc6f5e`
- Git blob：`1d24406656505e3f20d487f8b15e4521d8aeff15`
- 40,335 B
- SHA256：`e7e7f5069d82532536a6b716e6a8b3c7a5417ba4235fd6d22b7b107cd566046e`
- schema：`public-evidence-redaction.v2`

其 scope 明确说明脱敏衍生物不是原 hash-bound evidence。该路径的原记录为：

```json
{
  "path": "evidence/pon-v3/qualification/20.log",
  "source_sha256": "892525020681b1c3c392b624b03214423cd21948c4aa2d5ca42b37aa2869fcf3",
  "redacted_sha256": "7db9790f51051f09fecffe0e24eb34e0ec78f3f8910f3fcfdeabf4eb4922638d",
  "redactions": 253
}
```

[完整固定转换记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/security/public-evidence-redaction-20261224-r004-batch-026.json)

本次同时读取转换提交结果和当前 660 副本，二者逐字相同：

```text
Git blob: 1b29b59e1272492809f65a573f0f20864fba49fa
bytes: 216306
SHA256: 7db9790f51051f09fecffe0e24eb34e0ec78f3f8910f3fcfdeabf4eb4922638d
```

对已取得的原、新正文作独立逐行结构比较：

- LF 分段数都是 3,222，包含末尾空段。
- 恰好 253 行改变，有 253 个不同的 `/redacted/host-path-########` 标记。
- 每个替换片段对应原文中非空、无空白的绝对路径。
- 对应路径片段之外，各行的其他字符逐字相同，未匹配的变化行数为 0。
- 253 的计数与转换记录一致。
- 五条旧 admission 测试的 ok 行在 2465–2469，两个版本逐字相同。

这是正文比较，不是重造日志。转换记录还给了整体 backup archive 的 SHA256；本次没有取得/验证该 archive，也没有审阅该批另 115 个路径的转换。单文件身份结论不扩大到整批归档。

## 4. 对前次结论的准确更新

应更新成：

> 原日志已从固定历史对象取得并与旧 manifest 相符；660 保存另有明确记录的脱敏发布副本。旧运行限定旧实现，不能继承为当前源码资格。

继续保留：

- 当前发布副本不直接满足旧 manifest 的原字节摘要，二者不得混为同一身份。
- 原报告对应被测实现 242906，而不是 660 新运行。
- 旧 admission 源为 `7fdf20c394847f83a4036c00bbe88472b20e86854d2198510ab429729c3adebf`；当前源为 `0b1e848c410be79e6cacf297099757de42e7d21ac92d7e11c4ccfcf3b60e81e3`。
- 原日志保存五个 admission 测试通过，当前组件有六个测试定义；新增 generation 用尽测试没有因此获得执行结果。
- 原 independent_accepted / production_activation 等状态保持不变。
- 18 个 joint 未知值仍为 null，13 项义务仍 open。
- 本次未运行 evidence checker、原测试或 CI，不能宣称当前全部证据或源码合格。

前次 SHA 不等的观察本身不需要删除。它现在有了正式的来源解释和可取得的原始字节，不能继续写成“原件失踪且转换链无法定位”。

## 5. RecoveryIngress 的全仓索引命中与定点源码清单

两个原 GitHub REST 代码索引查询均完整返回，incomplete_results=false：

- bounded_ingress：total_count=3。
- RecoveryIngress：total_count=2。

所有返回源码 URL 都指向固定 660；对应已取得源码的 blob 均匹配。此范围是全仓代码索引命中闭集，不是本地逐字扫描每个 tracked/generated 文件；不以索引结果证明任意生成代码或别名机制都不存在。

### 组件创建与测试

路径 `trillionnium/crates/trnm-transport/src/proof_admission.rs`：

- 行 35：bounded_ingress 创建唯一共享 State，返回 public/recovery。
- 行 84–115：RecoveryIngress 提供 try_acquire、stop、resume；字段私有。
- 六个单测定义中四个保留使用 recovery，两个丢弃它。
- 四个保留者覆盖 public 满载隔离、stop/resume、generation 用尽、跨 lane 同 digest。

以上是源码定义，本次没有执行。

### 独立 example 的真实调用位置

路径 `trillionnium/crates/trnm-transport/examples/pon_admission_load.rs`：

- main 行 8 拥有 `(public,recovery)`。
- 行 44–51 的固定循环包含 16 个 recovery.try_acquire 迭代；每轮局部 Permit 跨同步验证调用存活，随后释放。
- public 克隆交给 scoped threads，示例使用 scoped join。
- 其输出声明保留 full_network_host=false、production_activation=false。

这是组件测试之外已定位的直接消费者。它是独立的受控示例，不是普通生产恢复 owner 的接线证明。本次只核资源能力调用，没有运行该示例或分析底层原语。

身份：2,869 B，blob `c97cbe56f8e9ce02e6232d2dd1631950078dc7a2`，SHA256 `dd7a4d9f80eff0470cd190445776cf13406079657eb19fe0ddd60fec30a869ca`。

[固定示例](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-transport/examples/pon_admission_load.rs)

### 开发服务器创建后未消费该能力

路径 `trillionnium/crates/trnm-pon-node/src/ingress.rs`：

- 行 1763：serve_inner 创建 `(public,_local_recovery)`。
- 完整文件没有其他 _local_recovery 出现，也没有该能力的 try_acquire/stop/resume 或交出路径。
- scoped workers 克隆的是 public。

因此这个已经定位的服务入口仍是“创建能力，但没有这里的恢复消费”。不把它外推为全仓不存在其他命名的恢复系统。

### 文档不是新增调用

`docs/protocol/pon-nakamoto-v1/details/ADMISSION_SECURITY.md` 的命中片段说明 host 持有独立的 RecoveryIngress。其 blob 为 `8efeb1198e5fdae90c2d2fca68490bb8eeac324f`。本次只保留这个命中片段及身份，不将文档算作 owner 执行，也未声称全文语义审阅。

## 6. 最小剩余范围

历史 log20 单文件原件绑定现在已有闭合证据，不需要新实验或改旧 manifest。当前恢复接口的剩余工程问题仍是：具体普通恢复 owner 如何在真实服务装配中获得同一 pool 的能力，并保持到实际 owned 工作结束。

本页附完整说明、历史对账、静态调用清单和来源索引。旧文件、原状态、主 Page/Git 全部未改；没有新生产通过、共识通过或能力升级。
