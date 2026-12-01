# Retained SaveKernel acknowledgement reconciliation

The existing targetless adapter truncated the normalized request stem after stripping its end. If truncation ended on a hyphen, joining the nonce produced two consecutive hyphens. A retained provider acknowledgement returned version 1 and a notebook ID, with a canonical single-hyphen ref. The original strict adapter correctly refused to bind a different ref.

This independent entry recovers that original response without another creation request. The immutable acknowledgement supplies the proposed canonical ref. Matching a normalized spelling is only a narrow necessary relation: it never authorizes binding by itself. The original account guard, exact original request and source bytes, all sent nonce bits, exact acknowledged version, notebook ID, private flag and complete version-pinned provider source must all agree.

The original requested ref is retained in the reconciled record; the original events are not changed. A complete returned GetKernel response is appended before validation, including on mismatch. The only provider operations reachable here are the existing account verification plus fixed-version GetKernel and status. No session ID is derived from a notebook ID or version. The original adapter remains available for subsequent fixed-version status, logs and complete artifacts.

The installed original launcher and five adapter modules are hash-bound. Their credential and account selection functions are reused without caller state/credential overrides. The new entry has no submission command. Operational paths and account selection remain private; this public source does not include them.

Status is DRAFT. Two new public manufactured controls cover candidate rejection and the read-only recovery/failure-retention connection. They are not provider authorization or numeric qualification. The real retained response is separately available for pure parsing, without any RPC. No model, head, graph, DP, scientific entropy or new provider job is authorized by this entry.
