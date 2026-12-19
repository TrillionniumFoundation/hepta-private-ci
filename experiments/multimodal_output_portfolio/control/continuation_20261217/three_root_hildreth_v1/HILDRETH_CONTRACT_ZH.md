# 三根视图 Hildreth / box-Dykstra：独立冻结候选 V1
状态 prepared_not_executed。新TASK ndu-neural-media-three-root-hildreth-20261218-v1；旧三视图失败和全部真实成本保留，不改旧输出、门或ref。
1. 仅model候选生成器/worker诊断/parent对应验证及身份级联变化。codec1e6/treea7a/intervale51/admission51318/phaseb6e原字，原P/E producer、bank、9origins与本次训练输入不变。
2. 四臂×四轮、16原soft proposal、28batch×8树、每树73完整路径/76emit、17checkpoint与485子文件不增。没有额外candidate backoff、重训、encoder forward或eval选参。
3. 一次原soft梯度步后，固定原8 train×[0,-1,+1]三根视图。25槽/369个target组/66027合法rival；全部原UTF8合法菜单与实际target前缀来自训练，eval不进入生成器。
4. 新方法 persistent-nnqp2-box-dykstra-v1。相对soft中心，x=A^T λ−v，λ非负共享持久，v为box残差；每次更新两个head行后做绝对[-4,4]盒投影，残差保留。不同槽独立，同槽顺序更新不重置λ。
5. 每组完整扫描合法rivals。λ>0的约束按|deficit|选择，否则max(deficit,0)，固定token顺序破同分。因此满足约束的active λ仍可下降，非pair约束不会被忽略。
6. 目标/rival可反向配对时，固定选择同槽反target的最近F64 feature（距离、view序次），使用2×2 Gram及rhs=deficit+G λ_old，解绝对新λ。未配对用单坐标Hildreth。
7. SPD helper比较当前点、原点、两边和合法内点；归一Gram determinant≤2^-40、非有限等返回None，转单坐标。None不证明矛盾、不可行或已求奇异face最优。
8. 取消旧无记忆radial rescale是内部候选算法变化。原物理合并R8没有放宽：最终全25槽actual F32 edits仍须精确整数平方和≤64*2^298，逐参数盒亦原样核，不通过即保原soft。
9. 最终同一局部时钟内按共享λ重建A^Tλ，检查F64不变量漂移≤2^-32*(1+max|rebuilt|)，重建后再投盒。该容差与dual_point都是F64点诊断，不是exact-real或actual-F32的对偶下界证明。
10. λ仅保存支持数/规范序列SHA，v也仅摘要；没有保存完整λ/v或全部h/logits，外部不能只凭这些摘要独立重放dual。真正最终接受沿原actual F32 margin/bytes和完整树门。
11. 实际F32按2^-149整数单位，全部合法gap≥2^141即γ=1/256；generation用1/128仅固定候选余量。24个actual root target decode全相等才可applied。合法文本语言保持完整UTF8。
12. 全64×257 finite文本头门保留。只在25槽trial全部盒/R8/合法margin/目标bytes核过后一次装入；无部分槽泄漏、事后clamp、接受阈值降低。
13. 原三gated仍CE严格改善与四模态固定μ严格正gain交集；ungated依原对照commit。固定μ保同8×73完整路径，不用policy概率更改分母。根三视图成功最多给57/73保留路径事实，不覆盖剩16反馈末text路径。
14. 最多64扫/23616组/4225728rival扫描、23616块、118080 NNQP候选比较、47232盒行投影、369重建组/47232support每proposal。串行版本未利用ROOT建议的跨槽批量化，实际是否赶上时限未知。
15. 原生成器4CPU/8wall cooperative子窗包括setup/循环/重建，不包括before/after probes；这些probe仍受原共享训练时钟/CPU。native单操作及check间隔可超阈值，不称瞬时硬界或成功保证。
16. 显式局部CPU/wall/nonfinite/dual_reconstruction_drift保原soft；completed_fixed_sweeps与stationary_complete_sweep仅表示有限生成状态。未知Torch异常、shared deadline等仍向外抛失败，不统称所有异常fallback。
17. stationary须完整一轮、无块变化、该轮完整分离point deficit≤0；F64点状态仍必须经过原实际终检，不当收敛、全局最小范数或QP不可行结论。
18. 原600外/576共享、480/481CPU、1GiB、单CPU、nice15、2s清理、96MiB输出保持。Colab当前3.13.18+cu130与本3.12.3+cpu及1GiB cgroup合同不等，本包只desktop，不自动改profile。
19. canonical17024emit/decode不变；额外proposal head/decode384..768、initial128..256分别计量。λ更新/重建计数新增且CPU作为worker内子集，不重复相加。实际CPU/RSS/stop/accept全null。
20. 四F64基础矩阵合3495200B，不包括临时tensor/Python字典/native开销；它不是RSS上界。实际监督仍以1GiB为界，资源失败原件必须保留。
21. 485子件+child stdout/stderr/phase+parent receipt+root manifest=490。每件cap合100104332，加parent524288=100628620，距96MiB余34676B；失败inventory可至514。所有原单件门不增。
22. proposal所有互斥诊断并集静态形状28665B<32768（余4103）；含48 probe、16 gradient blocks与两checkpoint SHA。不是实际值或失败出版保证，save仍真实核cap。
23. 微例为独立预备stdlib源128行、9记录/11helper调用；五手算KKT、旧λ移除、非pair active λ下降、box记忆及奇异/非有限拒绝。未执行，不加入16训练candidate或600秒工作。
24. 精确model9/worker10/parent21/RUN2/stager十处路径替换均可正逆逐字回旧源；新9源与RUN由18件纯data materializer写10new/核8existing，避免CAS旁锁进入严格TASK namespace。
25. 物化输入435985B/18payload原字323305B；旧runtime installation第9origin保持外部现有只读。物化60s128MiB/内部50s不属于新科学预算，ROOT独占正常创建/启动。
26. 设计依据只用已收训练诊断94716e2bd8aa4d4c996e260af1ddbf913b272a20和方法ec9095ef7f352e01007e719779e79dc46d6b1737。exact必要半径下界小于8不证明可行，也不容许把有限失败称R8不可行。
27. 尚无本次normal start、结果、文件bytes或通过数。peer/完整字节身份仅静态准入材料，ROOT实际执行与原件收件后才能讨论收益。
