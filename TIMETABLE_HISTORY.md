# Timetable history

One line per scheduled check of the operator's feed, oldest first, appended by
`pipeline/refresh.py` and committed by `.github/workflows/refresh.yml`.

- **checked**: the date the check ran.
- **data date**: the date the timetable content was last pulled (`meta.pulled`).
- **hash**: sha256 of the timetable payload (times, layout, stops, lines,
  headsigns) with the check dates stripped, so it changes only when the
  timetable itself does.
- **LRT / GL3**: departures in the weekday / Friday / Saturday sample, in that
  order.
- **what changed**: compared with the previous line.

| checked | data date | hash | LRT wd/fri/sat | GL3 wd/fri/sat | what changed |
| --- | --- | --- | --- | --- | --- |
| 2026-12-26 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | baseline (the timetable as published before this record existed) |
| 2026-12-26 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2026-12-27 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2026-12-27 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2026-12-28 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2026-12-29 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2026-12-30 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2026-12-31 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | no date sampled |
| 2027-01-01 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
| 2027-01-02 | 2026-12-22 | `806a7137` | 1823/1076/1534 | 12427/10101/11145 | unchanged |
