# Transit timetable watcher — runbook

Assignment: keep https://files.instinct.com/0qinv9q0txny current.
File id file-01MA71744JK5HKSDQR7NGQ3WVJ, PRIVATE.
As of 2026-12-19 17:23: generation 4, published revision filerevision-01MA7ECA8FV9KWYTQWSSR1ZA1T.

## Layout (workspace box)
- /workspace/transit/harvest3/   CURRENT truth set (weekday 2026-12-20, friday 2026-12-25, saturday 2026-12-26)
- /workspace/transit/fetch3.py   CORRECT harvester (use this, not fetch_harvest.py)
- /workspace/transit/union_check.py   windowed-union probe: compares baked vs API for one line/day
- /workspace/transit/build3/     build dir (symlink harvest -> ../harvest3); holds app-data.json
- /workspace/transit/proof/      truth-set JSONs, the windowed-union response, the comparison table
- /downloads/transit-app/        File project (tools file checkout --file-id ... --path /downloads/transit-app)
- /downloads/transit-handover/transit-handover/   original handover. Its data/app-data.json is the OLD
  broken baseline — do NOT diff against it any more. Diff against proof/app-data-2026-12-19-corrected.json.

## THE API TRAP THAT BROKE GENERATION 3 (read before touching the harvester)
`next-departures` caps one response at timesCount (50) departures **per (direction, headsign) group**,
but still appends the remaining short-turn trips of each group. So a single call at 04:50 returns ~106
rows sorted by time whose last row is a real 23:45 trip, while the middle of the evening is missing.
The handover script stopped when a page's last departure was >= 23:45 ("reached end of day"), so busy
LRT-14 stops harvested one truncated page. That shipped 1,076 LRT-14 Saturday departures instead of
1,534, and 7,552 L3-57 weekday departures instead of 12,427.

Correct termination rule (implemented in fetch3.py):
- group each page by (direction, headsign);
- groups that returned >= timesCount are capped, not finished;
- resume atTime at the EARLIEST last-time among the capped groups (not the page's last row);
- dedupe by (tripId, stopId, direction);
- stop only when a page adds nothing new, or no group hit the cap.
Never trust a page's last row as the end of service.

Also: atDate = today is refused once the requested atTime is in the past ("atTime: cannot be in the
past for today's date"). Harvest future dates only.

## Steps per run
1. Dates: next weekday, next Friday, next Saturday from today (Cairo). Edit DATES in fetch3.py and
   DAYS in build_dataset.py.
2. Harvest: `cd /workspace/transit && python3 fetch3.py 100` repeatedly until all six d_*.json exist.
   2026-12-19: about 8 minutes, ~600 requests, 429s absorbed by retry-after. Checkpoints to j_<route>_<date>.jsonl.
3. Build: `cd /workspace/transit/build3 && python3 build_dataset.py`
4. Diff: `python3 /workspace/transit/diff.py` — compare against proof/app-data-<last>.json.
   Key = sorted (day, line, stop, direction, time, headsign); also compare layout/stops/lines.
5. Sanity checks before publishing: no duplicate times inside a stop+direction; tripId service-day token
   matches the date (Weekdays/Friday/Saturday); every stop's last departure is near end of service.
6. If no change: stop, report nothing, republish nothing.
7. If changed: bump the hardcoded date strings in /downloads/transit-app/src/App.tsx (~117 "جدول المشغل ·
   محدّث D MMMM YYYY", ~195 "سحبتها يوم ...", ~204 "مسحوبة ...") and `pulled` in build_dataset.py, then:
   python3 make_data_ts.py /downloads/transit-app    (run from build3)
   tools file build --file-id ... --operation-id transit-build-<unique> --path /downloads/transit-app
   check the preview at a 390px viewport (mobile preset) with the cloud browser
   tools file publish --file-id ... --generation <current> --operation-id transit-publish-<unique> \
     --revision-id <from build> --preview-images '[]' \
     --preview-description 'اختار الخط والاتجاه والمحطة، وهتشوف القطر الجاي من جدول المشغل نفسه.'
8. Never change the honesty wording: scheduled timetable, not live tracking.

## Verified 2026-12-19 (generation 4)
- Generation 3 was wrong: LRT-14 was missing 458 Saturday, 731 weekday, 57 Friday departures; L3-57
  weekday was missing 4,875. Layout, stops and lines unchanged, so no station or branch changed.
- Live page at 390px: El Obour dir 0 Saturday interleaves Arts and Culture City and Badr (17:25, 17:35,
  17:45, 17:55, 21 more today); dir 1 runs to 23:41; LRT-14 Saturday totals 1,534.

## Generation 5 (2026-12-19 17:25) — two page-logic fixes in App.tsx
1. The "trains that already passed" footer counted a six-item slice, not the day:
   `earlierToday = departures.filter(m < now).slice(-6)` then printed `.length`, so it always said 6.
   Now it counts every passed departure: El Obour toward Adly Mansour at 17:23 Saturday reads 55
   (was 6), last 17:21; toward Arts and Culture City reads 54, last 17:10.
2. After-midnight trips (00:00-00:30) were treated as early-morning departures, so they counted as
   already passed and never appeared as upcoming. Green Line 3 has 4-5 of them per stop per
   direction (156 weekday, 152 Saturday), so the last trains of the night were invisible. While the
   day is running (now >= 05:00) they now sort after 23:59: El Abassiya dir 1 ends 00:23, El Obour
   dir 1 ends 00:01. Between 00:00 and 05:00 the page keeps its old behaviour.
   Not changed: the day-type rollover at midnight (at 00:30 Saturday the page still uses Saturday's
   timetable rather than Friday night's), which only affects 00:00-05:00.

## Generation 6 (2026-12-19 17:47) — restyle in ogra.app's visual language, one screen
- App.tsx no longer uses the kit Header or Closing. The page is one FileCard holding a single
  .tr-page column: dark ink hero (title, honesty line, next time, headsign), two pill rows
  (line, direction), a station picker button, a 4-row departures card, and a footnote with the
  operator link. The station list moved into a sheet (.tr-sheetwrap) opened by the picker.
- Design tokens live at the top of .tr-page as --tr-* variables. Anything rendered outside
  .tr-page (the sheet is inside it now) will not see them: that caused a transparent sheet once.
- Fit at 390x844: the card is 535px tall, the viewer chrome above it is 264px, so the card ends at
  799px - no scrolling needed to reach the departures. The frame is a fixed 820px tall, so the
  document's own scrollHeight is 1084 regardless of content; that is the viewer shell, not the page.
- WHEN THE TIMETABLE CHANGES, the dates to bump are now: `محدّث ١٩ ديسمبر` in the hero pill and the
  `pulled` field in build_dataset.py. There is no longer a Closing line with a date.

## Generation 7 (2026-12-19 18:01) — the 00:00-05:00 service-day edge
The page used to switch to the new day's timetable at midnight while the previous service day's late
trips (00:00-00:30) were still running, so between midnight and about 00:30 it could show the wrong
day, a stale countdown, or a confident "no trains".

Rule now in App.tsx (CUT = 300 minutes = 05:00):
- outside 00:00-05:00: today's rows only, and a row before 05:00 is tonight's tail (s = m + 1440);
- inside 00:00-05:00: the PREVIOUS service day's rows before 05:00 come first (still running), then
  the current day's rows from 05:00 on; both are shifted by +1440 so one timeline orders them, and
  nowS = mins + 1440. The current day's own 00:0x rows are skipped there - they are tonight's, 24h away.
- the footnote in that window reads "آخر رحلات <prev> وبداية <next>" instead of naming one day;
- when nothing is upcoming the hero says "مفيش قطرات في الجدول دلوقتي · شوف جدول المشغل" rather than
  a confident "the day is over", and the operator link is right below it.
- countdowns of an hour or more are written "X س Y د" (shortLabel) so a 5-hour gap does not read as
  "345 دقيقة".

Verified by simulating the merge against build3/app-data.json at 00:10, 00:20, 03:10, 23:50 and 23:59;
the empty-state hero was measured in the preview (one line, hero 129px, card 520px).
Cannot be checked on the live page by moving the clock: the page reads Cairo time from the device.

## Generation 8 (2026-12-19 20:17) — station directory and map
- Two views in one FileCard: tabs "المواعيد" (unchanged departures screen) and "الخريطة".
- Basemap is a ONE-OFF BAKE, not live tiles: 48 OSM tiles at z12 stitched with PIL into
  src/photos/basemap.png (1881x1353). The viewer blocks external image URLs, so tiles must be baked.
  Rebuild with /workspace/transit/stations: tiles/*.png -> mosaic -> crop (basemap_meta.json has the
  tile_origin and crop_origin needed to project lat/lon to pixels). Attribution "© OpenStreetMap" is on the page.
- Station data: src/stations.ts generated by /workspace/transit/stations/make_stations.py from
  metro12.json (GTFS), monorail_geo.json (OSM via Nominatim), harvest3/stops_*.json (operator),
  directory.json (116 stations after merging by 250 m), service-info.json (hours/headway).
- Sheets are anchored to the TOP of the frame: the frame is 820px tall while the phone shows 844 with
  264px of viewer chrome above it, so anything bottom-anchored lands below the fold.
- Train (ENR) is a list only: no coordinates, and the timetable's points do not decode yet.

## Daily checks
- 2026-12-20 03:50: re-harvested weekday 2026-12-20, Friday 2026-12-25, Saturday 2026-12-26 into harvest4.
  Totals identical to the baked set (LRT-14 1823/1076/1534, L3-57 12427/10101/11145). Diff 0 removed,
  0 added, layout/stops/lines equal. Nothing republished, nobody told - correct per the assignment.

## Daily checks
- 2026-12-20 03:50: weekday 2026-12-20, Fri 2026-12-25, Sat 2026-12-26 -> totals identical, diff 0/0.
  Nothing republished, nobody told.
- 2026-12-21 04:42: the wake landed at 04:35, and the harvest asks from atTime 04:50, so TODAY is no
  longer a safe weekday reference (past atTime is refused). Used the next weekday at least one day out:
  weekday 2026-12-22, Fri 2026-12-25, Sat 2026-12-26. Totals identical (LRT 1823/1076/1534,
  L3-57 12427/10101/11145), diff 0 removed / 0 added, layout/stops/lines equal. Nothing republished.
- Two build fixes this run, both now in build_dataset.py: the layout block had the weekday date
  hardcoded (d_{rid}_2026-12-20.json) and now uses DAYS[0][1]; and the weekday reference must always
  be a future date, never today once the clock is near 04:50.
- 2026-12-22 05:26: weekday 2026-12-23, Fri 2026-12-25, Sat 2026-12-26 -> harvest6. Totals identical
  (LRT-14 1823/1076/1534, L3-57 12427/10101/11145), diff 0 removed / 0 added, layout/stops/lines equal.
  Nothing republished, nobody told. Harvest needed 3 resumed chunks (429s during the first two).

## Generation 9 (2026-12-22 09:00) — date stamp made real
Trigger: Ahmed opened the app, saw "محدّث ١٩ ديسمبر", read it as stale. It was a labelling bug, not a data bug.
- Proof first: fresh full harvest 08:50-08:57 (harvest7, weekday 2026-12-23, Fri 2026-12-25, Sat 2026-12-26).
  Trip-level set (stopId, direction, tripId, headsign, departureTime) identical to the published set:
  0 added, 0 removed, 38,106 keys. L3-57 12,427 / 10,101 / 11,145; LRT-14 1,823 / 1,076 / 1,534.
  Coverage complete: 34/34 and 12/12 stops, first 00:00/00:01, last 23:59. API HTTP 200, both routes IN_SERVICE.
  The API has NO version or last-updated field: only routeStatuses + per-departure isRealtime/isCanceled.
- Two hardcoded stamps found: App.tsx had the pill typed as "محدّث ١٩ ديسمبر", build_dataset.py had
  meta.pulled = "2026-12-19". Both now dynamic:
  * build_dataset.py: pulled = $TRANSIT_PULLED or today in Cairo (UTC+2).
  * App.tsx: arDate(iso) -> "٢٢ ديسمبر"; pill renders "بيانات " + arDate(DATA.meta.pulled).
- gen 9 content delta: meta.pulled 2026-12-19 -> 2026-12-22, meta.dateMap.weekday 2026-12-20 -> 2026-12-23.
  lines/stops/layout/times identical to gen 8.
- GOTCHA that cost one failed build: src/data.ts is NOT raw app-data.json. It is written by
  build<N>/make_data_ts.py, which packs each stop/direction into "minutes:headsignIndex" strings
  (~253 KB vs 1.25 MB). Dumping app-data.json straight into data.ts builds fine but the page then shows
  "This site reported an application error". Always regenerate with make_data_ts.py.
- Verified at 390x844 on the live URL: pill reads "بيانات ٢٢ ديسمبر", fits its capsule on one line,
  layout otherwise unchanged from gen 8.
- Residual, not fixable from here: the viewer chrome under "Instinct" reads "Made for Ahmed • Dec 19"
  (the File's creation date). No File rename action is exposed, so it will keep showing Dec 19.

## Generation 10 (2026-12-22 14:06) — map removed, station list kept, link made public
Instruction from Ahmed (via main): remove the map. Also: link must open for anyone he sends it to.
- Removed: the two-tab bar, the map view, the baked basemap image (src/photos/basemap.png deleted),
  every .tr-map/.tr-pin/.tr-mapfoot/.tr-tabs rule, the basemap import, and the basemap key in stations.ts.
  make_stations.py no longer emits basemap and tolerates a missing basemap_meta.json, so a re-run cannot
  re-add tiles.
- Kept: all 116 directory stations as a plain list, reached from a "المحطات" pill in the hero
  (lime outline on the dark card). The list sheet owns the mode filters (الكل/LRT/GL3/مترو/مونوريل/BRT/قطارات),
  the BRT name list, the train list with search, and the same per-station sheet (lines + next departures
  where we hold a timetable). No coordinates are rendered anywhere.
- Two layout traps hit and fixed: .tr-filters needed flex:0 0 auto (it collapsed to 3px as a flex child),
  and .tr-pill-act needed lime text/border (ink on the dark hero card was invisible).
- Access: ANYONE_WITH_LINK from this generation on (Ahmed asked; public transit data only).
  file.publish reported generation 10; the sharing change then moved the File to generation 11 with the
  same published revision filerevision-01MAET9M1FM2F0W2195VMDP1D0.
- Verified at 390x844: departures screen with the المحطات pill, directory sheet "116 محطة" + filters,
  station sheet with LRT times, zero mentions of the map or tabs in the rendered text.
- Verified anonymous: a browser with no cookies opened the plain link and rendered the app, no sign-in.

## Standing constraints (user instruction via main, 2026-12-22) - transit File only
Applies to every future republish of file-01MA71744JK5HKSDQR7NGQ3WVJ and nothing else:
- The app stays departures-only; the station directory lives behind the المحطات pill.
- Never reintroduce the map, tab bar, basemap image or tiles, even if the data would support them.
- Keep the File audience at ANYONE_WITH_LINK. Re-check access after every publish: file.publish
  reports access PRIVATE, so publishing alone can silently close the link.
- Pill reads بيانات <pull date>, generated from the harvest date.
- src/data.ts always via make_data_ts.py.
Also recorded in the daily wake prompt (wakeschedule-01MA71KWDA80GY5BNEMP28BYA5).
- 2026-12-23 04:45: the wake fired 03:30 but landed 04:37, past the safe point again, so the weekday
  reference was 2026-12-24 (Thu), Fri 2026-12-25, Sat 2026-12-26 -> harvest8. Totals identical
  (L3-57 12427/10101/11145, LRT-14 1823/1076/1534); lines/stops/layout/times all equal to the published
  data; only meta differs (pulled 22->23 Dec, weekday ref 23->24 Dec). Nothing republished.
- ENVIRONMENT NOTE: /downloads was wiped by a rebuild, so /downloads/transit-app was gone. The project is
  restored with `tools file checkout --file-id file-01MA71744JK5HKSDQR7NGQ3WVJ --path /downloads/transit-app`
  (returns the published revision, gen 11 / filerevision-01MAET9M1FM2F0W2195VMDP1D0). Do that first after
  any rebuild; /workspace/transit survives and still has every harvest and build.
- Also remember: build_dataset.py DAYS and fetch3.py DATES both hardcode the query dates. Update BOTH
  before a daily run.

## Generation 12 (2026-12-23 04:47) — checked stamp, data date kept in the footer
User instruction via main: refresh the stamp on every daily check, but label it as a check, not as data.
- meta now has two dates: pulled (the date the timetable content was last pulled, carried forward on a
  no-change check) and checked (the date of the latest full check, moves every run).
- Pill: "اتفحص <checked>". Footer second line: "بيانات <pulled> · حالة الخدمة على موقع المشغل".
- build_dataset.py: _today() helper; TRANSIT_PULLED / TRANSIT_CHECKED env override either date.
- This run: timetable unchanged, so TRANSIT_PULLED=2026-12-22 TRANSIT_CHECKED=2026-12-23 -> gen 12.
- Standing change: the daily run now publishes EVERY day to move the checked stamp, even with no
  timetable change. Recorded in the wake prompt.
- Access survived the publish at ANYONE_WITH_LINK; anonymous no-cookie open confirmed gen 12 renders.
- 2026-12-24 06:13: wake landed 06:04 (past 04:50), weekday ref 2026-12-27 (Sun), Fri 25, Sat 26 -> harvest9.
  Totals identical (L3-57 12427/10101/11145, LRT-14 1823/1076/1534); lines/stops/layout/times equal to the
  published data. Stamp refresh only: pulled carried at 2026-12-22, checked 2026-12-24 -> generation 13.
  /downloads was wiped again; checkout restored gen 12 first, as the runbook says. Access kept ANYONE_WITH_LINK;
  anonymous no-cookie open confirmed gen 13 renders.
- 2026-12-25 04:29: wake landed 04:20, still inside the 04:50 window, so Friday was harvested from TODAY
  (2026-12-25) instead of a far-future Friday - avoids baking a possible New Year's Day service from 2027-01-01.
  Weekday 2026-12-27, Saturday 2026-12-26. Totals identical (L3-57 12427/10101/11145, LRT-14 1823/1076/1534).
  Stamp refresh only: pulled 2026-12-22, checked 2026-12-25 -> generation 14. Access kept ANYONE_WITH_LINK,
  anonymous no-cookie open confirmed. Project survived the night (no wipe).
  NOTE: when the wake lands before ~04:45, harvest the real Friday/Saturday from today/tomorrow rather than
  sampling a holiday week; run the Friday pass first while the window is open.
- 2026-12-26 05:12: wake landed 05:07 (past 04:50). Tried Fri 2027-01-01 / Sat 2027-01-02 first: LRT-14 came
  back deps=0 with no error. Probed directly: 2026-12-30 and 2026-12-31 return 102 departures at one stop,
  2027-01-01 returns HTTP 422. THE FEED'S VALIDITY ENDS 2026-12-31.
  So: weekday 2026-12-27 harvested fresh; Friday/Saturday kept at 2026-12-25 / 2026-12-26 (the last valid
  samples) by copying those d_ files from harvest10. Totals identical. Stamp refresh only:
  pulled 2026-12-22, checked 2026-12-26 -> generation 15. Access kept ANYONE_WITH_LINK, anonymous open confirmed.
- fetch3.py FIXED: a stop that returns an API error (422/429-exhausted) now aborts the run with a loud
  ERROR instead of writing a d_ file with zero departures. Before this, a 2027 date silently produced an
  empty day that would have shipped as "no departures".
- NEXT RISK: from 2027-01-01 there is no future date the API will serve, so the daily check cannot verify
  anything. Keep the December data, never publish an empty day, and tell main the feed has expired.

## OGRA restyle preview (2026-12-26, separate File — live File untouched)
- Preview File: file-01MART9SCYBDV8VZJG296CC116 -> https://files.instinct.com/8j25hz1ssgwj-ogra
  generation 3, revision filerevision-01MARTJ7CGFJDZ0JDRAAYA32RS, access ANYONE_WITH_LINK.
- Source project: /downloads/transit-ogra (checkout of the live revision + OGRA overlay appended to src/style.css in seven passes).
- Build op id pattern: ogra-build-N ; publish op id: ogra-publish-N ; then re-set sharing to ANYONE_WITH_LINK.
- OGRA tokens: page #F1F0EA, card #FBFAF6, ink #0E1013, lime #D6FB4F, muted #5F625B; radii 14/18/999;
  fonts IBM Plex Sans Arabic + Space Grotesk embedded as local woff2; signature = 2px ink border + 6px 6px 0 offset shadow.
- Fixed after looking at screenshots: .tr-badge had no padding/radius inside the sheet (dark blob);
  directory filter chips wrapped to a second row -> now one scroll row, nowrap + overflow-x auto, padding-inline 14px.
- Station detail "مفيش قطرات في الجدول دلوقتي" for مدينة الفنون والثقافة is existing data behaviour (same on live gen 15), not a restyle bug.
- Do not publish this File onto the live transit File until Ahmed approves the swap.

## Line map (2026-12-26) - shipped to live gen 16 and OGRA preview gen 5
- Reference the user sent: https://www.mobilitycairo.com/en/node/83#tabs-toggle-1 , "Line map" tab.
  What it actually is: a vertical ordered stop list. Header row = origin station on one side, a
  "Change direction" swap button in the middle, the other terminus on the other side; then one list item
  per stop with a dot on a continuous spine, Arabic + English name, interchange badges (LRT / M2) and the
  stop's PRM sub-stops underneath. It scrolls like a list. It is NOT a geographic map and nothing is to scale.
- What was built (mirrors that, adds the operator page's missing piece - the next departure per stop):
  full-width row under the station picker "خريطة الخط | N محطة · دوس تنقّل | <" opening a top-anchored sheet
  titled "خريطة الخط · <line>". Inside: header row (opposite terminus, lime inked swap button, current-direction
  terminus), then .tr-sheet-list.tr-maplist holding one .tr-mapstop button per stop - dot on the spine at the
  inline-start edge (right in RTL), Arabic name, interchange badge from badgesFor(), next departure from
  nextAt(line, stop, dir) - branch stops under a "فرع" label with a dashed spine, then a footer hint.
  Tapping a stop sets it as the station and closes the sheet; the swap button flips direction;
  a useEffect on mapOpen centres the list on the current station.
- Same src/App.tsx in both projects (kept byte-identical by diff after every edit); shared map CSS appended to
  both style.css; the OGRA project gets one extra pass for its own look (lime current row, inked swap button,
  Space Grotesk times). No map, no tiles, no tab bar added - the departures-only rule still holds.
- Published this run:
  live File file-01MA71744JK5HKSDQR7NGQ3WVJ -> generation 16, revision filerevision-01MARWA3S8Y87EJB0Z7ARWGNFM,
  op transit-publish-linemap-1, access ANYONE_WITH_LINK.
  OGRA File file-01MART9SCYBDV8VZJG296CC116 -> generation 5, revision filerevision-01MARW947WWJZ6E2T5982CYAKC,
  op ogra-publish-linemap-1, access ANYONE_WITH_LINK.
- GOTCHA: file.publish wants the CURRENT generation. Publishing the OGRA File with generation 3 failed with
  "file changed; reload its current version before retrying" because it was already at 4. Always run
  `tools file read --file-id ...` first and use the generation it returns.
- Verified at 390x844 from the published URLs (not the previews): GL3 = 34 stops with the فرع branch and the M2
  badge on جامعة القاهرة; LRT = 12 stops; swap flips the header ends and the per-direction times; tapping العتبة
  on the map closed the sheet and made it the station with its own departures.
- Viewer quirk: the first load right after a publish can show "This file has not loaded. Try reloading it."
  A reload fixes it; it is not a build failure (the revision renders fine on reload).
- Still open with the user: whether to swap the live generation for the OGRA restyle. Nothing was published over
  the File he uses except the line map, which he asked for.

## Line map times: one train, not one stop (2026-12-26, later same day)
- Main pushed back on the first version: per-stop "next departure" times made the column jump backwards
  (each row restarted the count), which reads as a bug. Rule now: the map's times belong to ONE train.
- Implementation in App.tsx: depList(lid, stopId, dir) -> sorted minutes; mapChain(dir) starts at
  nextAt(current station) and walks the displayed sequence, taking at each stop the earliest departure that is
  1..LINK_MAX (15) minutes after the previous one; stops with no match stay blank and the walk stops.
- The map also had to read in the direction of travel: mapSeq = dir === '0' ? mainStops : [...mainStops].reverse().
  LAYOUT.branch[dir] is already stored per direction (reversed for dir 1), so the branch section was fine.
  Without the reversal the column cannot advance, because both directions showed the same station order.
- Blanks are deliberate: branch stops, the stop the train terminates at (the feed has no onward departure for a
  train that ends there), and stops behind the current station. The footer says so in one line.
- Verified by reading the rendered DOM on the published pages at 390x844 (.tr-mapstop .tr-mapt), not by eye:
  LRT 12 rows / 9 filled, GL3 34 rows / 28 filled, both monotonic; a node simulation of the same algorithm
  covered dir 0 and dir 1 on both lines and found no out-of-order row.
- Published: live File generation 17 (revision filerevision-01MARWRJDE6VBPV4ZX4PCV4YBV), OGRA File generation 6
  (revision filerevision-01MARWRMDY3KA31RBVZ4KDF6H8). Both ANYONE_WITH_LINK. Data + check stamp untouched.
- If a filled destination terminus is ever wanted, it needs the operator's trip itineraries (still undecodable).

## 2026-12-26 (later) — the app leaves the File viewer

The app moved out of the File viewer into this repository. The File at
https://files.instinct.com/0qinv9q0txny was NOT touched: it stays live, at
generation 17, until the user switches over.

What changed, and what it means for the steps above:
- `src/data.ts` is gone. The timetable is `src/timetable.json`, packed by
  `pipeline/make_api_json.py` (the same packing `make_data_ts.py` did, written
  as JSON). `make_data_ts.py` is deleted; the rule "src/data.ts always via
  make_data_ts.py" is replaced by "src/timetable.json always via
  make_api_json.py", which `refresh.py` calls itself.
- The app fetches `api/timetable.json` at startup and falls back to the copy
  baked into the build, so a refresh no longer needs a redeploy to reach a
  phone that has the page open, and an empty API can never blank the page.
- The daily check is `.github/workflows/refresh.yml`, 04:20 Cairo. It runs
  `pipeline/refresh.py`, which picks the sample dates itself, harvests, builds,
  validates (per-line floors plus a 30% drop guard against the previous run)
  and commits only when the timetable actually changed. `pulled` still only
  moves on a real change; `checked` moves every run.
- `fetch3.py` and `build_dataset.py` now take DATES/DAYS and the harvest dir
  from the environment, because the scheduled run passes them in. Their
  hardcoded defaults are unchanged.
- `build_dataset.py` skips a day whose `d_*.json` is missing: `refresh.py`
  carries the last good sample of a day the feed will not serve.
- FEED WINDOW, checked 2026-12-26 12:50: `2027-01-01` and `2027-01-02` now
  return HTTP 200 at one LRT stop. This morning they returned 422. The
  published window moves, so `refresh.py` probes for served dates instead of
  assuming a horizon; the old "the feed ends 2026-12-31" note is out of date.
- Verified offline: `TRANSIT_OFFLINE_HARVEST=pipeline/sample-harvest
  python3 pipeline/refresh.py` rebuilds the exact published dataset (L3-57
  12427/10101/11145, LRT-14 1823/1076/1534), reports "unchanged", keeps
  `pulled` at 2026-12-22 and moves `checked`.

## 2026-12-26 (evening) — the feed went quiet with a 200

The operator changed how it refuses dates it does not publish. Until today a
date past the window returned HTTP 422; from today the same date returns
**HTTP 200 with an empty departures list**. Checked directly at 18:14 Cairo:
2026-12-27 and 2026-12-31 return 60 departures at the first LRT stop, while
2027-01-01, 2027-01-02, 2027-01-03 and 2027-01-08 all return 200 with 0.

That silently broke `refresh.py`'s `served()`, which tested the status code
only: it would have called every 2027 date "served", harvested nothing, tripped
the FLOORS guard and failed red on the first scheduled run.

Now:
- `served()` counts a date as published only when the 200 carries departures.
  It also honours `Retry-After` on 429 and tries six times, because the probe
  can burst when it walks 21 days ahead.
- If nothing at all can be sampled, `refresh.py` prints a `::warning::`, leaves
  the timetable untouched and exits 0. A quiet feed is not a failure; a red run
  every morning would only repeat itself.
- A Friday or Saturday the feed will not serve is carried from the last good
  timetable, decoded back out of the packed file and re-encoded with this run's
  heads, so the carried day stays consistent with the rest.
- `unchanged` now compares decoded departures rather than packed strings: a new
  headsign renumbers the packed form without changing a single departure, and
  that must not move the "بيانات" date.
- `TRANSIT_TODAY` overrides "today" for testing the date logic. The workflow
  never sets it.

Verified on 2026-12-26:
- simulated 2027-01-02: nothing served, warning printed, exit 0, timetable
  byte-identical;
- weekday served with Friday and Saturday quiet (what the 04:20 run does):
  exit 0, carried days intact, totals 12427/10101/11145 and 1823/1076/1534,
  result byte-identical, so nothing is committed for no reason;
- offline rebuild from sample-harvest: unchanged, as before.

Two things the first real run of the workflow taught us (both fixed):
- The workflow starts from a clean checkout, so `pipeline/work/harvest` is
  empty. `fetch3.py` needs `stops_<route>.json` and `build_dataset.py` needs
  `routes.json` before they can do anything; the run now seeds those three
  files out of `pipeline/sample-harvest` first. The network map is committed
  with the source, and only departures are ever re-fetched.
- Both workflows used the concurrency group `pages`, and `deploy.yml` cancels
  in-progress runs in its group. A push that fired both killed the harvest
  mid-flight. The refresh workflow now has its own group, `refresh`.

Run of 2026-12-26 18:18 Cairo (push-triggered, the first green one):
https://github.com/Ahmed1Mohsen/cairo-transit/actions/runs/51974146912
harvested weekday 2026-12-27 in 157 s (L3-57, 168 requests, 15 of them 429s
that the retry absorbed; LRT-14 1823 departures in 13 s), carried Friday and
Saturday, found the timetable unchanged, committed nothing and skipped the
deploy. Totals 12427/10101/11145 and 1823/1076/1534, as published.

Still unproven until the data actually changes: the commit-and-deploy half of
the workflow, which runs only when `src/timetable.json` really differs. That
fires on the first run after the checked date moves.

## 2026-12-26 (evening) — TIMETABLE_HISTORY.md

Every check now appends one line to TIMETABLE_HISTORY.md at the repo root:
checked date, data date (pulled), the first 8 characters of a sha256 over the
timetable payload (times, layout, stops, lines, headsigns; check dates left
out), the departure totals per day type for LRT and GL3, and what changed
against the previous line (per-line count deltas, stops and headsigns added or
removed). Quiet days get a line too, reading "no date sampled", which is the
point: the record has to show the operator going quiet.

The refresh workflow commits that file on every run, but only deploys when
`src/timetable.json` itself changed, and the bot commit carries `[skip ci]`, so
a history-only commit never fires `deploy.yml` or touches Pages. `deploy.yml`
also ignores `*.md` and `docs/**` for the same reason.

Verified 2026-12-26 18:31 Cairo, run
https://github.com/Ahmed1Mohsen/cairo-transit/actions/runs/51975822328 :
the timetable was unchanged, the run still committed
"timetable: check 2026-12-26 [skip ci]" (992b16a), the deploy steps were
skipped, and no Deploy site run was created for that commit.
