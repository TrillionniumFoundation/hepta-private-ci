# 版本迹 Colab 构建包装 V2：执行前合同

本片仅包装已实际生成的 Core，禁止再次 render，禁止 application f0 或220案例资格。候选17源manifest为f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03；实际render原job1a2a639ca1f-d253-17fb2已exit0，receipt425fe3e879016649ca6acddbded3a40ab9d2e5544ee3c550b6d0001f15305a9a。原Core/实际program和历史compiler包全部按字节绑定，不借旧A1库或渲染成功声称新机器码已通过。

## 输入与资源

三个现有私有输入分别为候选78,863 B、原B3导出1,300,028 B、实际render包75,493 B，合计1,454,384 B。另一个root build GO最多16KiB，记录同一source/render身份、stage=build、compiler_f0_max=1和application_f0_max=0。它的实际SHA将由外层HeptaRuntime私有输入manifest/plan固定；包装不能仅凭自填JSON产生工具权限。本冻结不包含有效execute plan，也未分配runtime。

只使用公开的HeptaRuntime Colab private-ml-cpu600-as16g-art96m-v1正常路径。来源单文件4MiB/总8MiB与source262144B上限维持。包内检查Linux x86_64、实际已安装Python/ld/readelf/objdump来源、实际继承rlimit、单CPU affinity/nice，并拒绝编译/loader覆盖变量；不打印变量值、不更改环境策略。包装要求其父FSIZE为4MiB，给固定八原件分片留下可复核文件界；新B3 child仍只降至1MiB，不提高任何soft/hard限制。若实际环境不同，停止并记录具体失败，不能自动切账号或改profile。

## 唯一调用与交付

输入解包只接受固定成员数、普通相对文件、无重名/链接/父路径逃逸、各包固定展开界。先验证GO及全部输入，再以固定build.py --stage build调用一次原B3。Python/ld等使用本次实际观察的绝对路径和SHA；候选代码执行前后自己核17源/254compiler源，B3核完整u64 ABI。包装另记录工具和输入末端身份。

builder命令最多120s，内部B3 wall20s/CPU10s、ld version10s、ld30s；两只读readelf/objdump各15s。整个包装原单调截止300s，保留30s用于输出收尾，不重置起点；profile outer600s保持。所有子过程继承原平台进程组，不创建逃离平台终止控制的新session。正常命令均实际wait。超时/取消不证明compiler未派发，BUILD一经尝试但没有完整核验返回时，即使当刻marker尚不存在，也保守记[0,1]；完整输入/映像/输出绑定和u64记录核验后才记[1,1]。只有BUILD未尝试且无marker才记[0,0]；本包装不承诺SIGKILL后仍能生成完整最终归档，也不把缺失终态当成功。原provider终态、现存partial文件及release回执必须另行保留；不自动重跑。

真实B3返回后检查object和lib，readelf核无DT_NEEDED，objdump只读输出原object完整反汇编。FRAME_REVIEW_INPUT绑定object/library/program/工具和disassembly SHA，状态明确为PENDING。实际frame与最大调用栈须root读本轮机器码后另给结论；此包装不自动给应用执行权限。后续若进入220案例，需要另一个完整精确library/object/frame绑定的资格wrapper，不能仅绕过这个静态待审门直接调用run_qualification.py。

成功或捕获失败都留原inputs、源码、render、构建命令、编译完整output及stdout/stderr、link/object/library和全部小回执。原件压缩成一个逻辑tar.gz，按连续相等区段写固定八个非空part，每个≤4MiB；manifest记录全包拼接SHA和每part/成员SHA。八part合并才是原始完整包，不把一片称整个证据。总原件普通文件≤4096、逻辑字节≤32MiB，压缩包≤32MiB；超界失败留存，不删记录换PASS。

最终输出是VERSION_TRACE_BUILD_RAW.part000至007、VERSION_TRACE_BUILD_ARCHIVE.json、VERSION_TRACE_BUILD_RESULT.json、VERSION_TRACE_BUILD_TERMINAL.json。先留archive前结果，再最终pack/result/期限门；后者及真实cloud终态共同决定是否完成。wrapper自身/子进程CPU、wall、分别RSS峰值明确区分，不声称精确同时树峰值或cgroup预算。只计compiler f0；应用、模型、数据、训练、Cargo均0。静态源码/AST通过不等于此构建已经执行。

所有新文件位于独立任务目录。root是唯一Git发布者；不改原candidate-v1、draft-a、render-v1、A1/B1/CJ04或默认安装。

## V2 执行前修订

保留V1包装/合同/manifest原件；V1未执行。V2只修BUILD后代未知计费及终态采样一致性。被终止builder不证明潜在B3孙进程已停止，缺marker不再当0；不宣称异常BUILD后代quiescence，不因完整返回已确认就将原超时改为成功。终端仅采一次observed，同时用于status与记录。该样本不覆盖随后terminal文件写出、print和退出尾部，不能称整个包装最后字节必在300s内；须保留外层真实cloud终态。原17源、三输入包、220+6名册、阶段和限额全部未动。
