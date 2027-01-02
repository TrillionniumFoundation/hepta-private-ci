# Selected local backend presentation

This isolated candidate corrects the model/device/task text in the ordinary Hepta settings screen. The installed 020 build can save and run the NPU Notes profile; its existing display strings still append the GPU description. The earlier immediate GPU configuration read occurred before the asynchronous settings transaction finished. The later original configuration read contains the selected NPU profile. This candidate does not change that transaction.

The exact transform changes only `MainActivity.onCreate(Bundle)` and `MainActivity.refresh(boolean)`. A small package-private helper renders the actual configuration. Refresh uses the same original configuration snapshot already used by the screen, including the existing error path. GPU text stays unchanged. NPU text identifies Hexagon and the supported NotallyX Notes workflow, and describes retire-and-drain cancellation. Unknown settings do not claim a usable backend.

The original MainActivity fields, methods, access flags, control flow, exception handling, configuration transaction, Start/Stop gates, input policy, and synthetic accessors remain. The verifier reverses the precise inserted presentation instructions and compares every original method, including exception tables and stack/local bounds. Six corruption controls exercise refusal. Every other JAR entry is byte-identical to the installed-020 parent. The helper has no retained fields, state writes, model/native calls, or configuration writes.

HOST qualification loads the actual changed MainActivity without initialization and exercises the helper against the exact historically collected GPU and NPU configuration bytes, including GPU to NPU to GPU and unavailable settings. No Android UI, phone operation, native inference, signing, installation, or Git publication occurs here. A future combined JAR must rerun `qualify_final_jar.py`; real screen readback remains a device acceptance step owned by the main task.

`build_and_qualify.py --out <candidate-directory>/build-r1` is create-only. The final-JAR entry is `qualify_final_jar.py --jar <actual-combined.jar> --jar-sha256 <actual-sha> --out <candidate-directory>/qualification-<new-name>`.

Publishable sources are the helper, precise ASM transform, unchanged bytecode normalizer, two regression sources, the build/final-JAR scripts, and this explanation. Raw phone evidence, device identifiers, SDKs, compiled classes, and APKs are not part of a source publication.
