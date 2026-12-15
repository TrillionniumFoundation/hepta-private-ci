# Maintained compatibility extension

This copy retains the upstream 1.0.1 general builder and its optional-target
semantics. `Store::build_legacy_default` is an explicit compatibility entry point
for consumers migrating keyring 3.x default entries. It first searches all
collections for `service`, `username`, and `target=default`, then falls back only
to the default collection's service/user matches when the first search is empty.
The fallback intentionally follows the actual 3.6.3 implementation; it does not
add a target-absence filter. Existing ambiguous matches remain errors.

The consumer opts in only after downcasting its installed store to this concrete
backend. Custom and mock stores continue receiving no construction modifiers.
The original 21 backend tests and their interactive ignore are retained. Native
qualification uses a private D-Bus session and synthetic credentials; it does not
use a personal credential store. Qualification results are recorded separately.
