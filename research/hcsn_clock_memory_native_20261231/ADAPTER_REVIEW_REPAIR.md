# Adapter lifecycle review repair

Independent static review found that v1 close() cleared its owner without fencing future invoke(). A mechanical reproduction retained an AttributeError, sequence=1 and an intent after close, despite zero test-double/native invocations. The original source, thirteen-test result and reproduction are retained.

V2 fences at close entry. A new test requires a post-close request to fail before sequence change, intent creation or invocation. The original kernel, ABI, 153 inputs, image and six build-admission cases are unchanged. This is a wrapper lifecycle repair before numerical execution; no old native qualification is relabelled.
