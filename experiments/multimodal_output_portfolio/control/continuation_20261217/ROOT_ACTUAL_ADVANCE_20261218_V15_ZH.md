# 实际推进 V15：媒体兼容修复已启动，连续内层原件完成独立复核

## 已实施及推送内容

PyAV 19.1 的单点 values() 修复、完整 v11 来源闭包、同 PID adapter 三常量变更和普通启动请求均已 ROOT 与独立 peer 审阅。17 个准备原件与全部 11 个实际 staged 文件逐字一致，共 139887 B。原失败、写入阶段的 SSH 断连、create-only 重试及完整回读均保存，不覆盖 v10。

新 P 已通过正常入口启动：desktop job 1a28cbe464c-774e-773b，request digest 2d09b33ea43eae229939a630f0e9a4e4070583fe17fd9795f3a85b27b25de169，600 s / 4 GiB / CPU100 / nice5；same-PID 剩余窗口至多576 s。启动后正常 read/status/result-read 暂受远程 SSH 通道错误阻断，当前没有可引用的新 P 终态或成功原件。接下来仍读取这个原 job 和新 v11 固定输出；没有替换 key 重放科学运行。

## 连续内层的独立实证复核

已成功的 Colab continuous signed v2 的 26 个原件共80184 B，另完成独立423项数据复核；保存的分配、有理值上下界、17个新分支节点的完整覆盖及日志／manifest匹配。8个正常例满足1/256，预设到期例返回有效[0,8]并保持tolerance=false。该复核不重新求根或重跑候选；worker898项及根调用仍保留原始自报范围。原始成功、费用与COLLECTED/released记录位于先前 a355b451 提交。

## 有限树组合器

新增331行固定有理参考及332行正常Colab包装；递归正确保留模型误差两侧、所选误差一次、终端边界与策略类差距。10个手算案例和12个非法输入拒绝均为准备中的验收条件，当前尚未执行。59项独立文本审阅通过；六个包装替换可逐字逆回原源，其余19个函数完全一致。

优先采用正常Colab CPU。第一次plan管理job 1a28cb723e6-774e-76de实际failed/exit2，523 B完整报告明确NO_READY_ACCOUNT、qiqian ACCOUNT_OR_REQUEST_BUSY，没有资源分配或科学执行。保留同一业务request-id后，在旧管理job明确终止的条件下发起一次新的可用性计划观察；管理job 1a28cbfa985-774e-7756返回launch_unknown，原digest仍8f05d473e04b667c2d4997c7d22130167ee8be779cc47ca0a9c953bf9f4e25a2，随后原job状态读取遇SSH期限错误。该unknown没有被记成新的BUSY或成功，也没有execute、换账号或调用旧desktop参考。

## 继续处理的接口

53件范围明确的生产审计已完成。真实CellHead→Group NDU桥已存在，当前canonical仍先utility后sparse；纯prepare位于run/context准入之前。已另准备六源生产增量，保存真实NDU evaluation与sparse checkpoint/signal供准入后读取；该增量的源应用及整crate验证另记，不把此证据提交算成代码已运行。

训练实际v3安装绑定已独审；v11媒体身份的两常量级联也已准备。训练与部署仍有tanh/present-mask和affine-Q24/missing-mask20及状态编码的差别，正在推导共同profile和显式降精度误差。新P、64个E forward、完整bank及训练比较仍需实际原件。

HIA原source-artifact按同key观察仍unknown；尝试正常operator退休接口得到明确binding不适用错误，没有建立fence、没有换key或编译执行。现有HIA backend/catalog身份未变，不能声称新native/refinement能力已闭合。
