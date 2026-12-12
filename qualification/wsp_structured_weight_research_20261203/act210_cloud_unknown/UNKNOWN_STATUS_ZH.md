# ACT 五表示消融：原 Kaggle 提交仍为结果未知

科学协议、全部固定输入及执行 owner 已在提交前冻结并保存。通过正常 HeptaRuntime create-only 私有 Kaggle 接口只提交一次：request `root-20a6-act-representation-20261203-v1`，源文件 1,529,958 字节，SHA256 `32907e87e5ebb5932b6c0a8faa231d25a7b9b094c962598ec888f8f2f28cbdbe`。未开启 Internet，未提交第二个 request。

本地 durable job `1a239aab3ff-e37d-227d` 完整退出 1，报告 submit 的 HTTP 400 / INVALID_ARGUMENT，并明确 `remote_effect_unknown=true`。这只证明客户端没取得确认，不能据此判断远端没有创建、没有运行或成本为零。

随后沿正常接口对同一原 request 做了一次只读 resume。该 job `1a239ad775c-e37d-2296` 完整退出 1，get 返回 HTTP 403 / PERMISSION_DENIED，拒绝权限为 `kernelSessions.get`。只读调用自己的 `remote_effect_unknown=false` 不会消除原写入的 UNKNOWN。

当前没有 ACT210 科学结果、原版本回执或可核对的远端成本。400 的原因未确认，源文件大小上限只是假设，不能作为事实，也不能据此改变限制或换身份重复提交。此证据包保留两次完整本地结果、源上传身份、执行前冻结包和审查勘误。

## 独立保留的 owner 审查勘误

后续静审发现原 cloud outer owner 在初始进程隔离检查失败后的通用清理路径，可能对原先已有的子进程进行操作。根代理和初始 peer 未在首次批准前发现此缺口。原审查意见原样保留，附新增勘误，不把原意见回写成“从未批准”。未知原提交的源字节没有修改或重发。本项是静态源缺陷发现；目前没有证据证明该路径在远端发生。

后续 owner 的清理已采用“确认本次创建的进程组后才允许清理”的范围，但不能据此回溯宣称这个未知原提交已被修复、取消或完成。

其他科学与实现工作继续推进。当前阻塞具体是原 Kaggle 写入效果未确认且正常状态读取被拒绝；它不证明所有 Colab/Kaggle 资源均不可用，不取消已经完成的实际检查点、Rust 资格或先前原始 Kaggle capture 结果。
