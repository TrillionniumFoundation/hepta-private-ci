# getrandom 0.2.17 Windows desktop compatibility patch

Source: crates.io getrandom 0.2.17, SHA-256 `ff2abc00be7fca6ebc474524697ae276ad847ad0a6b3faa4bcb027e9a4614ad0`, upstream commit `b625985d852600a3eeb68556811e59e7c9a6a098`. The upstream Apache-2.0 and MIT licenses are retained.

The restricted Windows filesystem helper cannot initialize `bcrypt.dll` before
reaching its entry point. For desktop Windows, use the same system CSPRNG the
crate already used as its fallback, `RtlGenRandom`, without a static BCrypt
import. A failed OS call is still an error. The UWP BCrypt implementation and
the non-Windows implementations are unchanged. The standalone lock is omitted;
the product workspace lock resolves dependencies. The vendor README drops
one trailing space to pass repository whitespace checks.
