# Colab 上的完整原生时序信用复算

本目录保留一次失败的原始启动、修正后的真实 Colab CPU 运行、独立复核和可移植的原始结果重建。源代码和二进制固定在已发布的 temporal_credit_v1；没有改变科学样本、模型、阈值或有限差分设计。

## 执行结果

- 官方 HeptaRuntime 路由：hepta-compute，Colab / qiqian / CPU。
- 成功 request：cell-credit-f8053-v2-20261227；adapter job：8b0e98fe-4483-425e-9e7c-913b026e3402。
- 21 项资格记录、14 次原生调用、420,549 个逐位标量检查、480 个有限差分格点全部通过。
- 原生执行墙钟 1.962938538 秒；有限差分墙钟 10.119065436 秒；完整 harness 26.529273986816406 秒。该轮属于跨环境复算，不增加独立科学样本数，也不作性能领先结论。
- 原始完整结果为 5,101,838 字节，SHA256：c32b81837c753d7f8e901ae7aedc345668a9f3c5774a12dcd7c22ff3e63379d2。
- 路由终态 COLLECTED，compute_succeeded=true；runtime/kernel/run/release 各只有一次提交，release 终态 released。

## 独立复核与数值差异

INDEPENDENT_REVIEW.json 核对了全部 57 个归档文件的长度和摘要，确认 30 个载荷文件完全未变；18 个原始请求/输出二进制共 8,803,280 字节逐字等于原 ROG 资格运行。另按冻结设计重新计算全部 480 格有限差分商、误差与既定阈值，检查无重复、无漏项，未执行模型。

55 个资格字段和 1,042 个有限差分字段出现跨主机数值差异；所有差异均完整保留，没有非数值元数据差异。连续目标值的最大绝对差异为 8.8817841970012523e-16，连续导数最大差异为 9.740878893424454e-21，有限差分最大差异为 4.440892098500626e-12。部分字段是除以很小阈值后的误差比例，不能把比例差异当成原始张量误差。FLOAT_DIFFERENCE_SUMMARY.json 按字段列出精确二进制浮点值之差的十进制表示。

这些记录证明冻结原生信用实现的跨环境可重复性，尚不建立未来任务质量、默认生产接入、全参数学习或递归自我改进。

## 启动问题及已修复的生成器

v1 首次运行因官方启动器传入脚本自己的路径作为唯一位置参数而被 argparse 拒绝，返回码 2，没有目标产物。原始 stderr、COLLECTED 失败结果与资源释放记录均保留。

修复只在唯一参数真实解析为当前 __file__ 时接受该形状；错误路径、重复两次路径、未知选项继续拒绝。transport_0002_summary.json 保留真实子进程检查。已将同一修正写入 tools/cells/native_event_stem/eligibility_v1/payload_bootstrap.py；BOOTSTRAP_EQUIVALENCE_RESULT.json 确认生成出的完整脚本逐字等于实际在 Colab 执行的 v2，SHA256 为 e9cd691d84f9a5bf303bb38d6a4e74a41bd3813b14d5cbfea8582f69d35e4758。既有 v1 原件不改写。

## 复核原始结果

从仓库根目录执行：

    python research/cell_system_review_20261227/continuation_r3_f8053/cloud_credit_v2/reconstruct_cloud_result.py \
      --baseline research/cell_system_review_20261227/continuation_f8053/event_native_increment/temporal_credit_v1 \
      --delta research/cell_system_review_20261227/continuation_r3_f8053/cloud_credit_v2

该工具只读取已发布输入：原 v1 源脚本中冻结的 30 文件、原 raw_io 中 18 二进制，以及本目录 9 个云端文件。它验证全部文件和原归档摘要，重建完整结果；可添加 --output 指向尚不存在的目录来保存重建结果。实际 ROG 验证得到 outer_artifact_byte_identity=true：重建的完整 5,101,838 字节结果与原 Colab 产物摘要完全一致。若另一 Python/zlib 版本只改变 gzip 编码，工具会分别报告内层归档一致和外层压缩字节不一致。

reconstruct_cloud_result.py 不导入或运行冻结模型。review_cloud_credit_as_executed.py 是本次独立核验实际执行的原脚本，保留当时绝对输入位置；PORTABLE_RECONSTRUCTION_RESULT.json 为可移植重建的实际原始输出。
