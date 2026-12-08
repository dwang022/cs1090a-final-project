import { loadLab } from '#lib/data.ts';
import type { LayoutLoad } from './$types';

// Every page is a static shell that loads the exported data in the browser
export const prerender = true;
export const ssr = false;

export const load: LayoutLoad = async ({ fetch, url }) => {
	// Only the season is read from the address, so choosing a player never reloads the data
	const season = Number(url.searchParams.get('s')) || 0;
	const lab = await loadLab(fetch, season).catch(() => loadLab(fetch));
	return { lab };
};
