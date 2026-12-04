<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import Arrow from '#lib/components/Arrow.svelte';
	import MarketMap from '#lib/components/MarketMap.svelte';
	import PlayerCard from '#lib/components/PlayerCard.svelte';
	import PlayerRow from '#lib/components/PlayerRow.svelte';
	import type { Player } from '#lib/data.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const lab = $derived(data.lab);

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
	const HIGHLIGHTS: [number, string][] = [
		[0, 'All players'],
		[0.01, '1%'],
		[0.05, '5%'],
		[0.1, '10%'],
		[0.15, '15%'],
		[0.2, '20%']
	];

	let league = $state('');
	let nationality = $state('');
	let pos = $state('');
	let age = $state(0);
	let minutes = $state(900);
	let side = $state<1 | -1>(1);
	let highlightShare = $state(0);
	let query = $state('');
	let visible = $state(60);
	const nationalities = $derived(
		[...new Set(lab.players.flatMap((player) => player.nat))].sort((a, b) => a.localeCompare(b))
	);

	const plain = (s: string) =>
		s
			.normalize('NFD')
			.replace(/\p{Diacritic}/gu, '')
			.toLowerCase();

	const shown = $derived.by(() => {
		const q = plain(query.trim());
		return lab.players.filter(
			(p) =>
				(!q || plain(p.name).includes(q)) &&
				(!league || p.league === league) &&
				(!nationality || p.nat.includes(nationality)) &&
				(!pos || p.pos === pos) &&
				(!age || Math.floor(p.age) <= age) &&
				p.min >= minutes
		);
	});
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

	// The same axes for every filter, so players never jump around
	const domain = $derived.by((): [number, number] => {
		let lo = Infinity;
		let hi = 0;
		for (const p of lab.players) {
			lo = Math.min(lo, p.mv, p.est);
			hi = Math.max(hi, p.mv, p.est);
		}
		return [lo / 1.3, hi * 1.3];
	});

	const picked = $derived(lab.byId.get(Number(page.url.searchParams.get('p'))));
	const selected = $derived(
		(picked && shown.includes(picked) && valueSide(picked) === side ? picked : null) ?? list[0] ?? null
	);

	function select(p: Player) {
		side = valueSide(p);
		goto(`?p=${p.id}`, { replace: true, reset: false });
	}
</script>

<div class="filters">
	<input class="search" type="search" placeholder="Search" bind:value={query} aria-label="Search players" />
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
				<PlayerRow player={p} selected={selected?.id === p.id} onselect={select} />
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
		<div class="map-toolbar">
			<span>Highlight</span>
			<div class="seg map-toggle" role="group" aria-label="Graph highlight percentage">
				{#each HIGHLIGHTS as [value, label] (value)}
					<button aria-pressed={highlightShare === value} onclick={() => (highlightShare = value)}>{label}</button>
				{/each}
			</div>
		</div>
		<MarketMap points={shown} population={lab.players} {highlightShare} {domain} {selected} onselect={select} />
	</section>

	<div class="detail">
		{#if selected}
			{#key selected.id}
				<PlayerCard player={selected} {lab} onselect={select} />
			{/key}
		{/if}
	</div>
</div>

<style>
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		margin-bottom: 14px;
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
		padding-right: 8px;
		cursor: pointer;
	}
	.seg {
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
		max-height: calc(100vh - 130px);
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
		white-space: nowrap;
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
	.more:hover {
		color: var(--ink);
		border-color: var(--axis);
	}
	.empty {
		color: var(--ink-3);
		text-align: center;
	}
	.map {
		grid-area: map;
		padding: 10px 8px 4px 4px;
		position: sticky;
		top: 12px;
	}
	.map-toolbar {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 8px;
		padding: 0 8px 4px;
		color: var(--ink-3);
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}
	.map-toggle {
		height: 28px;
	}
	.map-toggle button {
		padding: 0 8px;
		font-size: 11px;
		letter-spacing: 0;
		text-transform: none;
	}
	.detail {
		grid-area: detail;
	}

	@media (max-width: 1200px) {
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
	@media (max-width: 860px) {
		.layout {
			grid-template-columns: minmax(0, 1fr);
			grid-template-areas: 'map' 'detail' 'list';
		}
		.search {
			flex: 1 1 100%;
		}
	}
</style>
