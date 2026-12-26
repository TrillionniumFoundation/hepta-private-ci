# 官方 HAR 数据固定与原预处理执行

本目录保存 V2 下载、原六源码 curator 的实际执行与元数据原件。固定原六源码和此前人工资格见 [learn_data_v1](../learn_data_v1/)。实际原始输出和收档补记一起保留。

- 官方 ZIP：61,005,872 bytes，SHA256 c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031。
- T1/T2/G2/V1/V2/E：256/256/256/135/151/445；G2重用既有训练窗口。1,243是去重窗口数，不能当成统计独立样本数，受试者分组仍是推断单位。
- T1-only normalizer：7,375 bytes，SHA256643924769365ce67ffa4a427366df67d692e5ced07a93665dbb53748d9508a54。
- 完整 prepared 21文件/4,315,696bytes，身份见PREPARED_COMPLETE_INDEX_V1.json。
- 0训练、0 Reader forward、0 native、0模型评价；E仅由curator物理准备，学习与最终评价尚未打开。

metadata-evidence-v2/HAR_DATA_PREPARATION_METADATA_V2.tar.gz 有60成员、330,521bytes，包含原GET失败和独立HEAD的69成员嵌套包、V2源码18成员嵌套包、原控制记录、两次执行GO及实际数据身份。原GET的Content-Type未被保存，保持unknown；后续HEAD和新GET的实际响应头分别保留，不能追写为第一次GET的头。

元数据包及本目录均不包含原61MB ZIP或T/V/E数值及标签payload。全部保留在ROG原目录，精确排除项见metadata-evidence-v2/DELIVERY.json。原报告“完整文件清单”的不精确用语由PREPARED_EXCLUSION_ADDENDUM_V2.md明确更正；原14项索引错误和21项补记保留，未重跑数据处理。该执行访问规则不等于同一UID下的OS隔离。

下载39.474622013s和curator12.150225158s是各自原wrapper区间；原supervisor请求/终态另存。下载未包含预检，curator也未把整个工程准备成本偷换成该区间。七方法×八种子的科学成本仍须经完整外层生产者记录。
