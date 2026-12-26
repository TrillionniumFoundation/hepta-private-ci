# 原生加权条件律实现与实际核对

新增私有加权条件律模块、独立8项测试及研究lib的4个导出。原5数值模块、原等权API、真实类型依赖、生产准入和consumer均保留。

最终正常作业 1a2b312f916-d253-30e99 exit0，日志完整durable；25项全过（8新增、17原字数值链测试）。两次先前失败永久保留：第一次依赖projection遗漏2个原嵌套模块，0测试；第二次25项中24过，相关2D夹具误用bit-equality。第三次仅把该非二进制缩放质量夹具接回事前close=2e-12，全部解析常数和Q24精确门不变。开发全过程合计50次测试调用，不将失败次数隐藏为一次首跑。

实际构建是隔离Cargo数值projection。原hepta-types非测试闭包及5数值模块原字，未使用假Digest/authority/regression；源码闭包、真实离线依赖Cargo.lock与所有stdout/stderr留档。此结果不代表完整hepta-ndu、workspace、Bazel或运行consumer CI。未修改生产Cargo文件、RunStart、调度、DENY_ALL或任何Git ref。

最小应用补丁在NATIVE_MINIMAL.patch；源对应固定研究base 8f2b580047987cd78ae07906e10191863797acf0。生产仅3文件。CONTRACT_ZH.md说明人口矩、Rate单位、正质量表示丢失拒绝、数值误差边界与来源责任。原始数值及两个失败不能由普通浮点测试冒充严格误差/统计校准证书。
