# ROOT 全量接收：private V1 原工程失败

本目录保存 run50354880829 / job155341481176 / artifact17260824629 attempt1 的完整原始ZIP及16个文本原件。没有重跑测试、编译、训练或候选。
固定源8c4bc467385f24206fce64d2c05f9e4b4758f16b，树14ce29df470d5c07352d0cdb875ffe1744d0fd5b，工程事件80d660b80430a0820a7f04ac8046baedf67133b7，格式基线2bc2d45fb1d138c76a51160e2e8d8b911242f66b。

## 实际结论

原 just test 命令在1200秒上限后实际1200.516010761261秒退出143，状态timed_out，进程组已不存在。
留存stderr仍处于编译阶段，未观察到完成编译、nextest Starting/Summary、JUnit或测试用例计数。
因此本次既不能称编译成功，也不能称新增用例失败；不能移植其他旧run的SUN_LEN、missing codex或wiremock症状。
fix/fmt均not_started；失败门禁/最终上传原件不是测试通过。
完整64固定源文件1067611 B在source/before_test/final三份逐字相等；test_source_unchanged=false是未达到测试成功后赋值的位置，不是这些字节已发生变化。
29条原监督命令均有group_absent=true；清洁最终工作区与postprocessed_content_tested=false均保留。

## 根独立接收范围

ROOT实际执行独立纯数据读者一次，exit0；1177项检查全部通过。读者只使用Python标准库读取ZIP/JSON/UTF8、CRC及hash，未import/AST/执行任何候选模块。
完整ZIP1295958 B，SHA619a79adb25cf5416fb32da961cf593f869802119fdcf10c08e6b8a765e3b94b，Git e10c0dd5fd3fe51d8e44c510e52b4587324eaf81。
295个唯一成员、展开5008359 B，每个成员完整读取并核CRC/SHA/Git，289项内部manifest逐项核，另保留5外层原件与manifest本身。
发布的16个文本全部重新核UTF8字节长度/SHA/Git；属于ZIP的单独发布文本还逐字对照ZIP。
64源pins的三份文件全部独立重新哈希；真实timeout/cleanup/fix/fmt/无JUnit字段从原件重新判定。
ROOT结果保存在ROOT_RECEPTION.json；作者独立1215项报告和原始接收索引也原样保留，两个读者检查计数不能混写。

## 与后续门禁的关系

这次原失败已经闭合接收和定位，科学效果/新增Rust功能验收仍开放。
private V2 采用另外已冻结的真实CLI构建和短TMP路径协议，有自己的source、预算、run50367523849；本run不验证该新协议。
截至本次根观察，private V2、cache V3、NDU scalarization门仍queued；没有取消、自动重放或把队列状态记为通过。
