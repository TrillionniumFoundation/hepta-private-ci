# Media chain and boundaries

The previous app-server packet47785a992a998fcd22475223d04d6b7c5f7e01af supplies real typed API submission and notification callers. This packet follows Core realtime startup into the actual provider websocket pump and back through transcript/audio/handoff events.

Audio is provider transport: Core queues a RealtimeAudioFrame; the writer encodes frame.data into InputAudioBufferAppend/InputAudioAppend. The read side parses provider audio/transcript events, reconciles a bounded transcript tail and forwards them. Handoff text is wrapped as RealtimeDelegation and routed to Session. It is not a local neural-byte encoder or a proof of the full HCSN/NDU model objective.

Audio input queue Full intentionally warns and returns Ok. Other bounded inputs await send. Active transcript and streamed output retain bounded suffix/head-tail after copying. These distinct contracts are preserved; no final-state byte bound is promoted to an intermediate allocation bound. Pricing/NDU integration is not computed by these three files.

All source bytes and continuous EOF segments are retained. The protocol notification file is a six-struct schema, credited only for itself. The API file's entire1877-line inline test section was read; external Core tests and imported parser/helper modules are not credited. Fixed main identity for all three matches85f; this is not a current-main whole repository audit.
