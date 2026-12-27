# 不带跨会话历史的独立状态包

保留 direct_compose_needed 的训练固定顺序、终态模型和附长度请求，使用
direct_compose_patch 的握手及逐帧确认。所有 295 帧、14 种编码均还原成
逐字节相同的规范状态。没有接收端业务库、先前轨迹字典或跨用户缓存。
字段编号仅取自已固定公开模型的属性名。航空有 49 个字段、662 字节，零售
44 个字段、555 字节。若未预装，另传 4 字节长度和字段表一次，或回退到
独立 zlib。版本不符则拒绝。

| 格式 | 航空字节 | 零售字节 | 航空 CPU 毫秒 | 零售 CPU 毫秒 |
|---|---:|---:|---:|---:|
| 原帧 | 250,830 | 525,332 | 0.151 | 0.494 |
| zlib | 48,025 | 190,617 | 5.061 | 12.641 |
| zstd 3 | 49,187 | 201,434 | 1.758 | 6.354 |
| zstd 10 | 46,015 | 194,672 | 10.500 | 16.752 |
| 去除双层转义再 zlib | 46,053 | 183,525 | 19.831 | 48.383 |
| MessagePack 再 zlib | 45,991 | 191,746 | 19.518 | 59.524 |
| 字段编号后 zlib | 36,465 | 155,085 | 24.963 | 116.893 |
| 字段编号后 zstd 3 | 35,557 | 160,279 | 32.957 | 83.031 |
| 逐帧选最短 | 35,024 | 155,331 | 92.926 | 242.166 |

表中首批按已安装字段表处理。额外传字段表时，航空混合共 35,690 字节，
零售字段编号后 zlib 共 155,644 字节。零售混合为每帧增加模式字节，合计
比固定字段 zlib 多 246 字节。保留全部格式、最大包、首次准备成本及迭代
时间的明细。计时中五次轮换的完整请求列表包含编码、内存副本和接收端完整还原。

按 CPU 加理想串行传输时间比较已就绪的 14 种格式。航空随传输加快，
耗时最短者依次是混合、字段 zstd 3、字段 zlib、zstd 3、原帧，
切换点约为每秒 8,888、113,587、548,247、125,502,588 字节。
零售依次为字段 zlib、字段 zstd 3、zlib、zstd 3、原帧，切换点约为
每秒 153,389、430,997、1,720,683、55,272,828 字节。
这些交点是实测 CPU 的条件推算。保留任务和先前使用的是同一批模拟。
本阶段未进行网络传输、用户接入、操作批准或支付。

在 research/cell_utility 运行，TAU 沿用 direct_compose_state。
本机 msgpack 1.2.4、zstandard 0.25.0 和 zlib 1.4。两种读取顺序的确定性
输出相同，五项测试通过。时钟另存以免覆盖归档结果。

```sh
p=neuro_joint.relay.direct_compose_schema
r=neuro_joint/relay/direct_compose_schema
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" score "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.timing" "$TAU" > /tmp/compose-schema-clocks.json
python3 -B -m unittest "$p.test_schema" "$p.test_results"
python3 -B -m "$p.report"
python3 -B -m "$p.envelope" | cmp - "$r/envelope.json"
```
