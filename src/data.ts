/* The timetable, and how it is loaded.

   src/timetable.json is the canonical copy in the repo (packed by
   pipeline/make_api_json.py). The same file is served at api/timetable.json,
   and the app fetches that at startup so a refresh reaches phones without a
   rebuild. If the fetch fails the baked copy is used, so the page always
   renders. */
import baked from './timetable.json';

export const DATA = baked as any;

const API_URL = new URL('api/timetable.json', document.baseURI).toString();

export async function loadTimetable(): Promise<'api' | 'baked'> {
    try {
        const res = await fetch(API_URL, { cache: 'no-cache' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const fresh = await res.json();
        if (!fresh || !fresh.times || !fresh.meta || !fresh.layout) throw new Error('bad payload');
        for (const k of Object.keys(fresh)) DATA[k] = fresh[k];
        return 'api';
    } catch (err) {
        console.warn('timetable: using the baked copy', err);
        return 'baked';
    }
}
