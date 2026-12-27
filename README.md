# Weather Aware Truck Routing

## Start with Docker Compose

Start Docker Desktop in Linux container mode or use Docker Engine with Compose v2.24 or later. Keep your existing `backend/.env`. On a fresh checkout, copy `backend/.env.example` to `backend/.env` and set `HERE_API_KEY` for geocoding and routing. Run these commands from the folder containing `compose.yaml`.

```powershell
docker compose up --build -d --wait
docker compose ps
Invoke-RestMethod http://localhost:8080/api/health/
```

Visit **http://localhost:8080**. No local Python or Node installation is required. The first build needs internet access for images and packages. Health checks cover Django and the Nginx proxy. External provider access is tested by selecting **Find routes**.

- **Update** by running the same startup command after code or configuration changes.
- **Troubleshoot** with `docker compose logs --tail=100 backend web`. If the engine is unavailable, open Docker Desktop and check that `docker version` shows a Server section.
- **Stop** with `docker compose down`. The named volume `routecast-data` holds a separate SQLite database and an automatically generated Django secret. Both survive container replacement. Avoid deleting the volume. The local development database stays separate.
- **Change port** by setting `ROUTECAST_PORT=8090` in a project-root `.env` file. This is separate from the backend credentials.

### Deploy to one server

Copy the source and Compose files to a host with Docker. Provision `backend/.env` privately on that server. Set `ROUTECAST_HOST=routes.example.com` in the root `.env` using your real domain. Run the startup command there. Put an HTTPS reverse proxy on that host in front of `127.0.0.1:8080`, preserve the original Host header, allow 90 seconds for upstream requests and apply access controls and rate limits. The default binding is loopback only. Keep it that way when using a proxy on the same host.

Nginx serves the React build and forwards `/api/` to the internal Waitress WSGI service. Django runs migrations automatically with debug disabled. Both images exclude local environment files. Back up the named volume before upgrades. Keep a single backend replica while SQLite and the in-memory trip cache are in use.

Use **Truck routes** to compare a real trip. Configure HERE_API_KEY in backend/.env, start both services and click Find routes. Departure times must be in the future in the origin's time zone. The editor shows the earliest departure and rechecks it on submission. Refreshing an expired trip reopens the editor. Use Motion off to stop decorative movement. The simulated truck follows the selected route in 25 seconds. Use Pause, Resume or Replay above the map. Switching routes restarts the preview. This is not live tracking or an ETA simulation. See [plan.md](plan.md) for review status.

## Run the prepared workspace

From the project root in PowerShell, start Django.

```powershell
backend\.venv\Scripts\python.exe backend\manage.py runserver
```

In another terminal from the same directory, start React.

```powershell
Set-Location frontend
npm.cmd run dev
```

Open http://localhost:5173 and expect **Backend connected**. Stop Django with Ctrl+C and click the desktop header connection status to see **Backend unavailable**. Restart Django and retry to verify recovery. The endpoint http://127.0.0.1:8000/api/health/ should return {"status":"ok"}.

## Fresh installation

Use Python 3.12 and Node 24. From the root with registry access, run these commands before starting the servers.

```powershell
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
backend\.venv\Scripts\python.exe backend/manage.py migrate
backend\.venv\Scripts\python.exe backend/manage.py test config
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
```

Optional local settings are listed in each folder's .env.example. Copy to .env in that folder to override defaults. Keep secrets in the backend. Local development settings are unsuitable for deployment.

The prepared offline environment uses system site packages (Django 5.1 and DRF 3.15.2) and cached npm archives. The fresh installation targets Django 5.2 and DRF 3.16 or newer within 3.x. Recheck tests after installation.




## Phase 3 location search

Start both servers. Open Truck routes → Edit trip, type at least three characters and choose a result. Try Austin and Waco, then Find routes. Check both marker popups and bounds. Springfield should offer two states in demo mode. Try identical endpoints and an unknown city. Geocoding requests the origin time zone from HERE. If missing, the exact departure check uses the routing response.

Without a key Django searches a local list of nine cities. Internet access is still required for Leaflet 1.9.4 from unpkg and OpenStreetMap tiles. Coordinates stay visible if the map fails.

For US address search, set HERE_API_KEY in backend/.env and restart Django. Keep the key out of frontend files. Confirm HERE account coverage and quotas for the intended use before live deployment. GET /api/geocode/?q=Austin returns source and results containing label, lat and lng. Django forwards the search text to HERE only when configured.

## Phase 4 truck routing

Restart Django after configuring HERE_API_KEY with Routing v8 access. Use Find routes for the default Dallas to Houston trip, or Edit trip to choose another pair. Departure uses the origin clock. ETA includes the destination UTC offset. Compare cards and select each line on the map. Only distinct alternatives without critical notices are shown. Verify restricted credentials, no available routes and partial results. The map requires network access to Leaflet and OpenStreetMap.

POST /api/routes/ accepts origin and destination objects with numeric lat and lng and a departure string in YYYY-MM-DDTHH:mm format. Results include geometry as latitude/longitude pairs, miles, seconds, departure, arrival and warnings. This uses a generic truck profile. Cargo weight is not gross weight. The routing-only endpoint does not include vehicle-specific clearance, driver breaks or weather scoring.

## Phases 5–7 review

Find routes now calls POST /api/trip-analysis/ with the same trip fields as /api/routes/ plus interval (10, 25 or 50 miles) and load (nonnegative cargo pounds). The original routing endpoint remains available. Each route includes checkpoints, incomplete and noTravel. See the ranking rules below.

1. Select a near-term trip, choose 25 miles and find routes. Select a card to see its markers, then select a checkpoint row to open its popup. A and B are the endpoints. Checkpoint timestamps use the browser time zone, labeled above the list. Route arrival uses the destination offset.
2. Repeat at 10 and 50 miles. Confirm that spacing changes and the destination appears once. Durations are interpolated over HERE spans, or over a section when detailed timing is unavailable.
3. Check weather at each stop. Wind and temperature are interpolated between UTC forecasts. Rain includes showers. Rain and snow are hourly totals converted to inches for the hour ending at or immediately after the ETA. Data comes from https://open-meteo.com/en/docs and is cached locally for 15 minutes. Unknown indicates incomplete weather coverage. A known No Travel trigger still takes precedence.
4. Wind of 45 to under 55 mph with cargo above 30,000 lb triggers No Travel. At 35 to under 45 mph, cargo above 40,000 lb raises wind risk to Severe. The test suite verifies these cases with controlled forecasts. These project rules are estimates and cannot establish road safety.

Run backend tests from the project root with backend\.venv\Scripts\python.exe backend/manage.py test config. The tests simulate both providers. Test the actual map, network access and forecast coverage separately with the running app.


## Review the complete trip

1. Open Truck routes. For a first comparison, choose Dallas and Houston, tomorrow at 08:00 origin time, 32,000 lb and 25 miles. Select Find routes. The provider may return fewer than three distinct usable alternatives.
2. Inspect the highlighted route and the explanation above the cards. Each interval inherits the higher endpoint risk. Miles in each category are summed using the actual interval length, including the short final leg. Average risk is the sum of score multiplied by miles, divided by total miles. See [plan.md](plan.md) for thresholds.
3. Routes with incomplete coverage or a No Travel checkpoint are ineligible. Compare eligible routes by severe miles, high miles, average risk and duration in that order. HERE order resolves exact ties. The recommended route may still have hazards. A recommendation does not guarantee safe travel or account for all vehicle restrictions.
4. Select another route and click a checkpoint. Compare the risk explanation, arrival forecast and marker. Check that the recommendation stays the same. Change the departure using Edit trip to calculate a new comparison.
5. Toggle Weather risk heatmap, move the slider to +24h and +48h and try playback. Each step shows one instant across all alternatives. The ETA-based checkpoint risks remain fixed. Missing cells appear gray. A missing heatmap does not replace the checkpoint forecasts.
6. Repeat at narrow and wide browser widths. Review the trip dialog, map zoom, playback, popups, keyboard navigation and route cards. Confirm that a past date and an earlier time today are rejected, while tomorrow morning is allowed. Check the truck preview, pulsing hazard markers and Motion off toggle.

## Forecast data and APIs

POST /api/trip-analysis/ returns a zero-based recommended index or null, a reason and a gridId when routes exist. Each route includes rank, riskMiles and averageRisk. GET /api/weather-grid/?id=<gridId> returns cell centers, cell dimensions in degrees, approximate spacing in miles, 49 ISO timestamps and one score per cell per hour. Null means unknown. The endpoint looks up a server-issued trip ID and uses the trip load.

The corridor uses an approximate 25-mile buffer and 10-mile grid, increasing spacing on long trips to keep the grid at 200 cells or fewer. Local distance projection and forecast resolution limit accuracy, especially on long trips. The grid is a sampled risk estimate, not live radar. Requests are batched in groups of up to 50 locations. Check provider quotas before repeated searches. For the development cache, forecast results expire after 15 minutes and trip IDs after 30 minutes or a Django restart. Refresh routes to update an open trip.

## Automated checks

From the project root in PowerShell run the following commands. The tests use controlled provider responses and static React rendering. They do not require real API keys or replace live map checks.

```powershell
backend\.venv\Scripts\python.exe backend/manage.py test config
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

## Deployment notes

- Install a clean environment using the fresh installation instructions. Keep HERE_API_KEY on the server. Configure DJANGO_DEBUG=false, a unique DJANGO_SECRET_KEY and DJANGO_ALLOWED_HOSTS as a comma-separated host list without spaces.
- For same-origin hosting, set VITE_API_URL=/ before building. Serve frontend/dist over HTTPS and forward /api/ to a production WSGI server running config.wsgi:application from backend. For example, install Waitress in the backend environment and run waitress-serve --listen=127.0.0.1:8000 config.wsgi:application from backend behind the reverse proxy. Allow sufficient time for weather batches. Use one process with the default process-local cache or configure a shared Django cache before using multiple processes.
- Run manage.py check --deploy with the deployment settings and review warnings. Limit public access and rate-limit the provider-backed endpoints at the proxy. Keep credentials and trip queries out of logs. Confirm HERE, Open-Meteo and map tile service usage terms, attribution and capacity for the intended deployment.
- Monitor health, provider timeouts, requests with missing forecasts and quota errors. Validate the real map and routing against a known trip before using this development build operationally. No production deployment has been performed.
The preview panel follows the nearest checkpoint by estimated route progress. Open a checkpoint popup to pin its forecast and close it to resume following the truck. Wind, rain and snow animations use that checkpoint forecast. The colored bar on each route card shows the share of miles in each risk category.
