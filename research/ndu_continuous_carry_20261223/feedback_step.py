"""SOURCE-ONLY explicit state-to-state composition, without an encoder call."""
from dataclasses import dataclass, field
from carry_reference import CarryReference, snapshot
import public_drive

@dataclass(frozen=True)
class FeedbackTransition:
    engine: object = field(repr=False,compare=False)
    projection: public_drive.DriveTrace
    physical: object

    @property
    def final(self):
        return self.physical.final

@dataclass(frozen=True)
class FeedbackPullback:
    initial: object
    feedback: object
    physical: object
    projection: public_drive.DrivePullback

def step(engine, state, actions, observed_feedback, remaining, masks,
         body, projection_weight, projection_bias, *, steps=4):
    if type(engine) is not CarryReference:
        raise ValueError("The source-admitted input-one carry engine is required")
    latent=engine.readout(state)
    drive=public_drive.project_public(latent,actions,observed_feedback,remaining,masks,
                                      projection_weight,projection_bias)
    physical=engine.step(state,drive.output,body,steps=steps)
    return FeedbackTransition(engine,drive,physical)

def pullback(transition, terminal):
    if type(transition) is not FeedbackTransition:
        raise ValueError("The actual composed transition is required")
    engine=transition.engine
    if (transition.physical.owner is not engine
            or transition.projection.output.tobytes()!=transition.physical.held_input.tobytes()):
        raise ValueError("The projection and physical trace do not describe one step")
    physical=engine.pullback(transition.physical,terminal)
    projection=public_drive.pullback(transition.projection,physical.held_input)
    # The control is a function of the OLD readout, so this term returns to the
    # old state, not to a fresh encoder state or the new physical endpoint.
    direct=physical.initial
    indirect=engine.readout_pullback(projection.hidden_readout)
    initial=snapshot(direct+indirect,direct.shape,"closed-loop initial cotangent")
    return FeedbackPullback(initial,projection.feedback,physical,projection)
