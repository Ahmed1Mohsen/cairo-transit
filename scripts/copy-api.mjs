// The timetable the app fetches at runtime is the same file it falls back to
// when baked. Copy it into dist/api/ so the built site serves it as JSON.
import { mkdir, copyFile, stat } from 'node:fs/promises';

await mkdir('dist/api', { recursive: true });
await copyFile('src/timetable.json', 'dist/api/timetable.json');
const { size } = await stat('dist/api/timetable.json');
console.log(`dist/api/timetable.json ${size} bytes`);
