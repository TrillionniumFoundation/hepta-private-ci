# 保存多模态树 affine-yz whole-NDU 正常工程门 V3

## 固定新源与保留历史

1. 唯一产品source是 `8dc51c187491cdb2c154389ac04361c04db5a2d4`，tree是 `ed7ad570ecce057e78f918a2880f5d89c860c831`；实际直接父、BASE及HISTORY_BASE均固定 `bc7ebc950fca2f5078a646975758d7dfb5c17eee`。
2. 正常完整compare为ahead1、16路径、2条Rust：一条实际测试源和一条同字归档；未达到300路径截断边界，完整路径/模式/blob由SOURCE_BINDING保留。
3. 原V2 run50508622291/job155847677021固定0a263源；完整620成员/614manifest、74针、176个JUnit成功、37必需叶、空final patch及gate=true已验收，交付55b0b87d8a26fb4958ff84e6ddabde77ac3b9f9c保留。
4. 更早50501371957的三个stage成功但gate=false仍保留：formatter拆开含DENY_ALL的断言触发原protected_lines。未把旧失败改判通过。
5. 新产品只增加66行，tests=d46dbf15278330df6e77e51725106a6a51cc8109；旧V2不覆盖此叶。本轮actual_case_count、event、耗时及pass均null。
6. 唯一新增必需叶是affine_yz_saved_multimodal_tree_step_matches_fraction_reference：固定train0/profile3/node1/action0，真实保存的两continuation区间、right_fee=1/16、概率/innovation、beta/kappa/dt进入Rust核。
7. fixture ad257a203710731b422a64b3d0a70ceaff65a77f及独立Fraction JSONL第114行SHA cd48ceed62f0944f00114dae7ac9472d7f54e63167fa551632f788fa94854d7e保留；U/Z/mean_net外包、余项含零、四None与DENY_ALL断言不放松。此回归不运行decoder或重评分媒体。

## 写许可与实际formatter范围

8. 原三条写许可/保护路径完整保留：codex-rs/hepta-ndu/src/affine_yz_step_shadow.rs、同目录affine_yz_step_shadow_tests.rs及lib.rs。core/lib原字未变。
9. FORMAT_RUST_PINS精确只有新tests；ARCHIVED_RUST精确只有affine_saved_multimodal_step_v1/candidate/affine_yz_step_shadow_tests.rs。两集合不交，并集等于全部2条Rust实际差异。
10. 旧FORMAT==全部write集合只适用三源同时变化；新准入固定exact singleton后检查其属于原三路径。16路径/2Rust、Git身份和两次距离1仍强制；snapshot三路径保护及写许可比较没有改字。
11. 唯一archive在五次snapshot都必须不存在且非symlink，无写许可。source checkout保持完整.cargo/codex-rs/docs/scripts及cone根文件。
12. 正常命令仍是just fmt --base bc7ebc950fca2f5078a646975758d7dfb5c17eee。固定scripts/format.py=4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb，changed_paths只保实际is_file或删除配置；未物化archive不传rustfmt，没有发明显式路径参数。
13. formatter也查看scoped fix后的local changes，须先通过原三路径许可/protected_lines。BASE初始只有一条live变化，不隐藏其它两条许可路径的后处理变化。
14. untracked/新建/删除/tracked diff及74针变化继续由原snapshot完整核。16路径中没有其它formatter-owned范围遗漏。

## 完整来源与whole测试

15. 固定8dc51c的74个完整源逐件正常Git读取并独算bytes/SHA256/Git，共1,105,112B。相对V2有73针相同，仅tests增加2,750B。
16. 11棵正常Git tree共456entries全部重算Git tree hash，74路径mode/size/blob逐项相同；NDU src/bin全部58Rust在表内，另16针为Cargo/lock/workspace/配置/根规则/just/formatter/nextest。
17. 这是真实字节和目录覆盖账，不称本轮重读全部58文件语义或全仓依赖。语义范围为新增66行、原保护/命令/JUnit/formatter接线及配置变化。
18. 原37必需键按原顺序保留，仅追加第6项；38个末级函数名在当前受控Rust中均唯一，定义路径/blob逐项在RUN锁定。
19. 命令顺序仍为whole just test --locked -p codex-hepta-ndu，无filter；随后just fix -p codex-hepta-ndu，再第12项fmt。whole真实退出与38必需叶分别要求，任何必需failure/error/skipped/重复均拒绝。
20. 原Cargo/just/进程入口没有新增业务codex CLI依赖，保原无CLI预构建；Python3.12.16/Rust1.96.0/just1.51.0/nextest0.9.143、action commits、私有短TMPDIR、单线程和覆盖拒绝门保持。
21. protected_lines/snapshot/retain_junit_original/retain_junit/run/cleanup等16辅助函数原字相同。helper19替换、workflow5组12处身份/路径替换、RUN16顶层字段变化，完整正反逐字成立。

## 原件与失败

22. 测试后全工作树及74针须原字不变；fix/fmt exit0，五阶段diff/status/untracked、三路径保护、archive缺席与final完整保留全满足才gate=true。
23. finally保留完整原JUnit/final；8MiB仅限制成功XML解析，不裁剪失败原件。owned group清理未知则不启动后续命令，原错误保留，未知不填0。
24. postprocessed_content_tested=false保持；新非空fix/fmt后像须另审，不能由测试前通过推后像通过，不能把三阶段成功等同全gate通过。
25. always上传完整source/engineering/日志/状态/JUnit/五快照与patch/receipt/manifest/平台元数据；新v3工件与旧两run/event独立。
26. 本准备只正常Git及纯字节/JSON/文本核对，无候选AST/import/编译/测试/模型/H/ref/派发；ROOT独占后续正常工程事件和实际验收。

## 原预算

27. job45min/gate36min/toolchain5min/平台元数据1min，source与engineering fetch-depth64原样，真实距离1在原界内。
28. 共享命令2040s；test1200/fix600/fmt120/普通命令30s，每次仍取自身界和共享剩余减5s较小值；cleanup2s/final_capture90s不变。2130s名义窗口不保证实际完成。
29. 每快照160路径/单件8MiB/总64MiB、成功JUnit8MiB、观察free disk至少8GiB保持；不添加CPU/RSS硬限额承诺。
30. 74原源加五份未变快照基数6,630,672B，比V2增16,500B；日志/patch/receipt/manifest/后处理另计，它不是完整artifact上界。接收以实际ZIP准备，不默认旧16MiB reader。
31. 旧176与新增一叶仅供人工来源对照，不预填新whole总case；实际总数依原JUnit/退出。

## 可复核交付

32. EXACT_DELTA从原helper cdcf495e621c9fd7f9cd064a4c8cae42f84c1051、WF28bf1d242fc393406f8fbe0f8eafbbf5661f0297、RUNc8824a7dedd85065b69b27c0ed8870f5b92dbf68逐字正反恢复；旧协议保历史。
33. SOURCE_BINDING含实际commit/parent、正常16路径compare、11树、74完整源身份、archive原件、38定义和三路径protected_lines原文；新helper/WF/RUN正常404保留。
34. STATIC_CHECKS保留一次二参数concat误用的tree读器错误、两次纯文本delta锚点计数拒绝及修正；只修审阅数据读器，无候选执行或产品源修改。
35. 本门只覆盖有限affine-yz数值步及whole-NDU回归；不声称一般连续BSDE、owner授权、重新媒体评分或四模态产品端到端完成。
