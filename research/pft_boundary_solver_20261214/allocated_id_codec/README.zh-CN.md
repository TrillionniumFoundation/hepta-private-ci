# 已分配 ID 的无损传输增量：真实包结果

实际收回的 ROG 包从 **27,804 B 编码为 2,072 B**，实际 Colab 包从 **27,830 B 编码为 2,098 B**。两者解码后都与原完整包逐字节相同，原验证器得到的角色与全部规范矩相同。实验在审阅宿主执行；当前两宿主基线 worker 仍使用原完整包，本结果没有被写成已经上线的网络加速。

协议先于实现与首次执行写定，原核心、资格脚本和真实 ROG 输入在首次执行前冻结。Colab 回收后另建输入/薄调用器 manifest，再只运行新 Colab 输入；没有重跑已经完成的 ROG 和 9 个拒绝控制。原基线与两项已发 worker 均未改动。父任务完成了编码核心的独立逐行审阅，未报告实质问题。

## 原理与边界

共同契约从包外固定 epoch、角色、offset、count，原接收器已经要求包内全部 ID 恰好等于 `ids_for(common, role)`。因此 ID 列表属于接收器已知的字典。编码器保留 body 的所有其他字段，用原完整包 SHA256 替代原 `body_sha256`；解码器按可信共同契约恢复 ID、重算原 body 摘要，检查恢复整包的原 SHA，随后调用原验证器。

设 P 为原验证器接受的规范包。原验证规则保证 P 的 ID 列表就是字典值；其余 body 值没有修改。重建的 body 和原 body 相同，决定性的 body 摘要也相同，所以完整原规范 JSON 逐字节恢复。该等式本身不需要把 SHA 无碰撞当作数学公理；将 SHA 用作传输内容变更检测时，仍依赖它通常的内容绑定假设。

这只消除了**可信 owner 已明确分配的 ID** 的重复传输。它不能处理任意 ID，也不能由 count 推断未经分配的身份。接收端仍会构建并检查 O(n) 个 ID；内存和原验证器工作不会消失。共同契约从包外分发并固定的成本、源部署、控制面、归档和回执也没有被计入这张载荷表。

## 固定结果

| 输入 | 原完整 JSON B | 紧凑 JSON B | 减少 B | 紧凑/原包精确比例 | 整包往返 |
|---|---:|---:|---:|---|---|
| 实际 ROG，384 行分配 | 27,804 | 2,072 | 25,732 | 74/993 | 逐字节相同 |
| 实际 Colab，384 行分配 | 27,830 | 2,098 | 25,732 | 1049/13915 | 逐字节相同 |

两角色的 ID 数组均为 25,729 B。删除 JSON 的 `sample_ids` 项连同 key、冒号和分隔逗号减少 `25,729+14=25,743` B；把外层 key `body_sha256` 换成 `original_packet_sha256` 多 11 B，净减少 25,732 B，与实际输出相同。包内原有矩、坐标映射和其余元数据没有压缩或删改。

同一审阅宿主、Python 3.12.16 的单次函数跨度如下。这些数值包含函数内部源 hash、共同契约检查、规范 JSON、ID 生成和原验证器，排除模块加载、输入文件读取、结果写盘；不用于估计稳定吞吐或总训练成本。

| 输入 | encode wall ms | encode CPU ms | decode wall ms | decode CPU ms |
|---|---:|---:|---:|---:|
| ROG | 5.585611 | 5.580099 | 5.778184 | 5.780068 |
| Colab | 7.069299 | 7.067644 | 5.898603 | 5.900531 |

9 个先定拒绝控制全部符合预期：分配外 ID、错误 body 摘要、两个方向的非规范字节、紧凑 body 重复携带 ID、改矩但保留原摘要、错误整包摘要、不同 epoch、错误外部 common pin。

语义真实性反例仍然接受：对 Gram 的 (0,0) 加 1 并重新计算摘要，原验证器和 codec 均接受，规范矩确实改变。该反例随结果保留。本增量没有新增统计真实性、发送者认证或隐私保证。

## 可复核身份

| 文件或输入 | SHA256 |
|---|---|
| `allocated_id_codec.py` | `32b53ac904454bfcf5e2e01f85a969ed89789c817ce2e040c857fa5e21fb8b99` |
| `qualify_codec.py` | `08b123448704beefc21dd06fcfb924d33ca2e18cd6d0357eb8dc848a12600e9a` |
| 首次 `source_manifest.json` | `67cab2eb17aa0bfcad9c86c44b127ba36408c7edad42c8a2d643bb6200af0d51` |
| 原 actual ROG 包 | `e19a5ea799c42657fe48d202c41d187ada09c615567e8d01bc511a7249b013d4` |
| ROG 紧凑包 | `8a5aab338f9d9f00956f5f9402be6bdd707e7d3f3419a20eb6abced9ca64238a` |
| 原 actual Colab 包 | `cfaa075450b9d42e1a70665173f4bde033ba5c5425b2794bf7e033087daabacd` |
| Colab 紧凑包 | `6636dcc898499d2de7af67ce5d998fcbd4880740a5c23f8e3a5b4a8ddbd9afed` |
| 追加输入 manifest | `e9d0bbdf101395d83a1f284065770467a486a0ab5ec96db9cd41a9a113c46df7` |
| 追加源码 manifest | `f5dd778702bf153dbbf88ac78cf80a85782a03d1059bc41ede1800d5fb9bb71d` |

完整固定结果分别在 `first_results/results.json`、`additional_colab_results/results.json`，相邻保存实际紧凑包。两个输入 manifest 记录原云 request、job 和收回 ZIP 的身份；原 ROG 9 个 ZIP 成员与 Colab 10 个成员已经独立核对。

## 接口与复现

核心接口为 `encode_allocated_ids_v1(peer, common, expected_common_sha256, full_packet_bytes)` 与 `decode_allocated_ids_v1(peer, common, expected_common_sha256, compact_bytes)`。`expected_common_sha256` 必须由调用者在包外固定，不能直接取收到包声明的值充当可信来源。

目录迁入仓库后，默认相邻目录应为 `peer_round`；也可传 `--baseline-dir`。核心没有磁盘路径依赖。资格输出必须选一个不存在的新目录：

```bash
python -B research/pft_boundary_solver_20261214/allocated_id_codec/qualify_codec.py --output-dir /tmp/allocated-codec-rog-review
python -B research/pft_boundary_solver_20261214/allocated_id_codec/qualify_additional_packet.py --output-dir /tmp/allocated-codec-colab-review
```

首次科学源和协议不因为追加 Colab readback 而变化。`qualify_additional_packet.py` 是单独冻结的薄调用器，只调用原 `check_actual`，不增加拒绝控制或新的数学阈值。这里完成的是既有分配前提下的无损逻辑载荷编码；是否值得部署还应结合真实网络延迟、共同契约分发和完整执行成本决定。
