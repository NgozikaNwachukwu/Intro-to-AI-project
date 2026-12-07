# Navigator UI Guidelines

- Every workflow must work from labelled controls and searchable start/destination lists; map clicking is optional.
- Keep accessibility needs visible in the sidebar and use plain language: “Step-free (no stairs)” and “Poor weather (indoor routes only)”.
- Pair colour with marker shapes, line patterns, and text. Keep graphic contrast at or above 3:1 and text contrast at or above 4.5:1 against the map background.
- Every map has a text summary, route metrics, a search log, readable directions, and a directions download. Alert elements announce route found, already-there, and no-route states.
- Explain no-route outcomes with reachable-location counts and a practical next action. Never imply Greedy is guaranteed cheapest.
- Replay is user-stepped; do not autoplay or flash. Keep the route, current expansion, waiting locations, and explored locations visually distinct.
- Use one shared map for comparisons, with explicit costs and search counts. Generate comparison statements from measured values.
- On maps above 200 locations, hide node labels and retain hover details. Keep labels and route distances enabled on small maps.

## Verification Status

- Keyboard and list-only operation: basic controls, tabs, and the accessibility expander were exercised from the keyboard; a full tab-order walkthrough remains to be done.
- Contrast: automated against the shared theme tokens in `tests/test_figures.py`.
- Text alternatives: route result, metrics, directions, map summary, and search log are present.
- Browser accessibility snapshots were inspected, but a full screen-reader/WCAG audit was not performed.
- Screenshots: see `docs/screenshots/` when generated in an environment with Playwright and Chromium.