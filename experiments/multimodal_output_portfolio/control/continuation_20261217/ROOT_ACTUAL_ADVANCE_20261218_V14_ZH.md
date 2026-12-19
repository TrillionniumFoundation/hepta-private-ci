# NDU 输出组合研究：全局组合界与真实媒体失败闭环（V14）

本次在 a355b451d226d24c01d508362ee91f64a92d9437 上继续；这是新的实际状态记录，旧 V13 启动观察及失败前的环境恢复记录保留。

## 数学推进

新增 209 行条件证明与 83 行接口说明：把近似 critic 的残差、连续内层上下区间、模型与导数误差、停止边界、有限 reset 以及策略类差距放入同一递归价值界。ROOT 已完整审阅初稿与接口，再逐字核最终改动仅补明 β± 有限且非负；独立 peer 已核 11 项数学义务。正文与接口 SHA256 分别为 0cfcb3772d2d35c7caed46aff0edc93e82a5909e5e1b20fc11dcac54fb022beb、9a2f9e448872f50fad7937356c34e73b87666ad1ec27cf80c107328306f45044。

连续时间上、下 barrier 的误差满足 E′=−Ly E−α。有限树对应 E_k⁺=r_k⁺+κ_k+Λ_kE_{k+1}⁺、E_k⁻=r_k⁻+κ_k+η_k+Λ_kE_{k+1}⁻，全类 regret 还需加 Δclass。内层求解器的 small gap 只解决其中选择误差的一部分，不能自行产生真实 critic、模型或边界的统一界。接口明确保留这些尚未取得的量为 unknown。有限树精确有理实现正在准备正常 Colab 包装，尚未执行。

## 真实 P 运行与具体失败

普通 desktop job 1a28cab7734-774e-765c，request digest cf9de1a1e075f64362033d69d373ebd3d628fb662b75a5ffe0890e84bc633000，实际终态 failed/exit 1，没有超时。完整 stdout 1555 B、stderr 0 B；result.json 6328 B 已全字接收。6 个已完成业务原件 222086 B 均逐字接收并对 SHA256、字节数核验。结果文件加上述 6 件为 228414 B；该数不含正常工具日志。

实际已导入 av 19.1.0、NumPy 2.4.6、Pillow 13，并对 16 个原始视频共 1956384776 B 执行生成前的 whole SHA/MD5 检查。metadata ledger 445 个不同路径、5728332 B；含重读的 548 次读取共 8257725 B。失败发生在第 0 个 context 的视频 metadata：
`[str(s.type) for s in chosen.side_data]`
抛出 AttributeError: 'Type' object has no attribute 'type'。decoded_contexts=0、encoder_forwards=0、complete=false、accepted=false；没有任何自然质量或训练通过结论。

worker CPU 18.0253 s、wall 18.42781300516799 s、whole process wall 18.530837152153254 s、所报告 peak RSS 87011328 B。它们是本失败运行的观测，不是下一次运行的保证。

## 已定位的最小修复

PyAV 官方 19.X changelog 的 v19.0.0 Fixes 明确 Frame.side_data 是 Mapping，迭代给出 Type keys，values() 提供值；该解释与当前实际 Type 错误一致：
https://pyav.basswood.io/docs/19.1/development/changelog.html
由官方仓库 master CHANGELOG.rst 链接：
https://github.com/PyAV-Org/PyAV/blob/master/CHANGELOG.rst

修复候选只把这一处读取改为 chosen.side_data.values()。音频路径没有第二处 side_data 访问，不添加 catch、空列表降级或虚构的第二处修复。接下来使用新的源闭包、新输出根及新请求身份，保留 v10 的源码、原件和失败，且不重下载已完整恢复的 39 个 wheel。

## 其他并行边界

三 crate 原 gate 新 run 50445407677 / job 155651204264 当前观察仍 queued；不能把旧的 26 个失败记成已修复通过。canonical production prepare 位于实际准入之前，正在审计完整数值评估 receipt 如何在该阶段无持久副作用地保留，并在准入后消费。

正常 HIA manifest/backend 重新读取：catalog、backend implementation 及 worker 身份与旧记录相同；没有获得新的形式化覆盖范围。原 HIA source-artifact job 的 unknown 历史仍保留，未猜 URI、未编译执行、未以新 key 重放。

当前可闭合的是该失败的诊断与全字证据、以及条件组合界的数学静审；P 修复实跑、E 的 64 次真实编码、冻结训练比较、生产接线验收和一般真实 critic 误差仍在推进。
