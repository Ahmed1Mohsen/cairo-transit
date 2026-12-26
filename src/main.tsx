import React from 'react';
import { createRoot } from 'react-dom/client';
import { loadTimetable } from './data';
import './style.css';

/* Load the timetable before App's module scope reads it: App captures
   DATA.times / DATA.layout once at import time. */
async function boot() {
    const source = await loadTimetable();
    document.documentElement.dataset.timetable = source;
    const { App } = await import('./App');
    createRoot(document.getElementById('root')!).render(<App />);
}

boot();
