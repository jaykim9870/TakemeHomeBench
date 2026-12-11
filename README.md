# TakeMeHomeBench

A Minecraft benchmark for **same-view revisit consistency**: follow a fixed action
trajectory away from a tower and return to its reference camera view. The intended
use is to compare a model's returned view with the reference view under the same
camera/action protocol. This repository contains the compact artifact format,
fixed benchmark settings, collection integration, selected generation checks,
loader, and human review interface. It does **not** include a trained model or a
final model-evaluation metric implementation.

The planned benchmark is **10 locations × 5 towers × 24 routes = 1,200 episodes**:

| Biome | Locations |
|---|---|
| Plains | `plains_policy`, `plains_2`, `plains_3` |
| Desert | `desert_policy`, `desert_2` |
| Snow | `ice_plains_policy`, `ice_plains_2` |
| Savanna | `savanna_policy`, `savanna_2`, `savanna_3` |

Towers: twin, terraced, gable, timber, battlement. Routes include direct departures
and triangle/square/eight-point-star contours with fixed orientations and action
sequences. A 25-frame prefix is part of an episode, **not** a complete episode.
Generation and user verification are ongoing; the 1,200-condition list is a plan,
not a statement that all episodes or human reviews are finished.

## Install and inspect

Use Python 3.10+ and install FFmpeg separately for on-demand review previews.
No Minecraft installation is needed to load or review downloaded compact data.

```sh
git clone https://github.com/jaykim9870/TakemeHomeBench.git
cd TakemeHomeBench
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
python -m takemehome.cli list --configs configs
python -m takemehome.cli inspect data/savanna_3/battlement__star8_A16_back
```

The last command requires an existing completed episode. No data, images,
Minecraft binaries, runtime caches, credentials, or review database are included.
The `configs/` directory is used from the checkout; it is not installed as wheel
package data. Settings and route plans are shared by content hash, not copied for
every episode. Ordered targets and source/cover contracts are kept separately.

## Generation: external engine prerequisite

**This is not a turnkey replacement for the collection machine.** Stock MineDojo
alone does not provide the server-side source guards, correlated batch requests,
chunk/reload provenance, or fixed natural-tree references required by these scenes.
The repository intentionally does not ship Minecraft/Malmo/Forge, engine build
copies, run-specific certificates, or saved reference observations. The validated
external engine adapter and its reference assets must be installed separately.
There is no bundled fallback that weakens those checks. See
[the engine integration contract](docs/engine.md) before attempting generation.

The collection integration is `takemehome/generate.py`; it invokes a trusted,
hash-pinned adapter, enforces a shared file lock, 64 GiB start reserve, 600-second
capture timeout, completion reuse, and first-failure stop without automatic retry.
Its public portable wrapper is newly extracted and has only syntax/import and
configuration checks here, **not a fresh simulator validation**. Local production
services were not switched to it.

After installing an adapter satisfying that contract, create an **untracked**
`local.engine.json` with its commands and asset hashes. Then:

```sh
python -m takemehome.cli generate --adapter local.engine.json \
  --configs configs --data data --state state \
  --site savanna_3 --case battlement__star8_A16_back
```

Omit `--case` for that site's remaining planned episodes. All concurrently launched
sites must use the **same state directory** so the common lock is shared. The
adapter must terminate its own child processes/containers and confirm quiescence
before temporary files can be removed. Never run a second queue over the same
output tree. Failed attempts require explicit operator review; this tool does not
retry them. Input scene changes require a new scene identity and output namespace.

## Six permanent files per completed episode

| File | Contents |
|---|---|
| `episode.json` | Site/scene/tower/route, camera, frame count/phases, reference/last frame indices, shared settings reference, artifact-specific review identity |
| `trajectory.npz` | `actions[N,8]`, `poses[N,5]` (`x,y,z,pitch,yaw`), `received_monotonic[N]`, `time[N]`, `post_step[N]` |
| `actual.mkv` | Lossless FFV1 RGB recording at 10 fps |
| `reference.png` | Exact reference frame 24 |
| `last.png` | Exact last frame of the frozen route |
| `result.json` | Completion/check status, compact first-failure summary, real capture timing; optional bounded exception-usage summary |

A failed attempt may have only `result.json`; it is never counted as complete.
`time` is the nominal trajectory clock; `received_monotonic` is observation receipt
time. Neither is queue wall time. Actions are the original MineDojo eight-element
vectors, including the initial no-op; do not shift them relative to video frames.
The shared settings live once under `data/shared/`. Large grids, duplicate raw
observations, journals and detailed logs are consumed during generation in
case-local temporary storage; they are not permanent compact artifacts.

`load()` performs structural loading, **not** full scene revalidation. Loading does
not require pickle. Full historical revalidation cannot be reconstructed from six
files alone; this is an intentional storage tradeoff.

```python
from takemehome.artifacts import load
metadata, trajectory, result = load("data/savanna_3/battlement__star8_A16_back")
reference_pose = trajectory["poses"][metadata["reference_frame"]]
return_pose = trajectory["poses"][-1]
```

## Human review and Verified

```sh
python -m takemehome.cli review-config --configs configs --data data \
  --output local.review.json
python -m takemehome.cli review --registry local.review.json \
  --db state/reviews.sqlite3 --port 8765
```

Open **http://127.0.0.1:8765/review/**. The server binds only to localhost; use your
own authenticated tunnel for remote access. It is not an Internet-facing service.
Choose biome, location, tower, route, and completion/Verified filters. Frames are
decoded from the lossless source on demand; the preview cache is disposable and
limited to three episodes. BEV shows the recorded trajectory, not a new validation.

Representative mode has **240 site × route groups**. A valid existing individual
Verified result is preferred when first pinning a representative; otherwise the
first available completed episode is pinned. Later completions do not silently
replace it. Group review and individual episode review are separate; a group flag
is never copied to the other four towers. Verified can be set or cleared and is
persisted in SQLite, separate from automatic checks. Selection/playback is retained
on refresh while still matching the filter; an empty filter clears the detail view.

Back up your own review database separately. Keep an existing `review_key` only
when moving the **identical artifact and scene**; a new capture gets a new key.
Scene/artifact replacement invalidates the old representative rather than copying
its Verified flag. This repository contains no user review flags or database.

## Checks and limits

The validated collection pipeline uses exact source/cover contracts, ordered
bounded repairs (up to 32 cells, at most three applications), fresh full target
observations, tower stability for **40 steps**, corridor stability for **226 steps**,
per-frame body/liquid and fixed tree/terrain checks, and the fixed visibility gate
(**at least 9 target ray hits**). Requested grids require session/nonce freshness,
unique coordinates, exact bounds, IDs and metadata. Unknown or partial responses
are not success. Source guards and coordinate-limited natural-state exceptions are
engine obligations, not generic allowances in the loader.

The extracted [geometry/behavior check](takemehome/checks/geometry_entry.py) checks
frozen actions, fixed frame endpoint, return position/height/angle, final speed,
stationary stops, route geometry, walking material/friction, visibility, and a
fixed pinhole projection. The producer separately decodes the saved FFV1 video and
compares every RGB frame hash before compact finalization. Current constants and
plans are in `configs/`; selected exact-grid, batch-response, leaf-bit and copy
helpers are in `takemehome/checks/`. These helpers do not replace the native engine
checks, and their presence is not a certificate for an arbitrary engine build.

Projection agreement is not rendered-pixel equality. Observation boundaries do
not certify terrain or tree connections outside them. Historical intermittent
reload failures are not claimed solved by a successful later run. In particular,
this public wrapper adds no grass exception or reload approval policy. Human
Verified is not an automatic quality guarantee. Model rollout/evaluation code and
any final evaluation score definition remain outside this release.

## Repository scope

Only portable code and common configuration are included. Historical experiments,
per-run source/build copies, natural-observation datasets, private launchers,
service files, binaries, archives, credentials and private absolute paths are
excluded. [External dependencies](docs/engine.md) must be obtained from their
respective projects under their own licenses. No engine assets are redistributed.
