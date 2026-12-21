# Learned memory gate v1：复现入口

## 阅读顺序

1. PROTOCOL_ZH.md、PROTOCOL.json：唯一主比较、监督来源、观察边界、两实例语义、量化推导与成本口径。
2. observations.py、gate.py、memory.py：真实数据生成/决策/转移接口。未生成任何训练或确认数据前先审。
3. run_study.py、metrics.py：source-freeze admission、一次拟合/seed、全量原始记录与结果。
4. verify_math.py、verify_metrics.py、verify_saved.py：不导入producer的保存数据独立校验。
5. SOURCES.json：既有项目实证/ABI的来源和适用边界。

draft_history保留首次最小协议；它们不是当前执行配置。FROZEN_SOURCE.json仅在源码完整、静态审阅结束后建立，列每文件SHA/大小。审阅者必须读取其确切哈希；脚本在任何mkdir、RNG或fit之前校验该哈希及文件。

## 运行顺序

仅在主代理批准冻结源后，于其授权的Colab/其他明确记录的执行端，使用独立subprocess：

    python run_study.py --reviewed-freeze FROZEN_SOURCE_JSON_SHA256 --out /tmp/hepta_learned_gate_run/evidence_v1
    python verify_saved.py --source . --evidence /tmp/hepta_learned_gate_run/evidence_v1 --out /tmp/hepta_learned_gate_run/verification_v1

两个输出目录必须预先不存在。只需Python标准库与NumPy；不联网安装库，不继承notebook变量。实际版本/BLAS/平台/线程环境被记录。一次运行固定8个fit，不以确认结果修改源、换seed或挑条件。失败时保留原目录、日志和原结果，不能不说明就重跑。

本来源包没有实际实验结果。应以外层provider receipt认定Colab/ROG来源，不能因目录名字声明云端完成；actual native_calls始终0。

## 原始数据布局与无损恢复

evidence_v1内每个raw_s*_..._b*.npz是8episode×512事件的科学单元。policy轴固定：

learned_float, learned_q24, learned_margin_hold_q24, fixed_centroid, always_hold, history2_no_gate, oracle_gate。

文件保留obs_q24、payload_code、event、actions、pred_provenance、head_certified、head_q24_gap。无效cue-ID为−1；其他ID指向同episode的真实时间索引。这些审计ID不反馈策略。数组中的oracle信息仅供训练或评估端。

value/valid采用可逆编码：valid=(provenance>=0)，value从同episode的payload[provenance]读取，无效时0。RAW_INDEX保存生产时每块完整value（canonical little-endian i16）及valid（u8）的字节SHA；生产者在丢弃冗余数组之前严格round-trip，独立verifier再次恢复并核SHA。保留全部错误/低margin行。若生产编码不成立，保存完整原始失败块及ENCODING_FAILURE.json后停止。

需要传统完整trace布局时，执行一条独立恢复命令：

    python materialize_traces.py --evidence /tmp/hepta_learned_gate_run/evidence_v1 --out /tmp/hepta_learned_gate_decoded

它生成包含pred_value/pred_valid的完整raw块和MATERIALIZED_MANIFEST.json，不改原evidence，不调用随机生成或拟合。该目录用于分析；正式verifier输入仍是原evidence_v1，因为它还核编码/schema/原始哈希。

成功实验的RESULT状态仅为REFERENCE_EXPERIMENT_COMPLETED_VERIFICATION_PENDING；独立VERIFICATION.json的PASS与主过程成功状态必须分开描述。PRIMARY_RESULT是固定主比较，metrics_s*.csv保留全部次要条件。COST_LEDGER区分真实共享运行、独立部署逻辑成本、参考数组及未来HIA投影；TIMING不等于独立部署速度。

## 科学限制

这是新4D监督任务，未使用确认标签训练。标签来自合成生成器，不代表系统已经获得现实世界WRITE/RESET语义。known-centroid与oracle各自的先验/特权明确列出。两个数值槽相同不代表参数、先验或运算相同。所有保持公式必须遵守初次识别与共享潜变量条件；不能把合并confusion率当作无条件保证。
