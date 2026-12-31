# Active Cell 原件分块成本核算 V1

已保存的old/new NPZ均为156744 B。21个数值张量中只有readout[8,70]一个F32字从0变为1/16；4 B参数字中2个字节值改变，20个其他数值张量保持。metadata的identity和parent改变了121个字节值，连同容器字段，全NPZ有139个字节值改变。该数值编辑来自既有资格原件；本轮只读文件，0 NumPy导入、0模型/求解器调用、0网络请求。

| 布局 | 块大小 | 总块数 | 改变块数 | 完整旧缓存下新增payload |
| --- | ---: | ---: | ---: | ---: |
| 单一NPZ | 4 KiB | 39 | 2 | 8192 B |
| 单一NPZ | 16 KiB | 10 | 2 | 25672 B |
| 单一NPZ | 64 KiB | 3 | 2 | 91208 B |
| 单一NPZ | 1 MiB | 1 | 1 | 156744 B |
| 单一NPZ | 4 MiB | 1 | 1 | 156744 B |
| 各NPY独立对齐 | 4 KiB | 57 | 2 | 5318 B |
| 各NPY独立对齐 | 16 KiB | 30 | 2 | 9302 B |
| 各NPY独立对齐 | 64 KiB | 22 | 2 | 9302 B |

22份NPY合计153670 B，NPZ另有3074 B容器开销。各布局均用完整旧缓存和新块逐字重组，结果与新文件相同。16 KiB逐文件布局的新增payload约为完整NPZ的5.93%。尚未计入manifest、校验材料、协议消息、发现、重试和持久化；跨版本缓存复用也尚未由现有客户端实证。冷缓存仍需取得全部必需内容。

BEP52规定piece length为不小于16 KiB的2次幂，非空文件按piece边界对齐。本表4 KiB仅为内部缓存核算，不是BEP52兼容piece。16 KiB行符合粒度约束，但本轮没有生成torrent或实际peer流量。[BEP52](https://www.bittorrent.org/beps/bep_0052.html)

BEP5提供peer位置发现，BEP9支持从peer取得metadata及magnet启动。长期完整模型可用性仍须独立保存者、服务和修复实证；磁力标识本身不能替代这些工程条件。[BEP5](https://www.bittorrent.org/beps/bep_0005.html) [BEP9](https://www.bittorrent.org/beps/bep_0009.html)

## 架构建议与后续测量

保留NPZ作为兼容导出，分发层可使用固定模型版本的Cell清单和typed tensor块。清单必须明确完整Cell集合、依赖、dtype/shape及runtime profile；接收者核齐内容后，由原Owner沿已有授权/采用流程切换。发现结果只提供下载候选；各节点各自的“最新Cell”不能自动拼成已定义的模型。

old/new语义identity分别为18c8b3ddd023388f02e6f7ab41d611070a6fa5a3d450d5a5fe68c2b972abc3bf与ad480fa7f4a8cf2d7e999ef2b803da65a866f31ec5b1a16217bc5eee91c87fd1，它们不同于NPZ文件SHA256。新metadata.parent指向旧identity。普通native选择、请求映射、授权、FinalUse及结算仍需接线。

网络更新速率受可用净字节率除以完整每次通信字节数约束。本表只核payload。编辑、验证、共识、持久采用和下一请求也限制整体有效吞吐，不能据此推出链TPS。原资格三个回执共59524 B、租约1352 B、DB为200704→397312→442368 B；这些是不同统计单位的总量，须在后续全流程实验单独计量。

下一组固定同一old/new与普通消费者，测冷/热缓存、缺块、错版本、断源重开与回滚，记录wire bytes、请求、重复字节、验证CPU、IO、内存、加载时延与首次消费。多运营商保留和掉线修复另验。

完整二进制原件位于Library：libfile_fde3_f-bacbce79aaf88191bb225820264f26d0_8da960a3c0b48191a74898256d846263。本包保存只读脚本、8种布局完整CSV及块位置/长度/摘要JSON。原件核算前后全文相同；0新训练、0网络实验，尚无生产吞吐资格。
