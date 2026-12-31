# JD019 consumer：一次性提案退役与新模型轮次

这是 **LOCAL 合成协议资格**，不是手机或 Android JAR 验收。冻结018和发布分支未修改。

新协议仅接受精确 `GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED`。
旧提案必须尚未 claim、尚未输入，仍处于原任务、原 gate、原总体截止时间内，且有剩余模型轮次。
最多退役一次；前缀仅允许零输入，或恰好一次已独立核对读回的认证浮层关闭。

consumer 核对退役、一次完整新观察、新数值决策、新提案选择、原 dispatcher 准入、
原输入回执、效果读回和状态提交。原去重集合、消耗轮次、输入次数和已提交状态均保留。
新提案使用自己的原1500ms选择窗口及原16s准备公式，旧提案没有续期。
旧 NODE/FRAME 恢复函数 AST 完全保持，完整旧 FRAME 链仍受旧16s窗口约束。

## 实际范围

- 235 项当前检查：原018的60项合成子集，以及175项新协议和旧边界检查。
- 2 项冻结018对照：旧 FRAME 结果一致，旧 consumer 拒绝新协议。
- 2 项旧候选反例对照：已耗尽模型预算的退役前缀，旧候选误接收、当前候选拒绝。
- 完整原最终输入 validator 参与执行，没有替身实现。
- 正例含无认证/已关闭认证两条完整链、7种中断阶段和一次非首页完整观察。
- 7206ms观察耗时为显式合成条件；旧16s门仍拒绝超时回执。
- 独立再生成源码与实际受测候选逐字节相同。

私有 NODE 110项和旧认证原始观察40项未在此环境重跑，不计入235项。
全部输入为合成数据；没有本轮手机 UI、个人信息、SDK二进制、凭证或签名密钥。
未执行模型、手机、H命令、生产Java编译、实际App JAR测试、签名或安装。
App r2 完整差分独立反向应用后匹配冻结018摘要；缺源类没有被重建。

前一轮233项输出的 `new_protocol_qualified:false` 原样记于
`PRE-FREEZE-LOCAL-RUN-21568.json`，没有被改写。
最终资格明确区分 `new_protocol_locally_qualified:true` 与
`actual_application_jar_qualified:false` / `phone_success_demonstrated:false`。

## 复跑

```bash
python3 -B qualify_consumer.py --out /absolute/path/to/new-qualification-directory
```

输出目录必须尚不存在，父目录须存在。入口先验证全部固定文件，然后再生成候选、
执行235项测试与旧版本对照，并保留ARGV、stdout、stderr和RESULT。
可加 `--consumer /absolute/path/to/staged/ordinary_hcsn_jd_workflow.py`；其SHA仍须与本候选一致。

```bash
python3 -B derive_consumer.py --out /absolute/path/to/new-reproduction-directory
```

冻结后禁止省略 deriver 的 `--out`。实际App/JAR及手机验收由后续阶段完成。
