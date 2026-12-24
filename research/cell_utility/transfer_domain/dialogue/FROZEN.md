# Training lock before service-dialogue evaluation

The [registered design](PLAN.md) preceded all example loads. The [implementation](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/02863d495d1ab0f0f9491b6b884bd8ee435e2f4a) includes the evaluation and refusal tests. The [training manifest](frozen.json) records all 127 train file identities and nine fitted head identities, along with the two imported policy families. In the local partial clone none of the 34 test dialogue blobs or its schema blob was present when the first training manifest was completed. A local object check used Git with lazy fetching disabled. This does not imply that no one else has seen the public benchmark.

16,142 training dialogues provide 164,982 user-to-system decisions, including 50,623 service turns. The same number of automatic replies is side-lined. Four partitions of each file, formed by dialogue index modulo four, reconstruct the full sufficient statistics to a maximum absolute difference of 1.46 × 10⁻¹¹. All 642 jointly fitted Q24 coefficients agree exactly. All word features come from the immediately preceding public user utterance, with no corpus vocabulary. Coefficients are integers in Q24, while normalized word inputs remain floating point. No user or model payload is being published.

~~~bash
python3 -B -m transfer_domain.dialogue.fit "$SGD_TREE" "$TAU" "$TARGET" | cmp - transfer_domain/dialogue/frozen.json
~~~

Use the same single-threaded numerical stack for the byte check, including the reported floating-point summation discrepancy. The evaluation checks this manifest before reading test data.
