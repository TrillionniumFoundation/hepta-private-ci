# 固定普通 B 的七模式证明与源码计划

本批18×94保存logit词，在完整94维 |β|≤1/16 盒内，普通RN64+首argmax恰有七种完整输出模式。92字符全盒排除；六组相同原词同步，六舍入不确定带严格分离；七个带外dyadic见证保全。RN临界带共同平移不会被假定消去。

原零头为全105模式，A实际law最优候选为全97模式。本轮没有B/codec/J或新oracle运行，未判断普通paid J最优模式；原A/B及旧状态未改。

THEOREM_AND_SOURCE_REVIEW_ZH.md 给完整证明与head→bundle→J依赖，GROUPED_PARTITION_RESULT.json给原词/余量/见证，SEVEN_ENDPOINT_MINIMAL_SOURCE_PLAN_ZH.md给后继最小变更。计划一次N2/七头：58commands、56contexts、231callbacks、126bundles/504payload、329CE/658rawzero；decode含公共8次共1016。每端点1224语义ACK，七次前置全读+一次关闭全读。归档容量/耗时未获实际资格。

七个真实binary64词的操作性最大值与理想实数NDU区间最优分别报告。后者须最优下界超过其他上界；重叠/并列不能隐去。两类新actual均null。

新脚本仅保存词/Fraction/AST计数及组装metadata；原科学函数未import/执行。源码全文/部分/仅身份范围见SOURCE_READ_SCOPE。delivery内为完整ZIP、HANDOFF及上传后IMMUTABLE_BLOBS。无tree/commit/ref操作。

## 根线程独立实际核验

verify_saved_partition.py 已真实通过10,590项检查，完整53成员原件、18×94原词、六组同步、92字符排除、七个dyadic见证与保存A候选的独立RN转换全部核同。共同平移改变RN边界赢家的反例也已独立核验。CPU为0.163359571秒，外层墙钟0.21348679199581966秒，退出码0、stderr为空。没有调用原head、codec、native、模型、target或J。普通机器J最优及理想实数NDU最优仍为空。

完整证明见THEOREM_AND_SOURCE_REVIEW_ZH.md；真实七端点接口和精确调用/retention计数见SEVEN_ENDPOINT_MINIMAL_SOURCE_PLAN_ZH.md。本结论覆盖当前固定18节点及原codec下的完整94维偏置盒，不扩称一般输入、encoder训练或多步动态策略最优。

## 复现

在新的空目录解开ROOT_SOURCE_AND_ORIGINALS.zip，将PEER_SOURCE_AND_ORIGINALS.zip原字节复制为inputs/PEER_COMPLETE_ORIGINALS.zip，执行 `python3 -I -B -S verify_saved_partition.py`。原实际输出保留于original_execution/；新检查只创建ROOT_SAVED_PARTITION_RESULT.json。检查器强制CPU4/5秒、AS192MiB、墙钟10秒。所有文件完整身份见MANIFEST.json。
