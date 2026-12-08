<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { MediaQuery } from 'svelte/reactivity';
	import Arrow from '#lib/components/Arrow.svelte';
	import MarketMap from '#lib/components/MarketMap.svelte';
	import Overview, { type Facet } from '#lib/components/Overview.svelte';
	import PlayerCard from '#lib/components/PlayerCard.svelte';
	import PlayerRow from '#lib/components/PlayerRow.svelte';
	import Sheet from '#lib/components/Sheet.svelte';
	import { percent, withQuery, type Player } from '#lib/data.ts';
	import { closeSheet, FITS, openSheet, PHONE, showSeason, TALL } from '#lib/season.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const lab = $derived(data.lab);

	// On a laptop the whole screen fits the window, and on a phone the player card opens over the page
	const fits = new MediaQuery(FITS);
	const phone = new MediaQuery(PHONE);
	const tall = new MediaQuery(TALL);

	const POSITIONS = ['', 'GK', 'DEF', 'MID', 'FWD'];
	const AGES: [number, string][] = [
		[0, 'All'],
		[21, 'U21'],
		[23, 'U23']
	];
	const MINUTES: [number, string][] = [
		[0, 'Any'],
		[900, '900′+'],
		[1800, '1,800′+']
	];

	let league = $state('');
	let nationality = $state('');
	let pos = $state('');
	let age = $state(0);
	let minutes = $state(900);
	let side = $state<1 | -1>(1);
	let query = $state('');
	let visible = $state(60);
	let axis = $state<'model' | 'later'>('model');
	const nationalities = $derived(
		[...new Set(lab.players.flatMap((player) => player.nat))].sort((a, b) => a.localeCompare(b))
	);
	// A past season can show the market a year later in place of the model
	const later = $derived(lab.historic && axis === 'later');

	$effect(() => {
		// Another season may lack the chosen league or nationality
		if (league && !lab.meta.leagues.includes(league)) league = '';
		if (nationality && !nationalities.includes(nationality)) nationality = '';
	});

	const plain = (s: string) =>
		s
			.normalize('NFD')
			.replace(/\p{Diacritic}/gu, '')
			.toLowerCase();

	// Whether a player passes the filters. A breakdown by league or position leaves its own filter out.
	const needle = $derived(plain(query.trim()));
	const passes = (p: Player, skip?: Facet) =>
		(!needle || plain(p.name).includes(needle)) &&
		(skip === 'league' || !league || p.league === league) &&
		(!nationality || p.nat.includes(nationality)) &&
		(skip === 'pos' || !pos || p.pos === pos) &&
		(!age || Math.floor(p.age) <= age) &&
		p.min >= minutes;
	const shown = $derived(lab.players.filter((p) => passes(p)));
	const pools = $derived({
		league: league ? lab.players.filter((p) => passes(p, 'league')) : shown,
		pos: pos ? lab.players.filter((p) => passes(p, 'pos')) : shown
	});
	function filter(facet: Facet, value: string) {
		if (facet === 'league') league = value;
		else pos = value;
	}
	const valueSide = (p: Player): 1 | -1 => (p.est >= p.mv ? 1 : -1);
	const counts = $derived({
		up: shown.filter((p) => valueSide(p) === 1).length,
		down: shown.filter((p) => valueSide(p) === -1).length
	});
	const matching = $derived(
		shown
			.filter((p) => valueSide(p) === side)
			.sort((a, b) => {
				const strong = Number(b.flag === side) - Number(a.flag === side);
				return strong || side * (b.est - b.mv - (a.est - a.mv));
			})
	);
	const list = $derived(matching.slice(0, visible));

	$effect(() => {
		// Reset progressive disclosure whenever the result set or selected side changes.
		shown;
		side;
		visible = 60;
	});

	// How the model did on the players in view. The typical miss is the middle gap between estimate
	// and value. The year-later figures are the average change in value of the players the model
	// rated above and below their value, among those who still had a value a year on.
	const score = $derived.by(() => {
		const gaps: number[] = [];
		const sum = { up: 0, down: 0 };
		const n = { up: 0, down: 0 };
		for (const p of shown) {
			gaps.push(Math.abs(Math.log10(p.ratio)));
			if (!p.next) continue;
			const group = p.est >= p.mv ? 'up' : 'down';
			sum[group] += Math.log(p.next / p.mv);
			n[group] += 1;
		}
		gaps.sort((a, b) => a - b);
		const mid = gaps.length >> 1;
		const middle = gaps.length % 2 ? gaps[mid] : (gaps[mid - 1] + gaps[mid]) / 2;
		return {
			miss: gaps.length ? 10 ** middle : null,
			up: n.up ? Math.exp(sum.up / n.up) : null,
			down: n.down ? Math.exp(sum.down / n.down) : null
		};
	});

	// The same axes for every filter, so players never jump around
	const domain = $derived.by((): [number, number] => {
		let lo = Infinity;
		let hi = 0;
		for (const p of lab.players) {
			const up = later ? p.next || p.mv : p.est;
			lo = Math.min(lo, p.mv, up);
			hi = Math.max(hi, p.mv, up);
		}
		return [lo / 1.3, hi * 1.3];
	});

	// Nobody is chosen until the visitor picks someone, and the choice then holds through any filter
	const selected = $derived(lab.byId.get(Number(page.url.searchParams.get('p'))) ?? null);

	async function select(p: Player, open = false) {
		side = valueSide(p);
		await goto(withQuery(page.url, { p: p.id }), { replace: true, reset: false, state: page.state });
		if (open && phone.current) openSheet();
	}
	// Back to the overview
	function clear() {
		if (selected) goto(withQuery(page.url, { p: null }), { replace: true, reset: false, state: {} });
	}
	function key(e: KeyboardEvent) {
		// Escape in a field belongs to the field, and on a phone it closes the open card
		if (e.key !== 'Escape' || phone.current || (e.target as Element).closest('input, select')) return;
		clear();
	}
	const season = (to: number) => showSeason(to, lab.meta.latest);
</script>

<svelte:window onkeydown={key} />

<div class="page" class:fits={fits.current}>
	<div class="filters">
		<input class="search" type="search" placeholder="Search" bind:value={query} aria-label="Search players" />
		<div class="pills">
			<select bind:value={league} aria-label="League">
				<option value="">All leagues</option>
				{#each lab.meta.leagues as name (name)}
					<option value={name}>{name}</option>
				{/each}
			</select>
			<select bind:value={nationality} aria-label="Nationality">
				<option value="">All nationalities</option>
				{#each nationalities as name (name)}
					<option value={name}>{name}</option>
				{/each}
			</select>
			<div class="seg" role="group" aria-label="Position">
				{#each POSITIONS as value (value)}
					<button aria-pressed={pos === value} onclick={() => (pos = value)}>{value || 'All'}</button>
				{/each}
			</div>
			<div class="seg" role="group" aria-label="Age">
				{#each AGES as [value, label] (value)}
					<button aria-pressed={age === value} onclick={() => (age = value)}>{label}</button>
				{/each}
			</div>
			<div class="seg" role="group" aria-label="Minutes played">
				{#each MINUTES as [value, label] (value)}
					<button aria-pressed={minutes === value} onclick={() => (minutes = value)}>{label}</button>
				{/each}
			</div>
		</div>
	</div>

	<div class="layout">
		<aside class="list card">
			<div class="seg tabs" role="group" aria-label="Valuation side">
				<button aria-pressed={side === 1} onclick={() => (side = 1)}
					><Arrow dir="up" />Undervalued <span class="count num">{counts.up}</span></button
				>
				<button aria-pressed={side === -1} onclick={() => (side = -1)}
					><Arrow dir="down" />Overvalued <span class="count num">{counts.down}</span></button
				>
			</div>
			<div class="rows">
				{#each list as p (p.id)}
					<PlayerRow player={p} selected={selected?.id === p.id} onselect={(p) => select(p, true)} />
				{:else}
					<p class="empty">—</p>
				{/each}
				{#if list.length < matching.length}
					<button class="more" onclick={() => (visible += 60)}>
						Show 60 more <span class="num">({list.length} of {matching.length})</span>
					</button>
				{/if}
			</div>
		</aside>

		<section class="map card">
			<div class="map-head">
				{#if lab.historic}
					<div class="seg axis" role="group" aria-label="Vertical axis">
						<button aria-pressed={!later} onclick={() => (axis = 'model')}>Model</button>
						<button aria-pressed={later} onclick={() => (axis = 'later')}>Year later</button>
					</div>
				{/if}
				<dl class="score num">
					{#if score.miss !== null}
						<div title="Half of the estimates are within this factor of the market value">
							<dt>Typical miss</dt>
							<dd>×{score.miss.toFixed(2)}</dd>
						</div>
					{/if}
					{#if lab.historic && (score.up !== null || score.down !== null)}
						<div
							title="Average change in market value one year later, for the players the model rated above and below their value"
						>
							<dt>Year later</dt>
							{#if score.up !== null}<dd><Arrow dir="up" />{percent(score.up)}</dd>{/if}
							{#if score.down !== null}<dd><Arrow dir="down" />{percent(score.down)}</dd>{/if}
						</div>
					{/if}
				</dl>
			</div>
			<div class="chart">
				<MarketMap points={shown} {domain} {selected} {later} fill={fits.current} onselect={select} onclear={clear} />
			</div>
		</section>

		{#if !phone.current}
			<div class="detail">
				{#if selected}
					{#key selected.id}
						<PlayerCard
							player={selected}
							{lab}
							onselect={select}
							onseason={season}
							onclose={clear}
							tabbed={fits.current && !tall.current}
						/>
					{/key}
				{:else}
					<!-- Before anyone is picked, the panel sums up the players in view -->
					<Overview {lab} count={shown.length} {pools} active={{ league, pos }} onfilter={filter} />
				{/if}
			</div>
		{/if}
	</div>
</div>

{#if phone.current && selected}
	<!-- The chosen player stays in reach at the foot of a phone, and opens in full on a tap -->
	<div class="peek card">
		<span class="handle"></span>
		<PlayerRow player={selected} onselect={openSheet} />
		<button class="drop" aria-label="Clear the chosen player" onclick={clear}>
			<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1 1l8 8M9 1 1 9" /></svg>
		</button>
	</div>
	{#if page.state.sheet}
		<Sheet label={selected.name} onclose={closeSheet}>
			{#key selected.id}
				<PlayerCard player={selected} {lab} onselect={select} onseason={season} bare />
			{/key}
		</Sheet>
	{/if}
{/if}

<style>
	.page {
		padding-bottom: 40px;
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		margin-bottom: 12px;
	}
	.pills {
		display: contents;
	}
	.search,
	select {
		height: 34px;
		padding: 0 12px;
		background: var(--surface);
		border: 1px solid var(--line);
		border-radius: 999px;
		color: var(--ink);
		font-size: 13px;
	}
	.search {
		width: 200px;
	}
	.search::placeholder {
		color: var(--ink-3);
	}
	select {
		flex: none;
		padding-right: 8px;
		cursor: pointer;
	}
	.seg {
		flex: none;
		height: 34px;
		align-items: center;
	}

	.layout {
		display: grid;
		grid-template-columns: 300px minmax(0, 1fr) 380px;
		grid-template-areas: 'list map detail';
		gap: 14px;
		align-items: start;
	}
	.list {
		grid-area: list;
		display: flex;
		flex-direction: column;
		padding: 10px 6px 6px;
		max-height: calc(100dvh - 130px);
		position: sticky;
		top: 12px;
	}
	.tabs {
		align-self: stretch;
		margin: 0 4px 8px;
	}
	.tabs button {
		flex: 1 1 0;
		min-width: 0;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 4px;
		padding-inline: 7px;
		font-size: 11px;
		letter-spacing: 0;
	}
	.count {
		flex: none;
		color: var(--ink-3);
		font-size: 9px;
		letter-spacing: -0.01em;
	}
	.tabs button[aria-pressed='true'] .count {
		color: var(--ink-2);
	}
	.rows {
		overflow-y: auto;
		scrollbar-width: thin;
		scrollbar-color: var(--axis) transparent;
	}
	.more {
		width: calc(100% - 8px);
		margin: 6px 4px 2px;
		padding: 8px 10px;
		border: 1px solid var(--line);
		border-radius: 8px;
		background: var(--surface-2);
		color: var(--ink-2);
		cursor: pointer;
		font-size: 12px;
	}
	.empty {
		color: var(--ink-3);
		text-align: center;
	}
	.map {
		grid-area: map;
		padding: 8px 8px 4px 4px;
		position: sticky;
		top: 12px;
	}

	/* A scoreboard above the chart: how far the model was off, and how its calls turned out */
	.map-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 14px;
		min-height: 28px;
		padding: 0 6px 4px 8px;
	}
	.axis {
		height: 28px;
	}
	.axis button {
		padding: 0 10px;
		font-size: 11px;
	}
	.score {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 18px;
		margin: 0 0 0 auto;
	}
	.score div {
		display: flex;
		align-items: baseline;
		gap: 7px;
	}
	.score dt {
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		color: var(--ink-3);
	}
	.score dd {
		display: inline-flex;
		align-items: baseline;
		gap: 4px;
		margin: 0;
		font-size: 13px;
		font-weight: 700;
	}
	.detail {
		grid-area: detail;
	}

	/* On a laptop the three columns share the height of the window, and only the list scrolls */
	.page.fits {
		display: grid;
		grid-template-rows: auto minmax(0, 1fr);
		height: calc(100dvh - var(--top));
		padding-bottom: 14px;
	}
	.fits .layout {
		align-items: stretch;
		min-height: 0;
	}
	.fits .list,
	.fits .map {
		position: static;
		max-height: none;
		min-height: 0;
	}
	.fits .map {
		display: flex;
		flex-direction: column;
	}
	.fits .chart {
		flex: 1 1 0;
		min-height: 0;
	}
	.fits .detail {
		min-height: 0;
		overflow-y: auto;
		scrollbar-width: thin;
		scrollbar-color: var(--axis) transparent;
	}

	.peek {
		position: fixed;
		left: 8px;
		right: 8px;
		bottom: calc(8px + env(safe-area-inset-bottom));
		z-index: 10;
		display: flex;
		align-items: center;
		padding: 6px 4px 2px 2px;
		background: var(--surface-2);
		border-color: var(--axis);
		box-shadow: 0 10px 30px rgb(0 0 0 / 0.55);
	}
	/* The same grip as the open card, to show that the bar pulls up into it */
	.handle {
		position: absolute;
		left: 50%;
		top: 4px;
		width: 32px;
		height: 3px;
		margin-left: -16px;
		border-radius: 2px;
		background: var(--axis);
	}
	.peek :global(.row) {
		flex: 1 1 0;
		min-width: 0;
	}
	.drop {
		flex: none;
		display: grid;
		place-items: center;
		width: 36px;
		height: 40px;
		padding: 0;
		border: 0;
		background: transparent;
		cursor: pointer;
	}
	.drop path {
		fill: none;
		stroke: var(--ink-2);
		stroke-width: 1.6;
		stroke-linecap: round;
	}

	@media (hover: hover) {
		.more:hover {
			color: var(--ink);
			border-color: var(--axis);
		}
	}
	@media (pointer: coarse) {
		.search,
		select,
		.filters .seg {
			height: 40px;
		}
		/* Phones zoom into a field whose text is smaller than this */
		.search,
		select {
			font-size: 16px;
		}
		.filters .seg button {
			padding-block: 8px;
		}
	}
	@media (max-width: 1199px) {
		.layout {
			grid-template-columns: minmax(0, 1fr) 360px;
			grid-template-areas: 'map detail' 'list detail';
		}
		.list,
		.map {
			position: static;
		}
		.list {
			max-height: 420px;
		}
	}
	@media (max-width: 859px) {
		.page {
			padding-bottom: 96px;
		}
		.layout {
			grid-template-columns: minmax(0, 1fr);
			grid-template-areas: 'map' 'list';
		}
		.list {
			max-height: none;
		}
		/* One row of filters that slides sideways, under a search field as wide as the screen */
		.filters {
			flex-direction: column;
			flex-wrap: nowrap;
		}
		.search {
			width: 100%;
		}
		.pills {
			display: flex;
			gap: 8px;
			margin-inline: -12px;
			padding-inline: 12px;
			overflow-x: auto;
			scrollbar-width: none;
		}
		.pills::-webkit-scrollbar {
			display: none;
		}
	}
</style>
