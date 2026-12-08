import { asset } from '$app/paths';
import { currency, USD_PER_EUR } from '#lib/currency.svelte.ts';

/** Values are whole thousands of euros, as written by scripts/export_data.py */
export type Player = {
	/** Position in the season's files, which the details are stored by */
	i: number;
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
	/** The 80% range, or 0 in past seasons, which have none */
	lo: number;
	hi: number;
	/** The market value one year later, or 0 when there is none */
	next: number;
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
	/** The newest season, which the site opens on */
	latest: number;
	seasons: number[];
	leagues: string[];
	clubs: string[];
	nations: string[];
	natCodes: string[];
	/** The folder every portrait lives in */
	photos: string;
	themes: string[];
	/** The average estimate before any input is known, on the log10 euro scale */
	base: number;
	young: number;
};

export type Lab = {
	meta: Meta;
	players: Player[];
	byId: Map<number, Player>;
	/** True for every season before the newest */
	historic: boolean;
};

/** One entry per player, in the order of lab.players */
export type Details = {
	/** One effect per theme in the order of meta.themes, in thousandths of a log10 step */
	r: number[][];
	/** Positions of cheaper players with a similar profile */
	s: number[][];
};

/** [season, market value, model estimate] for every season a player has */
export type Seasons = [number, number, number][];

export type BestXI = {
	/** Budgets in millions of euros, with one team of player ids for each */
	budgets: number[];
	all: number[][];
	young: number[][];
	/** What the best team costs with no budget, in millions of euros */
	top: number;
};

type Columns = { meta: Meta } & {
	[K in Exclude<keyof Player, 'i' | 'ratio' | 'club' | 'league' | 'nat' | 'natCode' | 'lo' | 'hi'>]: Player[K][];
} & { club: number[]; league: number[]; nat: number[][]; lo?: number[]; hi?: number[] };

type AssetPath = Parameters<typeof asset>[0];

/** A season's file. The newest season sits at the top and every other season in its own folder. */
function file(season: number, name: string): string {
	return asset(`json/${season ? `${season}/` : ''}${name}.json` as AssetPath);
}

const folder = (lab: Lab) => (lab.historic ? lab.meta.season : 0);

/** The full portrait address from the short form in the files */
function portrait(meta: Meta, id: number, code: string): string {
	if (!code) return `${meta.photos}default.jpg?lm=1`;
	if (/^\d+$/.test(code)) return `${meta.photos}${id}-${code}.jpg?lm=1`;
	return code.startsWith('http') ? code : `${meta.photos}${code}?lm=1`;
}

async function readLab(f: typeof fetch, season: number): Promise<Lab> {
	const response = await f(file(season, 'players'));
	if (!response.ok) throw new Error(`No data for season ${season}`);
	const raw: Columns = await response.json();
	const { meta } = raw;
	const players: Player[] = raw.id.map((id, i) => ({
		i,
		id,
		name: raw.name[i],
		club: meta.clubs[raw.club[i]],
		clubId: raw.clubId[i],
		photo: portrait(meta, id, raw.photo[i]),
		league: meta.leagues[raw.league[i]],
		nat: raw.nat[i].map((n) => meta.nations[n]),
		natCode: raw.nat[i].map((n) => meta.natCodes[n]),
		pos: raw.pos[i],
		sub: raw.sub[i],
		age: raw.age[i],
		mv: raw.mv[i],
		est: raw.est[i],
		lo: raw.lo?.[i] ?? 0,
		hi: raw.hi?.[i] ?? 0,
		next: raw.next[i],
		min: raw.min[i],
		g: raw.g[i],
		a: raw.a[i],
		flag: raw.flag[i],
		ratio: raw.est[i] / raw.mv[i]
	}));
	return { meta, players, byId: new Map(players.map((p) => [p.id, p])), historic: meta.season !== meta.latest };
}

const labs = new Map<number, Promise<Lab>>();

/** One season of players, fetched once. Season 0 is the newest. */
export function loadLab(f: typeof fetch, season = 0): Promise<Lab> {
	let lab = labs.get(season);
	if (!lab) {
		const reading = (lab = readLab(f, season));
		labs.set(season, reading);
		reading.then(
			// The newest season is also known by its year
			(loaded) => labs.set(loaded.meta.season, reading),
			() => labs.delete(season)
		);
	}
	return lab;
}

const details = new Map<number, Promise<Details>>();

/** The breakdowns and alternatives of a season's players, fetched once on first use */
export function loadDetails(lab: Lab): Promise<Details> {
	const season = lab.meta.season;
	let found = details.get(season);
	if (!found) {
		found = fetch(file(folder(lab), 'details')).then((r) => r.json());
		details.set(season, found);
	}
	return found;
}

let history: Promise<Record<string, Seasons>> | undefined;

/** Every player's seasons, shared by all seasons and fetched once on first use */
export function loadHistory(): Promise<Record<string, Seasons>> {
	history ??= fetch(file(0, 'history')).then((r) => r.json());
	return history;
}

const xis = new Map<number, Promise<BestXI>>();

export function loadXI(lab: Lab): Promise<BestXI> {
	const season = lab.meta.season;
	let found = xis.get(season);
	if (!found) {
		found = fetch(file(folder(lab), 'xi')).then((r) => r.json());
		xis.set(season, found);
	}
	return found;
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

/** +12% or −7% for a ratio */
export function percent(ratio: number): string {
	const v = Math.round((ratio - 1) * 100);
	return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}%`;
}

/** 2025 as 2025/26, or as 25/26 when space is tight */
export function seasonLabel(season: number, short = false): string {
	const end = String((season + 1) % 100).padStart(2, '0');
	return short ? `${String(season % 100).padStart(2, '0')}/${end}` : `${season}/${end}`;
}

/** The color role for a model estimate against the market */
export function verdict(ratio: number): 'up' | 'down' {
	return ratio >= 1 ? 'up' : 'down';
}

/** The address of the current page with some query values changed. null removes a value. */
export function withQuery(
	url: { pathname: string; search: string },
	changes: Record<string, string | number | null>
): string {
	const query = new URLSearchParams(url.search);
	for (const [key, value] of Object.entries(changes)) {
		if (value === null) query.delete(key);
		else query.set(key, String(value));
	}
	const text = query.toString();
	return url.pathname + (text ? `?${text}` : '');
}
