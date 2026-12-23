# paymentsbenchmark.com

Static source for <https://paymentsbenchmark.com>: the APB v3.1 category, method, benchmark, evidence and enterprise site. Every page is pre-rendered HTML that works without JavaScript; scripts only add motion (off with prefers-reduced-motion), the menu, the scenario tabs, the demo modal, the form helper, the click-to-load video and the simulator. No cookies, no trackers.

## Data

The site never restates numbers by hand. `build.py` and `v3.py` read, from the main repository:

- `results/world/reference.json`: version matrix, Authority Levels, reason codes, episodes (`python -m apb.guard.docs`)
- `results/world/world-0.2.0.json`: APB World results (`python -m apb.guard.world`)
- `results/submissions/`: outside agents on the leaderboard, rescored at build time by `apb/guard/submission.py`
- `results/world/sample-receipts.json`: real Decision Receipts
- `docs/METHOD.md` and `docs/METHOD_V0_1.md`: published as `/method.md` and `/method-v0.1.md`
- `results/benchmark.json`: the v0.1 corridor tables on `/results` (method apb-0.1)
- `results/llm_runs/`: the observed real-model runs, read by `observed.py`

## Build

```
python build.py
```

Writes `dist/` (deployable, clean URLs) and `preview/` (relative links). Both are git-ignored. The product video is not in git: place `APBv2.web.mp4` in `media/` first, or set `APB_SKIP_VIDEO=1` to build without it (CI does this).

## Deploy

`deploy/deploy.ps1` uploads `dist/` to the host, swaps releases atomically and rolls back on failure. It is separate from `git push`, which only redeploys the APB Guard demo. Pages link CSS and JS with a content hash, so a deploy needs no cache purge. See [../docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).

## Contact form

There is no backend. The form opens the visitor's mail app addressed to `CONTACT` in `build.py`. Mail forwarding for that address is set up and tested.

The site serves Manrope and IBM Plex Mono from `src/fonts/` (SIL Open Font License). The older font files there are no longer loaded; they are still published so their URLs keep working.

`src/assets/app.css` holds the header, footer and home page (compiled Tailwind plus hand-written rules; there is no CSS build step). `src/assets/site.css` styles the inner pages.
