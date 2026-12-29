# 自然视频 RGB 来源与因果生成过程计划

## 已实际确认的事实

这是来源和下一阶段设计，尚无视频训练、视频 decoder 资格或自然视频质量结果。公开来源是 TUM RGB-D 官方数据页及其文件格式说明：

- https://cvg.cit.tum.de/data/datasets/rgbd-dataset
- https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download
- https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats

官方说明将数据作为 timestamped RGB/depth PNG 与文本元数据提供，RGB 为真实 Kinect 图像，数据许可说明为 CC BY 4.0，代码许可另列。该阶段只使用 RGB PNG 和原 RGB 时间戳，不取预览视频、外部相机电影、音轨或音乐，也不将 depth 数组或人工运动的静态图片称为自然视频。

对官方命名端点执行的真实 HEAD 请求均为 HTTP 200，并重定向至 `https://webshare.cvg.cit.tum.de/g/rgbd/dataset/freiburg1/`。完整回执见 [TUM_ASSET_HEAD_V1.json](TUM_ASSET_HEAD_V1.json)，SHA256 `2ea94f387406658ef26fae0a0cb0b17864272ff8741a51ec8462aa981238f0ff`。该检查只确认端点、headers 和可用性，不声称已取得归档内容或完整文件 SHA。

| 官方文件名 | HEAD Content-Length / bytes | ETag | Last-Modified / GMT |
|---|---:|---|---|
| rgbd_dataset_freiburg1_xyz.tgz | 448204271 | `"1ab70def-4ae2a1dc2ae80"` | 2011-09-30 15:16:58 |
| rgbd_dataset_freiburg1_rpy.tgz | 410268381 | `"187432dd-4ae2a1aa93980"` | 2011-09-30 15:16:06 |
| rgbd_dataset_freiburg1_desk.tgz | 344011403 | `"1481328b-4ae2a151e2840"` | 2011-09-30 15:14:33 |

三份响应均为 `application/x-gzip`、`Accept-Ranges: bytes`。合计 1202484055 bytes。文件名与官方说明的 capture 一致：xyz 是相对简单的平移序列，rpy 主要是旋转，desk 包含办公桌区域的扫视；这三个 capture 的同一办公环境不能被称为独立新场景。

原 HTML 下载没有成功完成全部链接验证：第一次多页元信息请求触发 60 秒外层时限；第二次读到 HTML 大小帽；第三次在绝对 20 秒时限内读到 114688 字节并留下前缀 hash，未解析出目标 href。失败原件分别记录在 [TUM_PRIMARY_LINKS_V2.json](TUM_PRIMARY_LINKS_V2.json)、[TUM_PRIMARY_LINKS_V3.json](TUM_PRIMARY_LINKS_V3.json)。当前确切资产身份依据官方命名端点的实际 HEAD；没有把未完成的 HTML 当作完整页面快照。

## 下一步有界取源

先仅对已确认的 xyz 端点请求前 4 MiB、30 秒帽，携带当前 ETag 的 `If-Range`。必须核对 206、Content-Range 与对象版本；若服务端返回 200 忽略 Range，停止读取大文件并报告，不能静默下载全包。范围前缀留在私有输入目录，记录实际长度、SHA256、headers、耗时和终止原因。

只读 gzip/tar 流头，限制展开字节与单成员大小，记录真实 member 顺序、是否有 `rgb.txt`、完整 RGB PNG 数和实际 timestamp 文件可用性。不要按不完整字节构造成功 PNG，不解包任意成员路径，不将 prefix SHA 称为整个 TGZ SHA。如果 RGB 位于 depth 后或所需时间范围未覆盖，则这个前缀只能提供获取计划的证据，不能被当成训练数据准备完成。

完整获取三包需要独立、明确的输入预算；1.20 GB 不应塞入训练 artifact，也不在没有范围或时限的工具调用中下载。可在正常准入的 Colab 资源内流式核对完整源 hash，再只导出所选真实 RGB 和时间戳的小型私有子集；也可用已授权 ROG 的有界分段获取。版本变化、失败或断流保留为单独尝试。任何分段拼接必须先验证统一对象版本、连续 Content-Range、总长与最终整包 hash，不能仅凭相同文件名认为内容相同。

## 数据与时间切分候选

初步候选为整 capture 隔离：xyz 训练、rpy 验证、desk 测试。所有帧都来自连续真实拍摄序列，不能把独立照片、重复制静态帧或随机 feature 排成“视频”。先读 timestamp 索引、检查单调性、文件对应关系和原始帧格式，再冻结采样规则、窗口数量、resize 版本和输入 artifact SHA；在这些真实元信息到位前，下面是设计方案，不是已冻结科学运行。

候选规则是在每个 capture 的原 RGB 索引中固定每三帧取一帧，保留原 timestamp；以原始时间索引而非图像内容选择窗口。训练、验证、测试之间不能共享 capture。训练内部的相邻窗口可重叠，但须报告这种相关性，不能把每一帧当成独立来源计算泛化置信度。候选缩放到 32×32 RGB 的方法、Pillow 版本与源 PNG SHA 必须固定，明确保存原图到目标像素的变换。

拟用四帧上下文和八帧未来窗口，完整保留实际间隔与丢帧情况。原始 timestamp 的秒数与 HCSN 的 dimensionless 学习 dt 分开报告；没有单独建立时钟映射前，不声称神经 dt 就是物理视频时长。预处理后应存储真实 uint8 RGB，而不是用 latent 或摘要充当自然视频输入。

## 真正的 forward output process

候选 learned 路径为帧 encoder→原始 HCSN blocks→实际 boundary/ready state→learned RGB decoder。decoder 只读取状态，不接收原帧、encoder hidden 或真实未来帧。先用四个真实观测帧获得初态，解码下一帧，再把自己的解码像素通过同一 encoder 推进同一 HCSN 状态，连续生成八帧。每一步的状态、原始输入／输出关系与实际 artifact 必须可复核；不能先复制真实未来帧、再把包装器称为生成过程。

训练可使用真实过去帧做 teacher forcing，并向量化一条窗口中八个 next-frame 目标；推理须另测从同一四帧初态出发的八步自回归 rollout。两者分别报告，不能用 teacher-forced MSE 冒充自由滚动质量。原先针对固定未来驱动的收缩推导不自动涵盖“decoder 输出重新进入 encoder”的闭环，需要另测扰动传播或单独证明。

对照应包括近参数量的两层 GRU、last-frame persistence、按最后两帧像素差作线性外推并 clip 的简单基线。复制上一帧明确只作为 baseline，不能代替 learned decoder。近参数比较仍需报告实际 forward MAC、训练目标数、CPU/设备时间，不能把参数相近写成计算完全相同。若状态瓶颈解码不消费末层 gate/out，继续显式冻结未被使用的参数并报告执行成本。

## 资格与结果保留

实际持出未来 RGB 的逐步 MSE、MAE、PSNR，以及整体误差曲线要分别覆盖 teacher forcing 与八步自主 rollout；不得只报告最有利的一步。验证只选冻结候选 checkpoint，测试 capture 不用于配置选择。静态保持优于 learned 模型、误差累积、颜色均值坍缩或输入顺序作用消失，均作为结果保留。

独立重载需绑定模型配置、checkpoint、源文件和私有数据 SHA；验证真实上下文→actual state→decoder 的梯度与更新，零 state、交换 state、反转真实观测帧顺序等干预，以及实测的自主帧反馈路径。私有 artifact 保存实际 RGB frames 和仅由这些 frames 编码的无声预览；无音轨内容参与输出。公共仓库只存代码、来源、原件 hash、聚合结果与日志。

## 仍然开放的阻塞

尚未获得完整源 RGB/timestamp 子集，也未执行任何视频训练。数据入口、模型源码、预算和实际资源合同需在来源准备后正式冻结。即使本单模态过程完成，它仍不能替代四模态同上下文配对、跨模态共享模型训练、校准 NDU 效用以及动态最优 output portfolio 的真实闭环。
