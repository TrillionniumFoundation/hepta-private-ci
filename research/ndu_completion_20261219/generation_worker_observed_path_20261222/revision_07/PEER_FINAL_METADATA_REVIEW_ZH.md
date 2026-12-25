# Worker warm v7 最终冻结接线独审补充

## 结论
限定本次最终 metadata 与已封七核/FIX01 独审范围，未发现新的确定阻断。最终 freeze、map 和请求正确消费三份 onerror 修订；旧首批源码及原 v6 失败仍保留。没有执行 H、Cargo、AST/import、候选代码或写宿主/ref。此结论不表示 40 项实际通过。

原核报告 MANIFEST：`9fdee482a6530ce0a143f0152a071f9719aad0ff`，1038 B / 987de55aa81170b802dc6441c61522582d0bd1e38f3eb3c3eaf77d2927631bd2。本补充只关闭该报告第 6 节尚未读取的派发 metadata 接线范围，不替换原 F1 历史。

## 读取范围
新完整索引 `350c51e68ccfb520a0a31bbe74fc3ef370016d04`。本次全读最终 bindings、protocol、REQUESTS、AUTH template、freeze、map、SOURCE_MANIFEST、固定 40 项 plan、合并 Python diff，以及父 v6 freeze，共 11 对象 150100 B；首末全文与 SHA 相同。
未重新下载全部 57 个运行成员正文，亦未把索引列出的 72 个 payload 计作新语义审计。46 个继承 payload 通过新旧 freeze 全表 pin 精确等值，沿既有审阅复用；七个变动运行核及 F1 修补已由原报告覆盖。其它 README、发表分组、作者静态检查报告不作为独立结论依据。

## 最终身份相接
- 最终 SOURCE_FREEZE 为 20403 B / dac4aee0b447ae31d3c8e718b4698eb2ce0d0523d62962ae28ebb0f9be0a167f。
- map 恰 57 个唯一平面名称、1781759 B；每个 destination 是新 v7/source_v1 下对应 relative。全部 bytes/SHA/blob 与最终索引及 freeze 相等；freeze 本身单列。旧 checkout/cache/target 不在物化集合。
- freeze 有 56 payload、47 external；加 freeze 共 104 个身份。新旧对比 46 payload 不变、9 件改动、1 件新 warm_state；无成员删除。external 仅增加原 v6 RESULT、MF、freeze 三件，旧 44 项全部 pin 不变。
- bootstrap 固定读取 56 payload、freeze 和原独立 7723 B Owner，共 58 次、1789482 B，落在原 64 次/4 MiB 帽内；最大单个 payload 小于原 1 MiB。
- FIX01 的 warm_state 12501/c8199a5f…、worker_build 17300/b68bba91…、byte_inputs 9534/211c9242… 均唯一绑定。其余四新核保持首批字节。六父源至最终六源合并 diff 为 25 hunks、79 增/51 删，正反重构逐字相等；新增 warm_state 不冒称父源已有。

## 请求、真实前件与费用
REQUESTS 只提供一次 build 模板：`/usr/bin/python3.14 -I -S -B`、新 v7 run_stage、最终 freeze SHA、build、Root 实际 AUTH SHA。cwd/key/output 均为 v7；canonical checkout、Cargo home 和 target 均为原 v6。AUTH 的唯一待填字段是当前 freeze SHA；模板不能自己通过该门，实际 AUTH 必须另以原字节绑定请求。

AUTH 继续保留 v2–v5 四次真实失败、cadence 实际资格，并加 v6 H 1a2acd38444-d253-25d05 的真实 exit 1、完整/持久/终态及原 RESULT/MF/freeze。原历史 group_absent=false 不被任何当前观察提升。新 H、Cargo、tests 字段保持 null。当前服务 not-found 观察仅注明来自 Root，未编造 ControlGroup 或全局无写者证明。

H1800/work1680/final1760、共享两 Cargo1500、4 GiB/CPU200、总磁盘20 GiB与活动 v6+v7合计12 GiB、八根扫描及全局 IO/metadata/output 帽均与已审运行核一致。原失败目录首样本后的稳定门仍执行；没有承诺 warm 必然在这些上限内完成。

## 四十项与实际验收
固定 plan 仍为 profile6、borrow4、worker runtime4、memory3、audio23，总40；十条真实命令。plan 的 v6 schema 是未改原案例语义的历史版本，非新实际结果。三 memory 与 audio list/run 明确消费同一次 worker lib-test；四 worker-path 使用 integration，四 borrow 使用同 build 的真实 rlib。旧六项 PASS 不计入本轮。

成功仍须实际 H 整数0、完整/持久/终态及双 EOF；本轮40个确切名称、十个完整原 Owner receipt、warm before/after/protected 等值、source/tree/compiler/cache/历史证据收尾、完整输出清单且无 FINALIZATION_FAILED。模板和静审本身不替代任何一项。即使资格通过，也不证明真实神经音频执行、physical MAC、decoder/full law 或 whole HIA。

分支发表和唯一实际派发由 Root 完成。本补充没有提出新的 Owner、资格框架、预算提升或重放旧 H。
