import { asset } from '$app/paths';
import { currency, USD_PER_EUR } from '#lib/currency.svelte.ts';

/** Values are whole thousands of euros, as written by scripts/export_data.py */
export type Player = {
	id: number;
	name: string;
	club: string;
	clubId: number;
	photo: string;
	league: string;
	nat: string[];
	natCode: string[];
	pos: 'GK' | 'DEF' | 'MID' | 'FWD' | '';
	sub: string;
	age: number;
	mv: number;
	est: number;
	lo: number;
	hi: number;
	min: number;
	g: number;
	a: number;
	/** 1 for the top 10% by gap, -1 for the bottom 10%, 0 otherwise */
	flag: number;
	/** Model estimate over market value */
	ratio: number;
};

export type Meta = {
	season: number;
	label: string;
	leagues: string[];
	clubs: string[];
	themes: string[];
	/** The average estimate before any input is known, on the log10 euro scale */
	base: number;
	young: number;
};

export type Detail = {
	/** One log10 effect per theme, in the order of meta.themes */
	r: number[];
	/** [season, market value, model estimate] */
	h: [number, number, number][];
	/** Ids of cheaper players with a similar profile */
	s: number[];
};

export type Lab = {
	meta: Meta;
	players: Player[];
	byId: Map<number, Player>;
};

export type BestXI = {
	budgets: number[];
	all: number[][];
	young: number[][];
};

type Columns = { meta: Meta } & {
	[K in Exclude<keyof Player, 'ratio' | 'club' | 'league'>]: Player[K][];
} & { club: number[]; league: number[] };

export async function loadLab(f: typeof fetch): Promise<Lab> {
	const raw: Columns = await (await f(asset('json/players.json'))).json();
	const { meta } = raw;
	const players: Player[] = raw.id.map((id, i) => ({
		id,
		name: raw.name[i],
		club: meta.clubs[raw.club[i]],
		clubId: raw.clubId[i],
		photo: raw.photo[i],
		league: meta.leagues[raw.league[i]],
		nat: raw.nat[i],
		natCode: raw.natCode[i],
		pos: raw.pos[i],
		sub: raw.sub[i],
		age: raw.age[i],
		mv: raw.mv[i],
		est: raw.est[i],
		lo: raw.lo[i],
		hi: raw.hi[i],
		min: raw.min[i],
		g: raw.g[i],
		a: raw.a[i],
		flag: raw.flag[i],
		ratio: raw.est[i] / raw.mv[i]
	}));
	return { meta, players, byId: new Map(players.map((p) => [p.id, p])) };
}

let details: Promise<Record<string, Detail>> | undefined;

/** The breakdown, history and alternatives of every player, fetched once on first use */
export function loadDetails(): Promise<Record<string, Detail>> {
	details ??= fetch(asset('json/details.json')).then((r) => r.json());
	return details;
}

let xi: Promise<BestXI> | undefined;

export function loadXI(): Promise<BestXI> {
	xi ??= fetch(asset('json/xi.json')).then((r) => r.json());
	return xi;
}

/** €350k, €4.5m, €34m, €1.2bn from whole thousands of euros */
export function euros(k: number): string {
	const symbol = currency.code === 'USD' ? '$' : '€';
	if (currency.code === 'USD') k *= USD_PER_EUR;
	if (k >= 1e6) return `${symbol}${(k / 1e6).toFixed(k >= 1e7 ? 0 : 1)}bn`;
	if (k >= 1e4) return `${symbol}${Math.round(k / 1e3)}m`;
	if (k >= 1e3) return `${symbol}${(k / 1e3).toFixed(1).replace(/\.0$/, '')}m`;
	return `${symbol}${Math.round(k)}k`;
}

/** ×1.7 for a ratio, with one decimal below 10 */
export function times(ratio: number): string {
	return `×${ratio >= 10 ? ratio.toFixed(0) : ratio.toFixed(1)}`;
}

/** The color role for a model estimate against the market */
export function verdict(ratio: number): 'up' | 'down' {
	return ratio >= 1 ? 'up' : 'down';
}
