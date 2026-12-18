# Cache 工程门 v2：补齐真实编译输入，保留同一产品源码

状态：冻结候选，尚未触发、编译、测试或fix/fmt。只有ROOT可以发布新RUN的唯一push事件。
源仍 f6c34307bdd884b577783bac6e5617779eaaaae9，tree d0f02b1772c101b8aea870df5e1fe3b1b362dfce。
格式基线仍 c3955df63675bcfdb759974d914d585e21980731，实际祖先距离5，原六Rust blob逐字不变。

## 为什么需要新门

旧 run50304023397 / job155165001753 已完成failure，artifact17237429060原ZIP971966 B及所有失败原件保留。
本审从该ZIP独立读取原28 source pins、2 engineering pins和RUN，逐字核Git/SHA/bytes；实际receipt记录test973.238244秒、exit101、owned group absent=true。
原stderr唯一已定位编译错误是hepta-fleet/src/module_catalog.rs:15的include_str!所需 docs/modules/MODULES.json 未进入旧sparse checkout。
旧test尚未完成编译，因此无JUnit，fix/fmt未开始；不把该失败算作六cache行为测试已运行或失败。
新门有独立 sequence_cache_actions_v2/RUN_ACTIONS.json、ndu-sequence-cache-engineering-v2.yml、concurrency和输出名。旧RUN/workflow/run均不修改、不取消、不重发。
这次针对明确缺失输入的工程修复仍需真实新结果；不能沿用旧owner/numeric或旧cache结果作为通过。

## 最小固定差分

原helper962477c3ed7238acfef37d07d5d26fef621a6c08与workflowb284a76e30b48edb068242bff24025069304efab为完整逐字基线。
helper只换独立v2目录/工作流/schema、28→30针计数与说明、sparse集合及完整NUL tree加入docs/modules；workflow只换独立事件身份/标题及增加该输入目录。
原source/base、六Rust、六必要fixture、三阶段命令、保护行检查、日志/组清理、限时、工具链均不改变。完整逐项替换与逆恢复结果在STATIC_TEXT_CHECKS。
新增module_catalog.rs调用源0790a39596629b0d042cd1a343688f9f1cb43400/14778 B与MODULES.json e4a5965a06b0af917130bd929158e714684a91bc/60117 B。
原28针在旧真实ZIP中完整核同，新2针在固定f6c343以及fc6733完整Git读取且同值；30针共758197 B。
源码checkout仍是原完整codex-rs/.cargo/scripts/Cargo.lock，加docs/modules；没有缩造workspace或替换依赖。
共享COMPILE_INPUT_REVIEW/COMPILE_INPUT_SCOPE记录71件发现范围的路径审阅，不冒称全依赖穷尽或全部文件语义审计。

## 三个真实命令与测试验收

```text
just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host
just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host
just fmt --base c3955df63675bcfdb759974d914d585e21980731
```

使用真实just recipe及run-nextest的多个-p参数支持，原cache首次实际argv也与此相同。
test成功且原源仍clean、全部pins未变后，才允许fix；fix正常退出非零时保留变更并在安全/预算允许时继续fmt，最终门仍失败。
任何timeout或owned group未确认消失都禁止继续发命令，不把收尾异常当已清理。
JUnit原位置仍source/codex-rs/target/nextest/local/junit.xml；不是CARGO_TARGET_DIR下的位置。已有XML拒绝，失败收尾保留真实XML或已复制partial。
六个必要fixture按唯一leaf精确匹配、记录完整name/classname并必须最终pass/nonskipped；全部实际结果和原retry信息留原XML，不增删原nextest规则。
借出后revoke/replace/容量、epoch/generation旧值拒绝、mask外借、真实worker reader重验的六个原测试均未删除或换成镜像测试。
门不在fix/fmt后重新运行test；postprocessed_content_tested始终false，测试通过只绑定f6c343原源。

## 资源、日志与真实后处理

沿用ubuntu-24.04、45分钟job、36分钟gate、5分钟Rust安装；普通CPU runner并非新cgroup物理配额。
工具版本仍Python3.12.16/Rust1.96.0/just1.51.0/nextest0.9.143，checkout/setup-python/taiki/upload action SHA逐字沿原冻结版本。
helper命令准入窗口2040秒，test1200/fix600/fmt120/short30/cleanup2/final_capture90；不把2040称为严格whole process wall。
独立Cargo home/target/tmp与单build/test线程；至少8GiB磁盘是观察门而非预约，没有虚构memory/aggregate CPU硬上限。
保留真实每阶段argv/cwd/returncode/全部日志、组状态、原source与before/after、binary patch、完整XML及manifest。
后处理允许范围仍恰六个原Rust路径；untracked拒绝，DENY_ALL/grants_any/cfg相关保护行不得变。ROOT仍需读真实patch判断语义。
只换formatter未授权范围或静默移除cfg/test均不允许；dirty只报告真实变更并交ROOT决定应用。
artifact排除独立work/cache/target，保留所有原件；硬取消可能导致最终receipt或上传缺失，这一限制不被helper补称解决。

## 前置指令与解释范围

本轮正常Git读取固定f6c343下七个适用嵌套AGENTS路径和两个新入口路径均404；沿用原完整根AGENTS的相同blob，原字从真实ZIP再核。
运行时再核event SHA、source/tree、祖先距离、完整NUL tree/diff、source/engineering全部pin；选定30针不代替完整原workspace。
缓存修改仍只约束逻辑payload字节/epoch代数，不赋予生产权限，不把逻辑bytes说成RSS，不声称旧V3调用已全部迁移。
作者只做原件纯IO、Git读取/创建blob/读回、文本替换及hash；无AST/import、编译、测试、H、tree/commit/ref写入。
