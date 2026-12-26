# مواعيد القطار والمترو — Cairo transit departures

**Live: https://ahmed1mohsen.github.io/cairo-transit/** — deployed by
`.github/workflows/deploy.yml` on every push to `main`; the timetable it serves
is at `/api/timetable.json`, refreshed daily by `.github/workflows/refresh.yml`.

An Arabic-first, RTL web app that shows the next departures for Cairo's Green
Line 3 (GL3) and the LRT (the New Administrative Capital line), built from the
operator's published timetable (Mobility Cairo / RATP Dev,
`orchestra-api.ratpdev.com`). It is a timetable reader, not live tracking, and
it says so on the page.

This repo is the whole product: the app, the timetable it serves, the pipeline
that harvests that timetable, and the Android wrapper.

```
index.html            page frame: RTL, Arabic, manifest, icon
src/
  App.tsx             the whole UI and logic
  main.tsx            entry: load the timetable, then render
  data.ts             how the timetable is loaded (API first, baked copy second)
  timetable.json      the timetable the app ships with and the API serves
  stations.ts         station directory: names, coordinates, shared stops
  style.css           all styles, every class prefixed tr-
  host.tsx            stand-ins for the two components the File viewer supplied
public/
  api/                (built) the timetable as JSON, at /api/timetable.json
  manifest.webmanifest, icons/
  .well-known/assetlinks.json   for the Android app (see Android below)
pipeline/
  fetch3.py           harvests the operator API into raw JSON
  build_dataset.py    raw harvest -> app-data.json, with the 250 m station matching
  make_api_json.py    app-data.json -> src/timetable.json (packed, ~250 KB)
  refresh.py          one scheduled refresh: dates, harvest, build, pack, validate
  diff.py, compare_fields.py, stop_names_ar.json
  sample-harvest/     the raw harvest behind the current timetable.json
docs/RUNBOOK.md       the operational history: every refresh, the API quirks
twa/                  the Android (TWA) wrapper manifest
.github/workflows/    deploy.yml, refresh.yml, android.yml
```

## Run it

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # dist/, with dist/api/timetable.json
npm run preview
```

`vite.config.ts` sets `base: './'`, so one build works at a `github.io/<repo>/`
subpath, on a custom domain, or at a server root.

## How the data reaches the app

1. **`src/timetable.json` is the canonical timetable.** It is packed (each
   stop/direction is a `"minutes:headsignIndex"` string), about 250 KB.
2. **The app fetches `api/timetable.json` at startup** and uses it if it loads,
   so a refresh reaches phones without a rebuild. If the fetch fails it renders
   the copy baked into the build, so the page never comes up empty.
3. **`.github/workflows/refresh.yml` refreshes it daily** at 04:20 Cairo: it
   harvests the operator, rebuilds, validates, and commits `src/timetable.json`
   only when the timetable actually changed. It then deploys the site itself,
   because a commit made with `GITHUB_TOKEN` does not trigger `deploy.yml`.

No phone ever calls the operator directly; the operator is read by GitHub
Actions, and the app reads one JSON file from its own domain.

`pipeline/refresh.py` decides the three sample dates itself: the next weekday,
Friday and Saturday that the feed actually serves (it probes, because the
published window moves), each at least a day out. If the feed will not serve a
Friday or Saturday, the last good sample of that day is carried forward rather
than dropped; if no weekday can be served the run fails loudly and the
timetable stays as it was. Totals are checked against a floor and against the
previous run, so a partial harvest can never ship.

## TIMETABLE_HISTORY.md

One line per scheduled check, appended by `pipeline/refresh.py` and committed by
the refresh workflow: the check date, the data date, a hash of the timetable
payload, the departure totals per day type for both lines, and what changed
compared with the previous line. It is written on quiet days too, so the record
shows how often the operator actually republishes, not only the days something
moved. A history-only commit carries `[skip ci]` and `deploy.yml` ignores it, so
recording a check never rebuilds or redeploys the site.

## Rules the app keeps (do not regress these)

- Departures only. No map, no basemap tiles, no tab bar. The operator's
  timetable is the source, and the page says "جدول المشغل، مش تتبع لحظي".
- Arabic first, RTL, phone-first layout.
- Two stamps, two meanings: the pill shows the last check date ("اتفحص
  <date>"), the footer shows the data date ("بيانات <date>"). A refresh that
  changes nothing moves the check stamp only.
- The line map is a list of stops in the direction of travel, with times that
  belong to one train. A stop the train cannot reach shows no time.
- Nothing is invented. If a feed does not decode, the app shows the stop list
  without times.

## Android (TWA)

`twa/twa-manifest.json` wraps the site as a Trusted Web Activity: package
`app.ahmedmohsen.cairotransit`, standalone, portrait, built with Bubblewrap.
The generated Gradle project, the signing keystore and the build outputs are
gitignored; the manifest is the source of truth.

Build it with Bubblewrap and the keystore, whose password lives in the vault:

```bash
cd twa
BUBBLEWRAP_KEYSTORE_PASSWORD=... BUBBLEWRAP_KEY_PASSWORD=... bubblewrap build
```

Android only opens the app full screen when the site's origin proves the app is
its own. That proof is `.well-known/assetlinks.json` served at the origin root,
which for this site is https://ahmed1mohsen.github.io. A project page cannot
serve the root, so the file lives in a separate user-site repo,
`Ahmed1Mohsen/Ahmed1Mohsen.github.io`, holding nothing else.

The fingerprint in that file must be the certificate Android actually sees:

- for an APK installed by sideloading, the upload key held in this repo's vault
  item "Android upload key cairo-transit";
- for an install from Play, the app signing key Google holds, whose SHA-256
  appears in Play Console under App integrity. Add it alongside the upload key
  once the first bundle is uploaded.

## What is left

- The repo has to exist on GitHub and be pushed to; the site goes live on the
  first push to `main` once Pages is set to deploy from GitHub Actions.
- The Android signing key, its four secrets, and the Play Console listing.
