# 原 B 首次失败的完整独立只读验收

**只读审计 PASS；原科学 B 保持 FAILED，未补跑任何模型、native、codec、评分或目标载荷。** 唯一审计 job `1a2b710db54-d253-3ce78` 正常 exit0、完整持久日志320/0，604项检查通过。审计约0.159秒、峰值RSS42820KiB。

原科学 job `1a2b70297f3-d253-3ccb1` 是 failed1，正常两流174/311；科学子进程两流176/4994完整，无超时或自动重试。46个science归档成员及101个control成员对展开原件完整SHA、CRC、EOF核验；76源与6执行器、source-after相符。原档留在ROG，没有将可能含监督的descriptor正文复制到公开报告或Git。

## 第一错误与保存前沿

ordinal2、3的两份descriptor都完整返回、解析并准入，共6个成功named调用。随后ordinal2 mode0载荷首次访问 `private_after_A_R/02/private/targets/0.raw` 时FileNotFoundError。因此不是第一份descriptor失败。载荷返回0、decode0、retry0。外层baseline_score的target_release也失败，两个phase合计8次调用尝试、6返回、2失败。targets有18logical/36capture-frame，baseline_score有10logical/20capture-frame，全部56物理帧与两个GROUP_CLOSE的typed/ACK均核验。保全成功不把失败phase改为成功。

## Native与科学调用分账

worker在目标callback之前已启动。原件保存start请求/返回、HELLO请求/返回和失败终态共5项callback，PID2531909。HELLO是1条真实协议命令、context0，之后abort，exit−9/terminated_on_failure=true；无QUIT、LINEARIZE或VJP。不能从modal reserved/returned_work全0推出native进程未启动。新模型forward、硬输出、训练更新均0；training/shared/Direct/summary均未进入。A已完整恢复和校验，没有重做A生成。

附加本地wire检查第一次误将request_sha256当作含LF整wire的哈希，保留该只读核验失败。原native_c0_client明确request body不含LF取hash、response含LF取hash；按原规则已分别核对，不改任何科学原字。

## 预算

原A work110.95357892313041秒；失败B work79.78874542890117秒，共190.74232435203157秒，原1200秒合同按保存值尚余1009.2576756479684秒。B用户CPU73.509759秒、system1.097935秒、峰值RSS472820KiB；outer wall82.4531178700272秒。阶段协调器elapsed0.42695572902448475秒。较长时间含A准入/恢复等，不全部归因于模型或I/O。失败目录没有ACTUAL_WORK_TIME.json；使用实际PROCESS.work_wall_seconds，不伪造成功路径文件。

未来修复须新来源/授权与独立normal；本报告未启动或授权恢复，不覆盖已发表失败。公开紧凑包为源码、完整normal控制、全成员身份、56帧typed元数据和native协议原词；descriptor正文及原科学ZIP仍为私有原件。
