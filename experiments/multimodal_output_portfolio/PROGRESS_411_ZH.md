# 411：保存窗口的类型边界修复

正常作业1a2b3564925-d253-31beb实际FAILED，10.752秒、完整0/1420字节、非超时。原729成员归档及Range/window验证已通过；随后selector比对失败，环境扩展与export尚未运行。原八份控制、95874字节/30成员失败归档和九份未改源均保留。

原private_windows返回tuple[16]，行内video offsets也是tuple；另存JSON副本将其写成list。新v2严格要求原tuple，只在row/trace/video/audio与plain JSON副本间使用原canonical投影。内部typed row/request、payload、codec与时间戳约束不变。五源逐字未变；runner仅改三个版本字串。MF为ad479f93d1821ea40e3b88ffdfb532f54f675bd14e35370816c1bb213c69434b。

第一次源码物化路径错误在创建根目录前失败；修正一个输入路径后，正常1a2b35bbacf-d253-31d11完成九源/五AST、359/0完整日志。68127字节/17成员静态归档已保留。两个准备作业控制均在READY交接，零GET/codec/model。新v2实际验收须在本次Git发布绑定后执行。

[源码与失败审阅](natural400_first_range_window_20261226/saved_window_admission_v2/preparation/ROOT_SOURCE_AND_FAILURE_REVIEW.json)记录完整边界；[当前CI观察](audit_20261226/root_actions_410/OBSERVATION.json)保留410四run/九queued job，runner_id=0、steps为空，排队原因未确证。没有修改runner或审批控制。

有界模型续接、剩余15原窗口、原生recursive_ndu接线继续并行推进，原始完整全模态目标尚未闭合。
