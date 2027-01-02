# 原 Rust 验证失败与窄修

[原运行53267873539](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53267873539)保留为失败。编译成功，实际执行319个测试：318通过、1失败；nextest另报1个跳过。新增三个身份绑定回归均通过；唯一失败为durable drain的错误身份断言，框架原有的第二次尝试也失败。TEST退出100，FIX与FMT没有进入。

708项保存数据检查确认：209件原文件、208条完整文件记录、47个子命令的原EOF/退出/进程组终态、四次源码快照、24个固定构建输入及两个原后镜像均接合。它没有执行Rust或重跑原工作流。源和日志保留在[完整原归档](https://chatgpt.com/library?file_id=libfile_fde3_f-23a4f14468e0819191549f54be5c39cc_8da960a3c0b48191a74898256d846263&account_id=personal)；逐件census与原JUnit在ARTIFACT_CATALOG中。

## 已确认的源码原因

测试用普通文件写入创建损坏的DRAIN.v1，却没有建立owner要求的私有权限前件。实际读取先检查权限、再检查内容身份。因此该测试可能先触发PathBoundary，而未抵达它要求的IdentityConflict。
原失败日志没有记录返回枚举和umask；这里是源码原因分析，不声称历史实际枚举已被观测。

[修复a8ccb796](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a8ccb79679b3dd58e345592cbf9cc65b40abb67e)只把该Unix测试的文件创建改成create_new与0600，保留原损坏字节、两处精确IdentityConflict断言以及draining/ready后态。新增失败时Debug输出，生产权限检查保持原样。

源unified diff统计34add/14del，Git统计33add/13del；完整前后文件逐字相同，只是差分的未改行对齐不同。根先保留严格计数不符的中止记录，再全文核对并续接同一个已创建提交，未另造代码版本。

## 后继正常验证

新的V2验证绑定三个后镜像：原四身份绑定的两个文件，加上本次drain测试文件。完整main554作为原基线，后镜像真实暂存后按原TEST→FIX→FMT执行，原nextest retries=1和资源上限保持。
其[新入口2b6c38e1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2b6c38e11bf482bde8650d43e75f12b43cffad01)对应[运行53271964125](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53271964125)；本报告只记录已发起，结果须取该新运行原件。
原四绑定通过三个回归，不等于整个原Rust门通过。新门也不替代owned scalar exporter、真实费用或模型收益验证。
