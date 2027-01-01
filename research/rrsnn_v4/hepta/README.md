# RR-SNN native research controls

This standalone crate uses the current repository's Neuron journal and witness
implementations. It does not register a backend or enable a workflow. The
owner and repair programs exercise a fixed research projection, not a trained
RR-SNN backend. The owner uses Linux process-memory observations.

```sh
cargo check --locked --manifest-path research/rrsnn_v4/hepta/Cargo.toml
```

The bridge's `describe` and `predict` commands are local computations. Its
interactive `tick` command launches the backend supplied by the experiment
controller and waits for the controller's `go` records; the controller owns
the backend and the session deadline. The bridge emits no production authority.
