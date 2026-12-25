# 独立 Native 输入物化与离线准备实际结果

独立 checkout 已精确固定 Final Native V3 提交 ca4bf923d0be4ce3679f4a067134b1d0a81513c3。
获取和物化均实际退出0、输出完整持久且双EOF；取得时 tracked 状态为空。
PREPARED.json 完整保存6个真实案例的输入、18项Native来源闭包及原锁文件身份。
此阶段的Cargo、编译、Native执行和旧Rust测试调用均为0。

## 原始文件

SOURCE_ACQUISITION_RESULT.json、PREPARED.json 与 MATERIALIZATION_AUTHORIZATION.json 是原完整字节。
OFFLINE_PREPARE_V1_FAILURE.json 是后继离线监督器v1的完整原始失败。
ORIGINAL_FILES.json 记录这4个文件的原长度与SHA256。
ACTUAL_EXECUTION.json 来自根已完整读取的实际H终态和双流EOF；完整原工具回包仍在原ROG任务目录保留。

## 准备失败及后继工作

离线prepare_owned H1a2a555e2fa-d253-16be6 actual1，Landlock ABI8约束成功后，47个harness文件已复制。
复制warm Cargo缓存时触发COPY_CAP；原门组合限制为2GiB及30,000个文件，原失败未保存copy meter。
失败在末次空间扫描之前，storage_samples=0，native_after也未到达；不把采样边界当作已证明空间峰值或后验源码检查。
wall38.39355916087516秒，parent CPU3.815704363秒，无子进程CPU，Cargo/编译/Native/旧Rust tests仍为0。
后继工作采用独立v2闭包、按锁定依赖选择压缩归档/index/Git缓存，并保留原v1失败；新执行需绑定完整新源码与边界。
已有输入物化不等于Native构造/readback成功，也不提供F64误差界或真实多模态backend证据。
