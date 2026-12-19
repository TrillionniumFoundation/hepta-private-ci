# c911 独立 lint/fmt 门：同行静态审阅

结论：在下述完整读取与纯数据范围内，未发现阻断。此结论不是新 fix/fmt 成功、不是重新运行 150 项测试，也不授予部署或生产权限。
审阅者：repo_audit_v2；候选 REVIEW_PACKAGE=f6b0df951eacc7eb886ae5285e90d64d990ff46a。

## 1. 冻结对象与范围
固定 source c911cf56783ae461e2ec4093f47adedd97829958 / tree586e42cf07337bc51c2e6673ab13a70e61a28ea2，format-base9d0250c8af9915117496c477f81f51f38988fd38。
完整读 helper39b86c49197b3bae31daa436221b0332cd406b21 的422行、WF7daba2b73961209bb8706b02633a763aaa0b212f的114行、合同c61ffb930080a3e95bd90ac23b48f6c15c513132的48行、资源58行；RUN b51ea24ea22e68d1121a76b73a9a73ca9b28b075全部字段与328针完整解析核对。
旧 helper ce0116972c905e5f5dafeee7211509b30abd253d、WF6d60314357babbdc6102c17bc0433b272a0b6ab8及旧RUN08e9abb9a1e9695fb3d1ccc6ad256b3e46e949bd原字独立取回；21+7文本替换和16个RUN字段正反重建逐字相同。
13个复用辅助函数旧新原文相同；函数正文各自 bytes/SHA 与作者所列一致。新增68行历史 verifier及删除的build/test路径均完整读。
本次没有重取并声称重审全部328生产源，也没有重下载整ZIP；旧产品闭包审阅继承已固定原门，本次逐一核328tuple、历史快照和当前条件。

## 2. 原始证据独立核对
七份原件全部完整取回并独算 bytes/SHA256/Git：receipt26c379、XML43bb12、contexta62135、stepse3b53c、旧RUN08e9ab、normal-run341d0a、normal-jobse47154，共996,215B。
正常原 run50479132867 / job155757190587 / event ecec61a30f74bc34d64e4662b3aaa673f6f5ce48 / attempt1均精确对应 completed/failure；成功设置步骤与失败gate保持原字。
原build和whole-worker-host test确为completed/exit0/group_absent；原fix600.0568926334381s、cap600、exit143、timed_out、group_absent=true，fmt未启动。旧gate=false不被新门改写。
独立解析完整XML：150 testcase，四binary数141+4+1+4，XML failure/error/skipped各0；13个完整模块测试名唯一，全部attribute与原receipt逐项相同。此处不把历史retry attempt或XML外状态说成全通过。
原receipt中全部328 verified source identities等于RUN针；before_build/before_test/after_test/final四快照均完整328 before/after一致、干净、无patch和untracked；真实CLI before_test/final identity一致。

## 3. 新门行为及旧测试复用
新门先核工程实际Git树、固定source/tree/祖先/完整diff、328真实文件和7份历史原件，再运行独立 just fix -p codex-hepta-infer-worker-host → just fmt --base 9d0250c8…。
新helper没有CLI build或just test调用，不生产假JUnit；nextest仅保原安装/版本观测。实际c911 justfile已重新取读，fix仍是cargo clippy --fix --tests --allow-dirty，新冷编译工作必须记作本次成本。
gate_passed表示本次后处理完成；combined_fixed_source_validation_complete另要求历史证据已核、最终整个worktree干净、全部pins字节不变。允许的tracked Rust变更可保patch，但不能借旧150项为新字节通过。
postprocessed_content_tested始终false。新门不覆盖当前其它产品源码、菜单修复或新的条件递归operator，也不据静态候选预填实际结果。

## 4. 真实范围与资源
正常Git compare独立确认base→source恰ahead1、13路径、3个worker-host Rust，路径集与RUN完全相同；无归档Rust。14项待发布tree entries及9项engineering pins全部闭合。
实际c911 justfile完整重读；scripts/format.py固定原件身份重核并读changed_paths、作用域分派和main：按真实base差及本地改动选存在文件，当前三Rust在范围内，文档归档不变成额外格式器拥有者。
完整diff/status加dirty/untracked联合快照继续覆盖初始328之外的实际变更；仅该crate src/tests下tracked .rs可后处理，Cargo/lock、其它crate、untracked变化不被允许。
唯一命令上限变化为ROOT明确授权的新fix1800，原600失败保留；fmt120、short30、cleanup2、final_capture90、4500绝对命令窗、79min gate、90min job保持。
每个子命令在共享剩余窗减5秒后准入，原TERM/KILL及group_absent门相同；清理不确认禁止下一命令。最后捕获有独立90秒窗，原外层79分钟仍约束文件IO及出版，不承诺极端失败都能完整归档。
短独占/tmp、原工具版本、单构建/测试线程环境和8GiB剩余磁盘观测保持；不把观测或线程设置称作新增硬RSS/全进程树CPU限额。
384路径、每源8MiB、每快照64MiB保持。328源共5,106,012B，原source加四个未变快照已25,530,060B；另有996,215B历史证据、工程、日志及manifest，因此旧16MiB展开接收门不能复用。
完整archive大小/成员/总展开字节仍待实际结果后独立准入；未设置或声称不存在的总archive硬cap。

## 5. 可复核检查与限制
本审207项纯字符串/JSON/XML/哈希/范围最终检查通过，记录b0b6179b4edc6bd56c4f138faeed5bb4826a32b6；不是候选解释、AST、Rust/Python测试或H执行。
自有数据脚本曾有一处for语法笔误（正文未执行），以及13个函数hash因末尾分隔空行口径产生假阴性；原记录保留，改为作者的无尾分隔正文口径后13项全匹配。候选始终未改。
仅正常Git读取和不可变blob创建；无H、候选运行、编译、workflow dispatch、tree/commit/ref。新事件是否启动及结果由ROOT后续普通流程决定。
保留原门失败、原150成功范围及所有未运行界限；没有本范围要求作者改源码的剩余事项。
