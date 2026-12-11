# External capture adapter

The public portable runner has an explicit external-engine boundary. This release
is sufficient for configuration inspection, compact loading and human review.
Fresh generation additionally requires the validated custom capture backend; this
repository does not claim a stock-engine installation is equivalent.

Upstream sources (install separately under their respective licenses):
- MineDojo: https://github.com/MineDojo/MineDojo
- Project Malmo: https://github.com/microsoft/malmo
- Minecraft Forge: https://files.minecraftforge.net/
- FFmpeg: https://ffmpeg.org/download.html

The recorded collection environment uses Minecraft 1.11.2, Java 8, and MineDojo
container `minedojo/minedojo@sha256:7949f6078812fc2263547dd1d38b1b65990d95490a7034bffda8f7ddbe7f8127`.
The digest identifies the base image, **not** the required patched engine. A new
machine needs the custom rich-grid/request/batch, chunk provenance, tree and seed
integration and location-specific fixed reference assets. They are not obtainable
merely by installing the base image. Run-specific reference grids and proofs are
excluded as data/evidence, not silently replaced by current observations.

## Local configuration

Create `local.engine.json` outside tracked files; use your own executable paths:

```json
{
  "assets": {
    "/your/engine/capture_adapter.py": "REPLACE_WITH_SHA256",
    "/your/engine/production.jar": "REPLACE_WITH_SHA256"
  },
  "preflight_command": ["/your/python", "/your/engine/capture_adapter.py", "--preflight"],
  "command": ["/your/python", "/your/engine/capture_adapter.py", "--capture"]
}
```

These are argv arrays, never shell fragments. Do not put credentials here.
The adapter reads `THB_INPUT` (expanded episode plan/settings), `THB_CONFIGS`,
`THB_WORK`, and `THB_TIMEOUT_SECONDS`. Pin **all transitively loaded** executable and
input assets; the adapter must check its production resource processing and the
actual loaded class/JAR hashes, not only source files. `--preflight` must not create
an environment and must check actual UID/mount output access. Use four CPUs and
one environment per attempt. Capture timeout includes initialization; common-lock
waiting is excluded. Container shutdown must be inside the adapter's deadline.

## Required execution order

1. Validate site, input/code identity and world/environment/derived launcher seeds.
2. Complete location-specific chunk population barrier, exact fixed pre-Drawing
   references, approved source and preservation boundaries. Apply authorized
   pre-Drawing leaf protection and connected-tree clearance in the approved order.
3. Place the location's terrain/selected tower; obtain fresh registry-ID/meta grids.
4. Apply the mob and source policies; check every source before the first mutation.
5. Follow each site's ordered dependency phases: structural/grass/covered dirt,
   fresh full observations and bounded server repair batches, preserving source,
   cover, fluid/coarse and natural-tree contracts. Do not infer new permissions.
6. Check final targets, 40-step tower stability and 226-step corridor stability.
7. Execute the exact prefix/post action plan with frame-level collision/liquid,
   pose, tree, chunk and visibility checks. No in-episode terrain repair or camera
   correction. Stop at the fixed last frame, not the best matching frame.
8. Decode FFV1 and compare all captured RGB hashes, then perform the geometry and
   behavior checks. Preserve the first error, then terminate all owned resources.

The runner expects temporary `actual.mkv`, `frame_024.png`, last `frame_NNN.png`,
`trajectory_rays_voxels.npz` (`actions`, `poses` plus transient checker arrays),
`observations.jsonl`, `capture_result.json`, `audit.json`, and `receipt.json`.
The geometry entry accepts `SITE_BENCH`, `SITE_OUT`, `SITE_DATA`, `TOWER_ASSETS` and
one case argument, matching the original temporary capture layout. It is a
producer-side check, **not** a loader for the permanent six-file format.

`receipt.json` must contain `passed: true`, the exact frame count, and individually
successful checks named in `compact.REQUIRED_CHECKS`. The receipt is a trusted
producer output, not a proof for an unknown adapter. Merely constructing these
booleans is not an implementation of the checks. `capture_result.json` and
`audit.json` must also contain their actual results. Natural-state exceptions, if
any, remain site/coordinate/path/evidence limited in that backend.

Write `quiescent.json` with `{"terminated": true}` only after every owned process
and container is stopped. Temporary material is then discarded after the compact
result (or bounded first failure) is committed. Missing quiescence retains the
working directory for operator resolution instead of racing a live writer. A persistent capture-owner guard blocks subsequent
starts if termination is unresolved; an operator must resolve it explicitly.

For failures, existing `barrier_failures.jsonl`, `client_barrier_failure.json` or
`barrier_error.txt` can supply the compact summary. `errors.brief()` limits saved
state-difference samples to four cells; no full arrays or call traces are retained.
No runtime error changes approval conditions or triggers automatic retry.
