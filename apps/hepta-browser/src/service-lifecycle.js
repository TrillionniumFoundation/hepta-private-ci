import { callWithDeadline } from "./runtime-boundary.js";
import { positiveInteger, requireRecord } from "./runtime-contract.js";

// The entrypoint owns this one channel, host and concrete subprocess driver.
// Disconnection fences admission immediately, even while a request is awaiting
// a durable journal write. Neither the fence nor cleanup resolves that effect.
export async function runOwnedBrowserService({
  service,
  channel,
  host,
  driver,
  timeoutMs,
  clock = () => Date.now(),
}) {
  positiveInteger(timeoutMs, "Browser service cleanup timeout");
  let cleanupPromise = null;
  const cleanup = () => {
    host.fenceExecution();
    if (cleanupPromise === null) {
      cleanupPromise = callWithDeadline({
        call: (_payload, context) => driver.shutdown(context),
        payload: null,
        now: clock,
        deadlineMs: clock() + timeoutMs,
        timeoutCapMs: timeoutMs,
        abortable: true,
        timeoutName: "browser driver",
      }).then((value) => {
        const observed = requireRecord(
          value,
          "Browser owner cleanup observation",
        );
        if (observed.stopped !== true) {
          throw new TypeError("Browser owner cleanup was not confirmed");
        }
        return observed;
      });
    }
    return cleanupPromise;
  };
  const disconnected = channel.whenClosed().then(cleanup);
  // The same promise is observed below. A blocked request must not make an
  // early cleanup failure an unhandled rejection or start another cleanup.
  disconnected.catch(() => {});
  let serviceFailed = false;
  let serviceError;
  try {
    await service.run();
  } catch (error) {
    serviceFailed = true;
    serviceError = error;
  }
  let cleanupFailed = false;
  let cleanupError;
  try {
    await cleanup();
  } catch (error) {
    cleanupFailed = true;
    cleanupError = error;
  }
  if (serviceFailed && cleanupFailed) {
    throw new AggregateError(
      [serviceError, cleanupError],
      "Browser service failed and same-worker cleanup was not confirmed",
      { cause: serviceError },
    );
  }
  if (serviceFailed) throw serviceError;
  if (cleanupFailed) throw cleanupError;
}
