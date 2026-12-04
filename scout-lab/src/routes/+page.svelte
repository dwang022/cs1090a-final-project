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

	let league = $state('');
	let nationality = $state('');
	let pos = $state('');
	let age = $state(0);
	let minutes = $state(900);
	let side = $state<1 | -1>(1);
	let query = $state('');
	const nationalities = $derived(
		[...new Set(lab.players.flatMap((player) => player.nat))].sort((a, b) => a.localeCompare(b))
	);

	const plain = (s: string) =>
		s
			.normalize('NFD')
			.replace(/\p{Diacritic}/gu, '')
			.toLowerCase();

	const shown = $derived(
		lab.players.filter(
			(p) =>
				(!league || p.league === league) &&
				(!nationality || p.nat.includes(nationality)) &&
				(!pos || p.pos === pos) &&
				(!age || Math.floor(p.age) <= age) &&
				p.min >= minutes
		)
	);

	const list = $derived.by(() => {
		const q = plain(query.trim());
		if (q) {
			return shown
				.filter((p) => plain(p.name).includes(q))
				.sort((a, b) => b.mv - a.mv)
				.slice(0, 40);
		}
		// Flagged players, biggest gap in euros first
		return shown
			.filter((p) => p.flag === side)
			.sort((a, b) => side * (b.est - b.mv - (a.est - a.mv)))
			.slice(0, 60);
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
	const selected = $derived(picked ?? list[0] ?? null);

	function select(p: Player) {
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
		{#if !query.trim()}
			<div class="seg tabs" role="group" aria-label="List">
				<button aria-pressed={side === 1} onclick={() => (side = 1)}><Arrow dir="up" />Undervalued</button>
				<button aria-pressed={side === -1} onclick={() => (side = -1)}><Arrow dir="down" />Overvalued</button>
			</div>
		{/if}
		<div class="rows">
			{#each list as p (p.id)}
				<PlayerRow player={p} selected={selected?.id === p.id} onselect={select} />
			{:else}
				<p class="empty">—</p>
			{/each}
		</div>
	</aside>

	<section class="map card">
		<MarketMap points={shown} {domain} {selected} onselect={select} />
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
		flex: 1;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 6px;
	}
	.rows {
		overflow-y: auto;
		scrollbar-width: thin;
		scrollbar-color: var(--axis) transparent;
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
