# Weather Aware Truck Routing

Build a React and Django trip planner that compares three routes using load, time and weather at estimated checkpoint arrival times.

## Review status

Phases 8–10 were grouped for final review. All 26 Django tests, 8 frontend tests and the Vite production build passed. Automated coverage includes provider fixtures, scoring, tie breaks, partial weather coverage, 49 forecast hours, rendering and stale responses. Live provider access, mobile and desktop map interactions, fresh installation and screenshots remain unverified. Network sockets were blocked and Edge failed to initialize its graphics process.

## Review process

Implement one phase, run its checks, explain the changes and provide a demonstration. Record findings here and wait for explicit user approval before starting the next phase. Resolve issues and repeat review when needed.

## Phase tracker and acceptance checks

1. **Setup — approved.** React, Vite, Tailwind, Axios, Django REST Framework, SQLite, environment settings, local CORS and GET /api/health/. Two Django tests and the frontend build passed with offline packages. Follow [README](README.md) to verify connected, unavailable and recovery states in a browser. Fresh dependency installation and live browser verification remain pending.
2. **Dashboard updated.** The single routing dashboard replaces the separate sample weather view. It includes an origin-local departure guard, animated truck header, animated truck following the selected route with pause and replay controls, hazard markers, loading feedback and motion controls. Test future departures at different origins, expired trips and midnight rollover.
3. **Geocoding — approved. Five backend tests, build and static location rendering passed. Live HERE and interactive map verification pending.** Connect HERE address autocomplete through GET /api/geocode/. Load Leaflet 1.9.4 directly in React with attributed OpenStreetMap tiles. Use the local city list when no key is configured. Fit both markers and test ambiguous, invalid and identical locations.
4. **Routing — implemented, continued to phases 5–7 at user request.** Mocked tests passed. Live HERE route and map checks pending due to network restrictions. POST /api/routes/ requests a HERE truck route and two alternatives at departure. Show distinct selectable paths, distance, duration and ETA. Verify road alignment and explain fewer alternatives without duplicating routes.
5. **Checkpoints — implemented, awaiting review.** Walk cumulative route geometry, include both endpoints once and interpolate provider segment durations. Verify all intervals, short routes, partial final segments and matching destination ETA.
6. **Weather — implemented, awaiting review.** POST /api/trip-analysis/ coordinates routing, checkpoints and batched, cached Open-Meteo forecasts. Match hourly periods to checkpoint ETAs in UTC, respecting precipitation accumulation windows. Show local time, wind, rain, snow and temperature. Test unit conversions, time zones, changed departure, missing coverage and provider failures.
7. **Risk — implemented, awaiting review.** Apply the rules below in a separate backend service. Show reasons and levels in checkpoint popups and map markers. Test below, exactly at and above every boundary, combined hazards and load overrides.
8. **Recommendation — implemented and tested.** Extend trip analysis with risk mileage, weighted average, ranking and recommendation rationale. Test ties, faster risky routes, incomplete coverage and all routes excluded.
9. **Heatmap — implemented and tested with simulated forecasts.** GET /api/weather-grid/ retrieves cached hourly corridor forecasts. Start with a 25-mile buffer and 10-mile grid, coarsening for provider limits. Render a toggleable risk overlay for departure +0 through +48 hours in hourly steps. Show timestamp and unavailable periods. Verify slider changes leave ETA risks and ranking intact. Recalculate on departure edits.
10. **Final review — automated checks complete, live browser review pending.** Run backend and frontend regression tests, real trip comparisons, mobile checks, provider timeout and stale response tests. Review performance, caching, credentials and attribution. Document setup, algorithms, limitations, screenshots and deployment.

## Risk and ranking contract

| Score | Level | Wind mph | Rain in/hr | Snow in/hr |
|---|---|---|---|---|
| 1 | Low | <25 | <0.10 | <0.5 |
| 2 | Moderate | 25 to <35 | 0.10 to <0.25 | 0.5 to <1 |
| 3 | High | 35 to <45 | 0.25 to <0.50 | 1 to <2 |
| 4 | Severe | 45 to <55 | 0.50 to 1 inclusive | 2 to 3 inclusive |
| 5 | No Travel | ≥55 | >1 | >3 |

Use the highest condition score. Wind ≥55 means No Travel for every load. At 45 to <55 mph, loads over 30,000 lb mean No Travel. At 35 to <45 mph, loads over 40,000 lb raise wind risk to Severe. Use green, yellow, orange, red and purple with text labels. Mark missing data gray and unknown.

Assign each segment the worse endpoint risk. Sum actual miles by category. Divide the sum of score times miles by total miles for average risk. Keep routes with unknown or No Travel checkpoints visible but ineligible. If none qualify, withhold recommendation and suggest reviewing departure time. Minimize Severe miles, then High miles, then average risk, then travel time, using each only to break prior ties.

## Working assumptions

Start with US routes and origin-local departure times. Verify HERE access, pricing and provider limits before integration. Keep provider secrets in Django. Cargo weight is distinct from gross vehicle weight. Document any missing truck dimensions and restrictions. ETAs exclude breaks. Forecast-based recommendations cannot guarantee safety. Accounts, saved trips, GPS navigation and automatic rerouting are outside this first version.








