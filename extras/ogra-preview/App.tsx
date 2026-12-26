import React, { useEffect, useMemo, useState } from 'react';
import { FileCard, TextLink } from '@instinct/files';
import { DATA } from './data';
import { DIRECTORY } from './stations';

type DayKey = 'weekday' | 'friday' | 'saturday';

const LINES_RAW = DATA.lines as unknown as Array<{
    id: string; code: string; nameEn: string; nameAr: string; color: string;
    directions: Record<string, string>;
}>;
const LINES = [...LINES_RAW].sort((a, b) => (a.id === 'LRT-14' ? -1 : b.id === 'LRT-14' ? 1 : 0));
const STOPS = DATA.stops as unknown as Record<string, { en: string; ar: string }>;
const LAYOUT = DATA.layout as unknown as Record<string, { main: string[]; branch: Record<string, string[]> }>;
const TIMES = DATA.times as unknown as Record<DayKey, Record<string, Record<string, Record<string, string>>>>;
const HEADS = DATA.heads as unknown as Record<string, string[]>;

type Service = {
    times?: string | null; hours?: string | null; headway?: string | null;
    last_from?: string[][]; trip_minutes?: number; trips_per_day?: number;
    source?: string; note?: string; branch_note?: string;
    stations?: number; phases?: number; fare_egp?: number;
};
type Station = {
    id: string; ar: string; en: string; lat: number; lon: number; x: number; y: number;
    lines: string[]; modes: string[]; stopIds: Record<string, string>; approx: boolean;
};
const DIR = DIRECTORY as unknown as {
    stations: Station[];
    service: Record<string, Service>;
    brt: { stations: Array<{ en: string; ar: string; open: boolean }>; total: number; open_count: number };
    train: { as_of: string; trains: number; stations: Array<{ id: string; name: string; calls: number }> };
};

type Dep = { m: number; t: string; h: string };

function parseDay(raw: string | undefined, lineId: string): Dep[] {
    if (!raw) return [];
    const hs = HEADS[lineId] ?? [];
    return raw.split(',').map((pair) => {
        const [m, h] = pair.split(':');
        const mins = Number(m);
        return { m: mins, t: `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}`, h: hs[Number(h)] ?? '' };
    });
}

const AR_MONTHS = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
function arDate(iso: string) {
    const [, m, d] = iso.split('-').map(Number);
    const day = String(d).replace(/\d/g, (c) => '٠١٢٣٤٥٦٧٨٩'[Number(c)]);
    return `${day} ${AR_MONTHS[m - 1]}`;
}

const DAY_LABEL: Record<DayKey, string> = { weekday: 'أيام الأسبوع', friday: 'الجمعة', saturday: 'السبت' };
const DIR_LABEL: Record<string, Record<string, string>> = {
    'LRT-14': { '0': 'مدينة الفنون والثقافة', '1': 'عدلي منصور' },
    'L3-57': { '0': 'روض الفرج', '1': 'عدلي منصور' },
};
const DIR_SHORT: Record<string, Record<string, string>> = {
    'LRT-14': { '0': 'مدينة الفنون', '1': 'عدلي منصور' },
    'L3-57': { '0': 'روض الفرج', '1': 'عدلي منصور' },
};

const MODE_LABEL: Record<string, string> = {
    lrt: 'LRT', gl3: 'الخط الأخضر ٣', metro: 'مترو', monorail: 'مونوريل',
    brt: 'BRT', train: 'قطارات',
};
const LINE_LABEL: Record<string, string> = {
    'LRT-14': 'LRT', 'L3-57': 'GL3', M1: 'M1', M2: 'M2', EON: 'مونوريل شرق النيل',
};

const CUT = 300;

function shortLabel(diff: number) {
    if (diff < 60) return `${diff} دقيقة`;
    const h = Math.floor(diff / 60);
    const m = diff % 60;
    return m === 0 ? `${h} س` : `${h} س ${m} د`;
}

function clockOf(s: number) {
    const m = ((s % 1440) + 1440) % 1440;
    return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
}

function afterLabel(diff: number) {
    if (diff <= 1) return 'بعد دقيقة';
    if (diff < 60) return `بعد ${diff} دقيقة`;
    const h = Math.floor(diff / 60);
    const m = diff % 60;
    return m === 0 ? `بعد ${h} س` : `بعد ${h} س ${m} د`;
}

function cairoNow() {
    const parts = new Intl.DateTimeFormat('en-GB', {
        timeZone: 'Africa/Cairo', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false,
    }).formatToParts(new Date());
    const get = (t: string) => parts.find((p) => p.type === t)?.value ?? '';
    const wd = get('weekday');
    const order = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    const prevWd = order[(order.indexOf(wd) + 6) % 7];
    const asDay = (w: string): DayKey => (w === 'Fri' ? 'friday' : w === 'Sat' ? 'saturday' : 'weekday');
    const mins = Number(get('hour')) * 60 + Number(get('minute'));
    return { day: asDay(wd), prevDay: asDay(prevWd), mins, clock: `${get('hour')}:${get('minute')}` };
}

export function App() {
    const [filter, setFilter] = useState('all');
    const [sel, setSel] = useState<Station | null>(null);
    const [listOpen, setListOpen] = useState(false);
    const [mapOpen, setMapOpen] = useState(false);
    const [q, setQ] = useState('');

    const [lineId, setLineId] = useState(LINES[0].id);
    const [dir, setDir] = useState('0');
    const [stationId, setStationId] = useState<string | null>(null);
    const [sheet, setSheet] = useState(false);
    const [now, setNow] = useState(cairoNow);

    useEffect(() => {
        const id = window.setInterval(() => setNow(cairoNow()), 30000);
        return () => window.clearInterval(id);
    }, []);

    // open the line map on the station you are already looking at, not on the top of the line
    useEffect(() => {
        if (!mapOpen) return;
        const list = document.querySelector('.tr-maplist') as HTMLElement | null;
        const cur = list ? (list.querySelector('.tr-mapstop.is-cur') as HTMLElement | null) : null;
        if (!list || !cur) return;
        const lr = list.getBoundingClientRect();
        const cr = cur.getBoundingClientRect();
        list.scrollTop += (cr.top - lr.top) - (lr.height - cr.height) / 2;
    }, [mapOpen]);

    const line = LINES.find((l) => l.id === lineId) ?? LINES[0];
    const layout = LAYOUT[line.id];
    const mainStops = layout.main;
    const branchStops = layout.branch[dir] ?? [];
    const station = stationId ?? mainStops[0];
    // the map reads in the direction of travel, so the top of the list is where the train starts
    const mapSeq = dir === '0' ? mainStops : [...mainStops].reverse();

    const todayDeps = useMemo(
        () => parseDay(TIMES[now.day][line.id]?.[station]?.[dir], line.id),
        [now.day, line.id, station, dir],
    );
    const prevDeps = useMemo(
        () => parseDay(TIMES[now.prevDay][line.id]?.[station]?.[dir], line.id),
        [now.prevDay, line.id, station, dir],
    );

    const smallHours = now.mins < CUT;
    const nowS = smallHours ? now.mins + 1440 : now.mins;
    const timed = useMemo(() => {
        const out: Array<Dep & { s: number }> = [];
        if (smallHours) {
            for (const d of prevDeps) if (d.m < CUT) out.push({ ...d, s: d.m + 1440 });
            for (const d of todayDeps) if (d.m >= CUT) out.push({ ...d, s: d.m + 1440 });
        } else {
            for (const d of todayDeps) out.push({ ...d, s: d.m < CUT ? d.m + 1440 : d.m });
        }
        return out.sort((a, b) => a.s - b.s);
    }, [smallHours, prevDeps, todayDeps]);

    const upcoming = timed.filter((d) => d.s >= nowS);
    const earlierToday = timed.filter((d) => d.s < nowS);
    const next = upcoming[0] ?? null;
    const following = upcoming.slice(1, 5);
    const more = Math.max(0, upcoming.length - 5);

    // next departure at any station of a line, for the station sheet
    const nextAt = (lid: string, stopId: string, d: string) => {
        const deps = parseDay(TIMES[now.day][lid]?.[stopId]?.[d], lid);
        const prev = parseDay(TIMES[now.prevDay][lid]?.[stopId]?.[d], lid);
        const out: Array<Dep & { s: number }> = [];
        if (smallHours) {
            for (const x of prev) if (x.m < CUT) out.push({ ...x, s: x.m + 1440 });
            for (const x of deps) if (x.m >= CUT) out.push({ ...x, s: x.m + 1440 });
        } else {
            for (const x of deps) out.push({ ...x, s: x.m < CUT ? x.m + 1440 : x.m });
        }
        out.sort((a, b) => a.s - b.s);
        return out.find((x) => x.s >= nowS) ?? null;
    };

    // every departure of one stop in one direction, as minutes since midnight
    const depList = (lid: string, stopId: string, d: string) => {
        const deps = parseDay(TIMES[now.day][lid]?.[stopId]?.[d], lid);
        const prev = parseDay(TIMES[now.prevDay][lid]?.[stopId]?.[d], lid);
        const out: number[] = [];
        if (smallHours) {
            for (const x of prev) if (x.m < CUT) out.push(x.m + 1440);
            for (const x of deps) if (x.m >= CUT) out.push(x.m + 1440);
        } else {
            for (const x of deps) out.push(x.m < CUT ? x.m + 1440 : x.m);
        }
        return out.sort((a, b) => a - b);
    };

    // one train, not one stop at a time: start at the next departure from this station and follow
    // that same train down the line, taking each following stop's departure that fits the run time.
    // Stops the train cannot reach (behind it, on a branch, a short run) stay blank.
    const LINK_MAX = 15;
    const mapChain = (d: string) => {
        const out: Record<string, string> = {};
        const seq = [...mapSeq];
        const start = seq.indexOf(station);
        const first = nextAt(line.id, station, d);
        if (start < 0 || !first) return out;
        let t = first.s;
        out[station] = clockOf(t);
        for (let i = start + 1; i < seq.length; i++) {
            const hit = depList(line.id, seq[i], d).find((v) => v - t >= 1 && v - t <= LINK_MAX);
            if (hit === undefined) break;
            t = hit;
            out[seq[i]] = clockOf(t);
        }
        return out;
    };
    const mapTimes = mapChain(dir);

    const pickLine = (id: string) => {
        setLineId(id);
        setDir('0');
        setStationId(null);
        setSheet(false);
    };
    const pickDir = (d: string) => {
        setDir(d);
        setStationId(null);
    };
    const pickStation = (id: string) => {
        setStationId(id);
        setSheet(false);
    };

    const stationRow = (id: string, index: number, inBranch: boolean) => {
        const s = STOPS[id];
        const active = id === station;
        return <button
            key={id}
            type="button"
            className={`tr-opt${active ? ' is-on' : ''}${inBranch ? ' is-branch' : ''}`}
            aria-pressed={active}
            onClick={() => pickStation(id)}
        >
            <span className="tr-opt-num">{inBranch ? '·' : index + 1}</span>
            <span className="tr-opt-ar">{s.ar}</span>
            <span className="tr-opt-en">{s.en}</span>
        </button>;
    };

    // the line map: every stop of this line in order, tap one to make it the station
    const mapStop = (id: string, i: number, inBranch: boolean) => {
        const s = STOPS[id];
        const isCur = id === station;
        const nx = mapTimes[id] ?? '';
        const badges = badgesFor(id);
        return <button
            key={`${inBranch ? 'b' : 'm'}-${id}`}
            type="button"
            className={`tr-mapstop${isCur ? ' is-cur' : ''}${inBranch ? ' is-branch' : ''}${badges.length ? ' is-x' : ''}`}
            aria-pressed={isCur}
            onClick={() => { setStationId(id); setMapOpen(false); }}
        >
            <span className="tr-mapdot" aria-hidden="true" />
            <span className="tr-mapname">
                <span className="tr-maptr">{s.ar}</span>
                {badges.length > 0 && <span className="tr-mapx">{badges.join(' · ')}</span>}
            </span>
            <span className="tr-mapt">{nx}</span>
        </button>;
    };

    const listed = DIR.stations.filter((s) => filter === 'all' || s.modes.includes(filter));
    const FILTERS = ['all', 'lrt', 'gl3', 'metro', 'monorail', 'brt', 'train'];

    // one directory station per stop id, so the line map can show where you can change lines
    const stopStation: Record<string, Station> = {};
    for (const s of DIR.stations) for (const sid of Object.values(s.stopIds)) if (!stopStation[sid]) stopStation[sid] = s;
    const badgesFor = (stopId: string) => {
        const s = stopStation[stopId];
        if (!s) return [];
        return s.lines.filter((l) => l !== line.id).map((l) => LINE_LABEL[l] ?? l);
    };

    const SERVICE_KEY: Record<string, string[]> = {
        lrt: ['LRT-14'], gl3: ['L3-57'], metro: ['metro-1', 'metro-2'],
        monorail: ['monorail-east-nile'], brt: ['brt'], train: ['train'],
    };
    const serviceLine = (s: Station) => {
        const parts: string[] = [];
        for (const m of s.modes) {
            const keys = m === 'metro'
                ? (s.lines.includes('M1') ? ['metro-1'] : []).concat(s.lines.includes('M2') ? ['metro-2'] : [])
                : (SERVICE_KEY[m] ?? []);
            for (const k of keys) {
                const info = DIR.service[k];
                if (!info) continue;
                const name = m === 'metro' ? (k === 'metro-1' ? 'مترو ١' : 'مترو ٢') : MODE_LABEL[m];
                if (info.hours) parts.push(`${name}: ${info.hours}${info.headway ? ` · كل ${info.headway}` : ''}`);
                else if (!info.times) parts.push(`${name}: معندناش مواعيد لكل محطة`);
            }
        }
        return parts;
    };

    const sheetBody = (s: Station) => {
        const withTimes = s.lines.filter((l) => (l === 'LRT-14' || l === 'L3-57') && s.stopIds[l]);
        const rows = withTimes.flatMap((l) => ['0', '1'].map((d) => {
            const nx = nextAt(l, s.stopIds[l], d);
            return { l, d, nx };
        }));
        return <>
            <div className="tr-sheet-top">
                <span className="tr-sheet-title">{s.ar || s.en} <i>{s.en}</i></span>
                <button type="button" className="tr-sheet-x" onClick={() => setSel(null)}>اقفل</button>
            </div>
            <div className="tr-sheet-list">
                <div className="tr-badges">
                    {s.lines.map((l) => <span key={l} className="tr-badge">{LINE_LABEL[l] ?? l}</span>)}
                </div>
                {rows.length > 0 && <>
                    <div className="tr-sheet-sub">الجاي من المحطة دي</div>
                    {rows.map(({ l, d, nx }) => <div key={l + d} className="tr-srow">
                        <span className="tr-srow-l">{LINE_LABEL[l]} · {DIR_SHORT[l][d]}</span>
                        <span className="tr-srow-t">{nx ? nx.t : '—'}</span>
                        <span className="tr-srow-h">{nx ? nx.h : 'خلص النهاردة'}</span>
                    </div>)}
                </>}
                {serviceLine(s).map((t) => <div key={t} className="tr-snote">{t}</div>)}
                {rows.length === 0 && serviceLine(s).length === 0 &&
                    <div className="tr-snote">مفيش مواعيد لكل محطة على الخط ده عندنا، شوف جدول المشغل.</div>}
            </div>
        </>;
    };

    const brtRows = <>
        <div className="tr-snote">معندناش إحداثيات محطات الـ BRT، فدي قايمة أسماء بس.</div>
        {DIR.brt.stations.map((b) => <div key={b.en} className="tr-srow">
            <span className="tr-srow-l">{b.ar}</span>
            <span className="tr-srow-h">{b.en}</span>
            <span className="tr-srow-t">{b.open ? '' : 'لسه'}</span>
        </div>)}
    </>;

    const trainRows = <>
        <div className="tr-snote">محطات السكة الحديد اللي ليها قطرات في {DIR.train.as_of}. معندناش مواعيد لكل محطة لحد ما الجدول يتفك.</div>
        <input className="tr-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="دوّر على محطة" />
        {DIR.train.stations.filter((s) => q.trim() === '' || s.name.toLowerCase().includes(q.trim().toLowerCase()))
            .slice(0, 60)
            .map((s) => <div key={s.id} className="tr-srow">
                <span className="tr-srow-l">{s.name}</span>
                <span className="tr-srow-h">{s.calls} قطر</span>
            </div>)}
    </>;

    return <FileCard dir="rtl" lang="ar">
        <div className="tr-page">
            <div className="tr-hero">
                <div className="tr-hero-top">
                    <span className="tr-hero-title">مواعيد القطار والمترو</span>
                    <span className="tr-hero-acts">
                        <button type="button" className="tr-pill tr-pill-act" onClick={() => setListOpen(true)} aria-haspopup="dialog">المحطات</button>
                        <span className="tr-pill">اتفحص {arDate(DATA.meta.checked)}</span>
                    </span>
                </div>
                <div className="tr-hero-sub">جدول المشغل، مش تتبع لحظي</div>
                <div className="tr-hero-main">
                    {next
                        ? <>
                            <span className="tr-hero-time">{next.t}</span>
                            <span className="tr-hero-in">{afterLabel(next.s - nowS)}</span>
                        </>
                        : <span className="tr-hero-in">مفيش قطرات في الجدول دلوقتي · شوف جدول المشغل</span>}
                    <span className="tr-hero-dir">{DIR_SHORT[line.id][dir]}</span>
                </div>
                {next && <div className="tr-hero-head">{next.h}</div>}
            </div>

            <div className="tr-seg">
                <span className="tr-seg-label">الخط</span>
                <div className="tr-pills">
                    {LINES.map((l) => <button
                        key={l.id}
                        type="button"
                        className={`tr-pill-btn${l.id === lineId ? ' is-on' : ''}`}
                        aria-pressed={l.id === lineId}
                        onClick={() => pickLine(l.id)}
                    >{l.nameAr} <i>{l.code}</i></button>)}
                </div>
            </div>

            <div className="tr-seg">
                <span className="tr-seg-label">الاتجاه</span>
                <div className="tr-pills">
                    {Object.keys(DIR_LABEL[line.id]).map((d) => <button
                        key={d}
                        type="button"
                        className={`tr-pill-btn${d === dir ? ' is-on' : ''}`}
                        aria-pressed={d === dir}
                        onClick={() => pickDir(d)}
                    >{DIR_LABEL[line.id][d]}</button>)}
                </div>
            </div>

            <button type="button" className="tr-pick" onClick={() => setSheet(true)} aria-haspopup="dialog">
                <span className="tr-pick-k">المحطة</span>
                <span className="tr-pick-v">{STOPS[station].ar} <i>{STOPS[station].en}</i></span>
                <span className="tr-pick-x">تغيير</span>
            </button>

            <button type="button" className="tr-mapopen" onClick={() => setMapOpen(true)} aria-haspopup="dialog">
                <span className="tr-mapopen-k">خريطة الخط</span>
                <span className="tr-mapopen-n">{mainStops.length + branchStops.length} محطة · دوس تنقّل</span>
                <span className="tr-mapopen-a" aria-hidden="true">‹</span>
            </button>

            {following.length > 0 && <ul className="tr-list">
                {following.map((d, i) => <li key={`${d.t}-${i}`} className="tr-row">
                    <span className="tr-row-t">{d.t}</span>
                    <span className="tr-row-h">{d.h}</span>
                    <span className="tr-row-m">{shortLabel(d.s - nowS)}</span>
                </li>)}
            </ul>}

            <div className="tr-foot">
                <span className="tr-note">
                    {smallHours
                        ? `دلوقتي ${now.clock} · آخر رحلات ${DAY_LABEL[now.prevDay]} وبداية ${DAY_LABEL[now.day]}`
                        : `دلوقتي ${now.clock} · جدول ${DAY_LABEL[now.day]}`}
                    {earlierToday.length > 0 ? ` · فيه ${earlierToday.length} قطر عدّوا قبل كده، آخرهم ${earlierToday[earlierToday.length - 1].t}` : ''}
                    {more > 0 ? ` · و${more} كمان بعد دول` : ''}
                </span>
                <span className="tr-note">
                    بيانات {arDate(DATA.meta.pulled)} · <TextLink href={DATA.meta.sourcePage}>حالة الخدمة على موقع المشغل</TextLink>
                </span>
            </div>

        </div>

        {sheet && <div className="tr-sheetwrap" role="dialog" aria-modal="true" aria-label="اختار المحطة">
            <button type="button" className="tr-scrim" aria-label="اقفل" onClick={() => setSheet(false)} />
            <div className="tr-sheet">
                <div className="tr-sheet-top">
                    <span className="tr-sheet-title">{`${mainStops.length} محطة · ${line.nameAr}`}</span>
                    <button type="button" className="tr-sheet-x" onClick={() => setSheet(false)}>اقفل</button>
                </div>
                <div className="tr-sheet-list">
                    {mainStops.map((id, i) => stationRow(id, i, false))}
                    {branchStops.length > 0 && <>
                        <div className="tr-sheet-sub">فرع</div>
                        {branchStops.map((id, i) => stationRow(id, i, true))}
                    </>}
                </div>
            </div>
        </div>}

        {mapOpen && <div className="tr-sheetwrap" role="dialog" aria-modal="true" aria-label="خريطة الخط">
            <button type="button" className="tr-scrim" aria-label="اقفل" onClick={() => setMapOpen(false)} />
            <div className="tr-sheet">
                <div className="tr-sheet-top">
                    <span className="tr-sheet-title">{`خريطة الخط · ${line.nameAr}`}</span>
                    <button type="button" className="tr-sheet-x" onClick={() => setMapOpen(false)}>اقفل</button>
                </div>
                <div className="tr-maphead">
                    <span className="tr-mapend">{DIR_LABEL[line.id][dir === '0' ? '1' : '0']}</span>
                    <button
                        type="button"
                        className="tr-mapswap"
                        onClick={() => setDir(dir === '0' ? '1' : '0')}
                        aria-label="اعكس الاتجاه"
                    >⇄</button>
                    <span className="tr-mapend tr-mapend-to">{DIR_LABEL[line.id][dir]}</span>
                </div>
                <div className="tr-sheet-list tr-maplist">
                    {mapSeq.map((id, i) => mapStop(id, i, false))}
                    {branchStops.length > 0 && <div className="tr-mapfork">
                        <div className="tr-mapfork-l">فرع</div>
                        {branchStops.map((id, i) => mapStop(id, i, true))}
                    </div>}
                    <div className="tr-mapfoot">دوس على أي محطة تخليها محطتك · المواعيد لقطر واحد من محطتك، واللي من غير وقت القطر مش بيمر بيها</div>
                </div>
            </div>
        </div>}

        {sel && <div className="tr-sheetwrap" role="dialog" aria-modal="true" aria-label="المحطة">
            <button type="button" className="tr-scrim" aria-label="اقفل" onClick={() => setSel(null)} />
            <div className="tr-sheet">{sheetBody(sel)}</div>
        </div>}

        {listOpen &&
            <div className="tr-sheetwrap" role="dialog" aria-modal="true" aria-label="المحطات">
                <button type="button" className="tr-scrim" aria-label="اقفل" onClick={() => setListOpen(false)} />
                <div className="tr-sheet">
                    <div className="tr-sheet-top">
                        <span className="tr-sheet-title">
                            {filter === 'brt' ? `BRT · ${DIR.brt.open_count} من ${DIR.brt.total} في الخدمة`
                                : filter === 'train' ? `قطارات · ${DIR.train.stations.length} محطة`
                                    : `${listed.length} محطة`}
                        </span>
                        <button type="button" className="tr-sheet-x" onClick={() => setListOpen(false)}>اقفل</button>
                    </div>
                    <div className="tr-pills tr-filters">
                        {FILTERS.map((f) => <button
                            key={f}
                            type="button"
                            className={`tr-pill-btn tr-fbtn${filter === f ? ' is-on' : ''}`}
                            aria-pressed={filter === f}
                            onClick={() => { setFilter(f); setQ(''); }}
                        >{f === 'all' ? 'الكل' : MODE_LABEL[f]}</button>)}
                    </div>
                    <div className="tr-sheet-list">
                        {filter === 'brt' ? brtRows : filter === 'train' ? trainRows
                            : listed.map((s) => <button key={s.id} type="button" className="tr-opt" onClick={() => { setListOpen(false); setSel(s); }}>
                                <span className="tr-opt-num">{s.lines.length}</span>
                                <span className="tr-opt-ar">{s.ar || s.en}</span>
                                <span className="tr-opt-en">{s.lines.map((l) => LINE_LABEL[l] ?? l).join(' · ')}</span>
                            </button>)}
                    </div>
                </div>
            </div>}
    </FileCard>;
}
