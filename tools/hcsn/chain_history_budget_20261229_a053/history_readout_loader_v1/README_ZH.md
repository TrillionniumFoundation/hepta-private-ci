# 只读历史字段消费入口

本入口将固定的历史特征工件送入原 2×28 加载器，生成新报告；不连接 Owner，不生成在线状态，不将二分类标签转换为 Stem 动作。

原加载器已完成独立有限资格，新入口需要自己的调用验收。实际状态以本入口的独立终态与结果为准，不能继承旧加载器的通过作为入口已经通过。

## 调用

从仓库根目录调用：

~~~bash
python tools/hcsn/chain_history_budget_20261229_a053/history_readout_loader_v1/consume_saved_history.py \
  --task-archive /path/to/TASK_EDIT_RESULTS.zip \
  --field-archive tools/hcsn/chain_history_budget_20261229_a053/history_selected_panel_v36/inputs/V32_FIELDS.npz \
  --selection tools/hcsn/chain_history_budget_20261229_a053/history_selected_panel_v36/inputs/V34_SELECTION.json \
  --reference-rows tools/hcsn/chain_history_budget_20261229_a053/history_selected_panel_v36/actual-v36-v1/science/hcsn.ROWS.json.gz \
  --output /path/to/new-consumption.json
~~~

输出父目录必须存在，输出文件必须尚不存在。命令不下载输入、不覆盖文件、不自动重试。若写入或同步失败，应保留异常及可能的不完整文件；文件存在不等于消费成功。

原任务工件取自既有 V36 完整证据包的 inputs/TASK_EDIT_RESULTS.zip：1,369,222 字节，SHA256 为 7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9。这是研究证据恢复方式，不是生产数据可用性服务。

## 固定合同

任务 archive 全 SHA 在 ZIP 解码前校验。只取原 1,536 行的已保存 HCSN 24 列，以及 unknown_bayes、clock_gate、majority、last 四列；特征整体 F64 字节也固定。原观察数据与标签仍在源工件中，但本入口不据它们生成状态或计算准确率。

权重只接受原 V34 选择的 HCSN 2×28 little-endian F32。参考只接受原 V36 的 2,417,078 字节 JSON，或实际发布的 377,260 字节 gzip；两种格式分别固定全 SHA。全部得分 F64 原字节和预测与参考一致才写出报告。

入口执行已验证 SHA 的原加载器源码缓冲区，并核对输入前后身份。此机制是进程内文件来源绑定，不是机器执行证明。输出是 binary margin，不将它当作所声明的真实后验，也不提供总体风险保证。

## 集成范围

来源工件固定至发布提交 d02b54040e63b9d44792df55f984039093bf2772；这不是“最新 main”声明。实际加入研究分支前另核其 HEAD。本候选不改旧 model.py、runtime_id、Stem.loads、Owner 缓存、lease、撤销、CAS 或重放行为。

2×24、该 2×28、Stem 的 28×(width+7)，以及新 R4 的 2×48 继续是不同合同。原 V36 的 130 行修复与 16 行损失保留；等准确率不代表逐行预测相同。在线状态连续性、真实任务动作对齐、风险区间覆盖及生产采用仍需分别验证。

源码均低于原仓库 512,000 字节规则。大原任务输入不重复加入 Git；参考沿用已发布的无损 gzip，不修改 allowlist。
