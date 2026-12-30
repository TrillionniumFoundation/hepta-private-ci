# 本次 CI 的仓库失败记录

固定 PR8896/head ca737b447adb213bd9fda30a44eae1e97eb67341，run52856842502 attempt1。目标scope job163628173381成功，精确伴随步骤成功；整个PR未全绿。

## Codespell

完整失败日志与371条解析诊断保存在blob cf84ed3fd37321a4ab210240912a0c2c6bd98df5，覆盖106个旧路径。本次reference目录与修改的blocking-ci.yml中诊断数均0。没有为消拼写检查修改旧原件、复制源、PDF或数学符号。

## Windows checkout

完整job163631370963原日志为blob 2c0f965470325c0d2043b1a9a188723458c51ef5。checkout报Filename too long，涉及原natural_inputs下嵌套science_repo/basis_repo路径，后续测试被跳过。最后worktree错误发生在不完整checkout之后，不能称本次新数学实现失败。路径问题仍待工程修复，本版没有改写原始证据目录或放宽CI。

## 其他失败和读取限制

cargo-deny job163631370976失败；两次完整日志读取返回Transport closed，根因尚未核定。其他job的失败/排队状态见原jobs返回，scope成功不等于整个工作流成功。这里不是全面CI修复完成声明；每次观察绑定原run，不用未来重跑覆盖这次失败。
