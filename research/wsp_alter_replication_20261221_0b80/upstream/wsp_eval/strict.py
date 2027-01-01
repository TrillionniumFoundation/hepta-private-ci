"""Strict success predicate.

A LIBERO success is the BDDL goal holding at some step, while the policy may still hold, push or prop the object.
The strict predicate asks whether the success survives letting go: from the simulator state saved at the episode's
first success, RECHECK_STEPS (10) control steps with the gripper commanded open, zero translation and zero rotation
(OPEN_ACTION: LIBERO's own no-op, the action LeRobot's reset waits with), then the BDDL goal must still hold.
The predicate is the goal alone. An earlier draft also required that no contact geom of the gripper touch a goal
object; on practice data (plan subset P100) that rejected mostly benign resting touches (v044 + S pooled acceptance
82.7%, goal alone 92.3%), so contacts are recorded per object (count, distance, normal force) and reported, but do not
decide strict.

Saving (every evaluation episode: evalrun.run_shard wraps the env that screen.episode() steps in a StateRecorder).
The record's "strict_state" holds the capture at the first step that reported success and the episode's final
state; screen.episode stops at the first success, so for a success the final state is that state ("final": null,
"final_step" == "first_success_step"). A capture is JSON:
  {"v": 1, "t": step, "mujoco": version, "spec": mjSTATE_INTEGRATION's bits, "n": floats, "sha256": of the raw
   little-endian float64 state, "z": base64(zlib(raw)), "grippers": [current_action of each robot's gripper],
   "model": model_digest of the env's model}
The MuJoCo state is the full integration state (time, positions, velocities, controls, applied forces, warm start),
as wsp_policy's LiberoSuiteEnv.snapshot keeps it, plus the gripper command robosuite accumulates outside MuJoCo (the
Panda gripper opens and closes by 0.01 per substep). Controllers recompute their kinematics from the restored state at
the next step (robosuite's Controller.update; new_update is set). Capturing only reads the simulator: an episode runs
bit for bit the same with or without it.

Re-checking: reset the env to the episode's start (same suite, task and episode seed, so the same model: reset
rebuilds it and samples the fixtures from the seed, which model_digest confirms), restore the capture, hold the arm
(hold_pose), step OPEN_ACTION RECHECK_STEPS times, mj_forward, read LIBERO's _check_success() and the gripper
contacts. Physics only (MuJoCo on the CPU): the result depends on the saved state alone, not on the rendering, the
card or the process.

Holding the arm: LIBERO's no-op alone does not keep the hand still (measured). robosuite's OSC holds the hand's pose
in task space but pulls the redundant arm's nullspace toward the joint configuration of the episode's reset
(Controller.initial_joint), 1.5-2 rad away at a success; with nobody commanding deltas, the hand then swept 16-27 cm
in 10 steps and pushed the bowl off the plate. "Zero translation" is realised by first setting the nullspace reference
to the joints of the restored state (update_initial_joints); the hand then moved 6-24 mm in the same cases. Every row
reports eef_drift_mm.

Command line (from the repository root):
    CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0 MUJOCO_GL=egl python -m wsp_eval.strict recheck --arm S --plan PLAN.json
(the LIBERO env renders its observations with EGL, hence the card: MUJOCO_EGL_DEVICE_ID should point at the physical
card CUDA_VISIBLE_DEVICES names). Report: <out_root>/<arm>/<split>/strict/<plan>.<sha12>.json, one row per standard
success, acceptance per tier and overall; held-out reports get evalrun.PRIVATE_FILE's mode. Exit 0 when every success
was checked.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import os
import sys
import time
import zlib
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

STRICT_VERSION = 1  # of the saved states (capture); the re-check reports hold_pose and eef_drift_mm per row
RECHECK_STEPS = 10
# x, y, z, roll, pitch, yaw deltas of the OSC_POSE controller and the gripper (-1 open, +1 close): LIBERO's
# get_libero_dummy_action(), with which LeRobot's reset lets a scene settle.
OPEN_ACTION = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0], dtype=np.float32)


class StateMismatch(ValueError):
    """A saved state that cannot be restored into this env (another model, MuJoCo state layout or robot)."""


def _mujoco() -> Any:
    import mujoco

    return mujoco


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def handles(env: Any) -> tuple[Any, Any, Any]:
    """(MjModel, MjData, robosuite env) of wsp_policy's LiberoSuiteEnv: fetched anew each time, because robosuite's hard
    reset builds a new simulator on every reset."""
    inner = env._inner
    return inner.sim.model._model, inner.sim.data._data, inner


def spec() -> int:
    return int(_mujoco().mjtState.mjSTATE_INTEGRATION)


def model_digest(model: Any) -> str:
    """sha256 of what a reset decides about the model: its sizes and every body's pose in its parent (LIBERO samples
    the fixtures' placements from the episode seed when it rebuilds the model)."""
    h = hashlib.sha256()
    h.update(f"{model.nq},{model.nv},{model.na},{model.nu},{model.nbody},{model.ngeom},{model.nsite}".encode())
    for a in (model.body_pos, model.body_quat):
        h.update(np.ascontiguousarray(a, dtype="<f8").tobytes())
    return h.hexdigest()


def capture(env: Any, t: int) -> dict:
    """The simulator state of env now (after step t) as JSON-ready data; reads only."""
    mj = _mujoco()
    model, data, inner = handles(env)
    s = spec()
    buf = np.empty(mj.mj_stateSize(model, s), dtype=np.float64)
    mj.mj_getState(model, data, buf, s)
    raw = buf.astype("<f8").tobytes()
    return {
        "v": STRICT_VERSION,
        "t": int(t),
        "mujoco": mj.__version__,
        "spec": s,
        "n": int(buf.size),
        "sha256": _sha256(raw),
        "z": base64.b64encode(zlib.compress(raw, 6)).decode(),
        "grippers": [np.asarray(r.gripper.current_action, dtype=np.float64).ravel().tolist() for r in inner.robots],
        "model": model_digest(model),
    }


def state_array(cap: dict) -> np.ndarray:
    """The saved MuJoCo state vector (float64), after checking it against its sha256 and length."""
    raw = zlib.decompress(base64.b64decode(cap["z"]))
    if _sha256(raw) != cap["sha256"]:
        raise ValueError("saved state does not match its sha256")
    a = np.frombuffer(raw, dtype="<f8").astype(np.float64)
    if a.size != cap["n"]:
        raise ValueError(f"saved state has {a.size} values, the capture says {cap['n']}")
    return a


def restore(env: Any, cap: dict) -> None:
    """Put a capture back into env, which must hold the same model (reset it to the episode's start first)."""
    mj = _mujoco()
    model, data, inner = handles(env)
    if cap.get("v") != STRICT_VERSION:
        raise StateMismatch(f"capture version {cap.get('v')}, not {STRICT_VERSION}")
    if int(cap["spec"]) != spec() or mj.mj_stateSize(model, int(cap["spec"])) != cap["n"]:
        raise StateMismatch(f"state layout differs (saved with MuJoCo {cap.get('mujoco')}, {cap['n']} values; "
                            f"here {mj.__version__}, {mj.mj_stateSize(model, spec())})")
    if model_digest(model) != cap["model"]:
        raise StateMismatch("the env's model is not the one the state was saved from (another start or layout?)")
    if len(cap["grippers"]) != len(inner.robots):
        raise StateMismatch(f"{len(cap['grippers'])} grippers saved, {len(inner.robots)} robots here")
    buf = state_array(cap)
    s = int(cap["spec"])
    mj.mj_setState(model, data, buf, s)
    mj.mj_forward(model, data)  # positions, contacts of the restored state (not of where the simulator was)
    mj.mj_setState(model, data, buf, s)  # undo what forward wrote into the state (warm start), as wsp_policy's restore
    for robot, g in zip(inner.robots, cap["grippers"], strict=True):
        shape = np.shape(robot.gripper.current_action)
        robot.gripper.current_action = np.array(g, dtype=np.float64).reshape(shape)
        ctrl = getattr(robot, "controller", None)
        if ctrl is not None and hasattr(ctrl, "new_update"):
            ctrl.new_update = True  # its next update() re-reads the kinematics of the restored state


class StateRecorder:
    """The env as screen.episode() sees it, keeping the state at the first step that reports success. Everything
    else is the wrapped env's own (attribute access passes through)."""

    def __init__(self, env: Any):
        self.env = env
        self.t = 0
        self.success: dict | None = None

    def __getattr__(self, name: str) -> Any:
        if name == "env":
            raise AttributeError(name)
        return getattr(self.env, name)

    def reset(self, task: Any, seed: int) -> Any:
        obs = self.env.reset(task, seed)
        self.t, self.success = 0, None
        return obs

    def step(self, action: Any) -> Any:
        out = self.env.step(action)
        self.t += 1
        if out.success and self.success is None:
            self.success = capture(self.env, self.t)
        return out

    def states(self, steps: int) -> dict:
        """The record's "strict_state" for an episode that ran `steps` steps (screen.episode's count)."""
        if steps != self.t:
            raise RuntimeError(f"the episode reports {steps} steps, the env was stepped {self.t} times")
        same = self.success is not None and self.success["t"] == self.t
        return {
            "v": STRICT_VERSION,
            "first_success_step": None if self.success is None else self.success["t"],
            "success": self.success,
            "final_step": self.t,
            "final": None if same else capture(self.env, self.t),
        }


# ---- the predicate ------------------------------------------------------------------------------------------------------


def goal_objects(inner: Any) -> dict[str, int]:
    """{object or fixture name: its root body id} for every argument of the BDDL goal predicates; a site argument
    (e.g. a cabinet's drawer region) stands for the object or fixture it belongs to. A region of the scene itself (a
    site of the table, e.g. libero_10's "living_room_table_plate_right_region") belongs to no object: it is where an
    object must go, not something the gripper may not touch, and is left out."""
    sites = getattr(inner, "object_sites_dict", {}) or {}
    out: dict[str, int] = {}
    for pred in inner.parsed_problem["goal_state"]:
        for name in list(pred)[1:]:
            if name in inner.obj_body_id:
                owner = name
            elif name in sites:
                owner = getattr(sites[name], "parent_name", None)
                if owner not in inner.obj_body_id:
                    continue  # a region of the table or floor
            else:
                raise ValueError(f"goal argument {name!r} names no object, fixture or site of the scene")
            out[owner] = int(inner.obj_body_id[owner])
    return out


def body_geoms(model: Any, root: int) -> set[int]:
    """Every geom of body `root` and of the bodies below it (MuJoCo numbers a parent before its children)."""
    inside = {int(root)}
    parent = model.body_parentid
    for b in range(int(root) + 1, model.nbody):
        if int(parent[b]) in inside:
            inside.add(b)
    return {g for g in range(model.ngeom) if int(model.geom_bodyid[g]) in inside}


def gripper_geoms(model: Any, inner: Any) -> set[int]:
    """The contact (collision) geoms of every robot's gripper, robosuite's GripperModel.contact_geoms."""
    mj = _mujoco()
    out: set[int] = set()
    for robot in inner.robots:
        for name in robot.gripper.contact_geoms:
            gid = mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, name)
            if gid < 0:
                raise ValueError(f"gripper geom {name!r} is not in the model")
            out.add(int(gid))
    if not out:
        raise ValueError("the grippers list no contact geoms")
    return out


def gripper_contacts(env: Any) -> dict[str, dict]:
    """{goal object: {"contacts": n, "min_dist": smallest contact distance (m, negative = penetration), "force": sum
    and "max_force": largest normal contact force (N), or None}} between the grippers' contact geoms and the object's
    geoms, from MuJoCo's current contact list and constraint forces (call mj_forward first). The forces tell a resting
    touch from a grip or a push; the predicate itself counts every contact."""
    mj = _mujoco()
    model, data, inner = handles(env)
    grip = gripper_geoms(model, inner)
    objects = {name: body_geoms(model, bid) for name, bid in goal_objects(inner).items()}
    hits: dict[str, list[tuple[float, float]]] = {name: [] for name in objects}
    pairs = np.asarray(data.contact.geom).reshape(-1, 2)[: data.ncon]
    dists = np.asarray(data.contact.dist).reshape(-1)[: data.ncon]
    f6 = np.zeros(6)
    for i, ((g1, g2), dist) in enumerate(zip(pairs.tolist(), dists.tolist(), strict=True)):
        for a, b in ((g1, g2), (g2, g1)):
            if a in grip:
                for name, geoms in objects.items():
                    if b in geoms:
                        mj.mj_contactForce(model, data, i, f6)
                        hits[name].append((float(dist), abs(float(f6[0]))))
    return {name: {"contacts": len(v), "min_dist": min(d for d, _ in v) if v else None,
                   "force": round(sum(f for _, f in v), 4) if v else None,
                   "max_force": round(max(f for _, f in v), 4) if v else None} for name, v in hits.items()}


ROW_KEYS = ("episode_id", "arm", "tier", "task_key", "suite", "task_id", "episode_seed", "noise", "cluster", "steps")


def hold_pose(inner: Any) -> bool:
    """Make each robot's controller hold the restored arm where it is: its nullspace reference (robosuite OSC's
    initial_joint, the reset's joints) becomes the current joints. False when a controller has no such reference
    (stand-in envs)."""
    held = True
    for robot in inner.robots:
        ctrl = getattr(robot, "controller", None)
        idx = getattr(robot, "_ref_joint_pos_indexes", None)
        if ctrl is None or idx is None or not hasattr(ctrl, "update_initial_joints"):
            held = False
            continue
        ctrl.update_initial_joints(np.array(inner.sim.data._data.qpos[idx]))
    return held


def eef_position(inner: Any) -> np.ndarray | None:
    """World position of the first robot's grip site (None for stand-in envs without one)."""
    try:
        model, data = inner.sim.model._model, inner.sim.data._data
        name = inner.robots[0].gripper.important_sites["grip_site"]
        return np.array(data.site_xpos[_mujoco().mj_name2id(model, _mujoco().mjtObj.mjOBJ_SITE, name)])
    except (AttributeError, KeyError, TypeError, IndexError):
        return None


def recheck(env: Any, episode: dict, cap: dict, *, steps: int = RECHECK_STEPS, task_spec: Callable | None = None) -> dict:
    """The strict predicate for one saved success: a row with strict 1 (the goal still holds after `steps`
    open-gripper steps with the arm held; gripper contacts are recorded, not judged), 0, or None when
    the state could not be restored (error says why)."""
    mj = _mujoco()
    if task_spec is None:
        from wsp_policy.core.types import TaskSpec as task_spec
    row: dict[str, Any] = {k: episode.get(k) for k in ROW_KEYS}
    row.update(t=cap.get("t"), recheck_steps=steps, strict=None, error=None)
    t0 = time.time()
    env.reset(task_spec(episode["suite"], int(episode["task_id"])), int(episode["episode_seed"]))
    try:
        restore(env, cap)
    except (StateMismatch, ValueError) as err:
        row["error"] = f"{type(err).__name__}: {err}"
        return row
    model, data, inner = handles(env)
    row["goal_at_restore"] = bool(inner._check_success())
    row["arm_held"] = hold_pose(inner)
    eef0 = eef_position(inner)
    for _ in range(steps):
        env.step(OPEN_ACTION.copy())
    model, data, inner = handles(env)
    mj.mj_forward(model, data)  # positions and contacts of the state reached, not of the substep before it
    eef1 = eef_position(inner)
    goal = bool(inner._check_success())
    contacts = gripper_contacts(env)
    touching = sorted(name for name, c in contacts.items() if c["contacts"])
    row.update(goal_holds=goal, contact=bool(touching), touching=touching, contacts=contacts,
               eef_drift_mm=None if eef0 is None or eef1 is None else round(1000 * float(np.linalg.norm(eef1 - eef0)), 1),
               strict=int(goal), seconds=round(time.time() - t0, 2))
    return row


def recheck_records(env: Any, records: Iterable[dict], *, steps: int = RECHECK_STEPS, limit: int | None = None,
                    task_spec: Callable | None = None, say: Callable[[str], None] = print) -> list[dict]:
    """recheck every standard success of the records (a success without a saved state gets a row with error
    "no saved state": such an episode would have to be replayed to its first success)."""
    rows = []
    successes = [r for r in records if r.get("success") == 1]
    for k, r in enumerate(successes[:limit] if limit is not None else successes, 1):
        cap = (r.get("strict_state") or {}).get("success")
        if cap is None:
            row = {**{key: r.get(key) for key in ROW_KEYS}, "strict": None, "error": "no saved state"}
        else:
            try:
                row = recheck(env, r, cap, steps=steps, task_spec=task_spec)
            except Exception as err:  # noqa: BLE001 - one episode's failure is that row's error, not the run's
                row = {**{key: r.get(key) for key in ROW_KEYS}, "strict": None, "error": f"{type(err).__name__}: {err}"}
        rows.append(row)
        say(f"[{k}] {row['tier']} {row['episode_id']}: strict {row['strict']}"
            + (f" ({row['error']})" if row.get("error") else f" goal {int(row['goal_holds'])}, touching {row['touching']}"))
    return rows


def summarize(rows: Sequence[dict]) -> dict:
    """Acceptance (strict / checked successes) per tier and over all tiers; why the others failed."""

    def part(rs: Sequence[dict]) -> dict:
        checked = [r for r in rs if r.get("strict") is not None]
        acc = sum(r["strict"] for r in checked)
        return {
            "successes": len(rs),
            "checked": len(checked),
            "accepted": acc,
            "acceptance": round(acc / len(checked), 4) if checked else None,
            "goal_lost": sum(not r["goal_holds"] for r in checked),
            "contact": sum(bool(r["contact"]) for r in checked),
            "contact_only": sum(bool(r["contact"]) and r["goal_holds"] for r in checked),
            "goal_not_at_restore": sum(not r.get("goal_at_restore", True) for r in checked),
            "errors": len(rs) - len(checked),
            "arm_held": sum(bool(r.get("arm_held")) for r in checked),
            "eef_drift_mm_median": round(float(np.median(drift)), 1) if (drift := [r["eef_drift_mm"] for r in checked if r.get("eef_drift_mm") is not None]) else None,
            "eef_drift_mm_max": max(drift) if drift else None,
        }

    tiers: dict[str, list[dict]] = {}
    for r in rows:
        tiers.setdefault(str(r.get("tier")), []).append(r)
    return {"all": part(rows), "by_tier": {t: part(rs) for t, rs in sorted(tiers.items())}}


# ---- command line ------------------------------------------------------------------------------------------------------


def report_path(out_root: Path, arm: str, plan: dict) -> Path:
    from wsp_eval import evalrun as ev

    return ev.arm_dir(out_root, arm, plan["split"]) / "strict" / f"{plan['name']}.{plan['episodes_sha256'][:12]}.json"


def main(argv: Sequence[str] | None = None) -> int:
    from wsp_eval import evalrun as ev

    p = argparse.ArgumentParser(prog="python -m wsp_eval.strict", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("recheck", help="the strict predicate on every success of an arm on a plan")
    q.add_argument("--arm", required=True)
    q.add_argument("--plan", required=True)
    q.add_argument("--out-root", default=None, help="default $WSP_DATA_ROOT/outputs/eval")
    q.add_argument("--steps", type=int, default=RECHECK_STEPS)
    q.add_argument("--limit", type=int, default=None, help="at most this many successes (smoke tests)")
    q.add_argument("--report", default=None, help="default <out-root>/<arm>/<split>/strict/<plan>.<sha12>.json")
    a = p.parse_args(argv)

    plan = ev.load_plan(a.plan)
    out_root = Path(a.out_root) if a.out_root else ev.default_out_root()
    recs = ev.load_episodes(a.arm, plan["split"], out_root=out_root, plan=plan, require_complete=False)
    ev.require_gpu()
    ev.set_render(plan["render"])
    from wsp_policy.core.registry import build

    env = build("env", "libero")
    t0 = time.time()
    try:
        rows = recheck_records(env, recs, steps=a.steps, limit=a.limit, say=lambda m: print(m, flush=True))
    finally:
        env.close()
    rep = {
        "arm": a.arm, "split": plan["split"], "plan": plan["name"], "plan_sha256": plan["episodes_sha256"],
        "plan_episodes": plan["n_episodes"], "episodes_found": len(recs), "steps": a.steps,
        "action": OPEN_ACTION.tolist(), "strict_version": STRICT_VERSION, "checked": ev.now_iso(),
        "seconds": round(time.time() - t0, 1), "gpu": os.environ.get("CUDA_VISIBLE_DEVICES"), "code": ev.code_hashes(),
        "summary": summarize(rows), "rows": rows,
    }
    path = Path(a.report) if a.report else report_path(out_root, a.arm, plan)
    ev.refuse_listed(path)
    ev.write_json(path, rep)
    if plan["split"] == "heldout":
        ev.private(path, ev.PRIVATE_FILE)
    s = rep["summary"]
    for tier, v in [("all", s["all"]), *s["by_tier"].items()]:
        print(f"{tier:6s} accepted {v['accepted']}/{v['checked']} of {v['successes']} successes"
              f" (goal lost {v['goal_lost']}, gripper contact {v['contact']}, errors {v['errors']}; hand drift median "
              f"{v['eef_drift_mm_median']} mm, max {v['eef_drift_mm_max']} mm)")
    print(f"report: {path}")
    return 0 if s["all"]["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
