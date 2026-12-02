// This qualification hook captures the existing sample's SDK call without a model.
export async function resolve(specifier, context, nextResolve) {
  if (specifier === "@openai/codex-sdk") {
    return {
      url: new URL("./sample_capture_sdk.mjs", import.meta.url).href,
      shortCircuit: true,
    };
  }
  return nextResolve(specifier, context);
}
