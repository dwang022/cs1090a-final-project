import { loadLab } from '#lib/data.ts';
import type { LayoutLoad } from './$types';

// Every page is a static shell that loads the exported data in the browser
export const prerender = true;
export const ssr = false;

export const load: LayoutLoad = async ({ fetch }) => ({ lab: await loadLab(fetch) });
