import { goto, pushState, replaceState } from '$app/navigation';
import { page } from '$app/state';
import { withQuery } from '#lib/data.ts';

/** The screens the layouts are built for. Pages read .current on a MediaQuery made from these. */
export const FITS = '(min-width: 1200px) and (min-height: 560px)';
export const PHONE = '(max-width: 859px)';
/** Tall enough for the whole player card, so it needs no tabs */
export const TALL = '(min-height: 1060px)';

/** Show another season, keeping the page, the chosen player and an open player panel */
export function showSeason(season: number, latest: number): Promise<void> {
	return goto(withQuery(page.url, { s: season === latest ? null : season }), {
		replace: true,
		reset: false,
		state: page.state
	});
}

/** Open the player panel of a phone as a step of its own, so the back button closes it */
export function openSheet() {
	if (!page.state.sheet) pushState('', { sheet: true });
}

/** Close the player panel and stay on the player it showed */
export function closeSheet() {
	replaceState('', {});
}
