<script lang="ts">
	import { page } from '$app/state';
	import { MediaQuery } from 'svelte/reactivity';
	import Arrow from '#lib/components/Arrow.svelte';
	import Pitch from '#lib/components/Pitch.svelte';
	import PlayerCard from '#lib/components/PlayerCard.svelte';
	import PlayerRow from '#lib/components/PlayerRow.svelte';
	import Sheet from '#lib/components/Sheet.svelte';
	import { euros, loadXI, percent, times, verdict, type BestXI, type Lab, type Player } from '#lib/data.ts';
	import { closeSheet, openSheet, PHONE, showSeason, TALL } from '#lib/season.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const lab = $derived(data.lab);

	// Beside the pitch the card keeps to the height of the window, and on a phone it opens over the page
	const beside = new MediaQuery('(min-width: 1081px) and (min-height: 560px)');
	const phone = new MediaQuery(PHONE);
	const tall = new MediaQuery(TALL);

	// Kept with the season it belongs to, so a new season never reads the old one's teams
	let loaded = $state.raw<{ lab: Lab; xi: BestXI } | null>(null);
	$effect(() => {
		const season = lab;
		loadXI(season).then((xi) => (loaded = { lab: season, xi }));
	});
	const xi = $derived(loaded?.lab === lab ? loaded.xi : null);

	let wanted = $state(50);
	let young = $state(false);
	let picked = $state<number | null>(null);

	// The budget of this season that is nearest to the one last chosen
	const step = $derived.by(() => {
		if (!xi) return 0;
		const far = (b: number) => Math.abs(Math.log(b / wanted));
		return xi.budgets.reduce((best, b, i) => (far(b) < far(xi.budgets[best]) ? i : best), 0);
	});
	const budget = $derived(xi?.budgets[step] ?? wanted);
	const team = $derived(
		xi
			? (young ? xi.young : xi.all)[step]
					.map((id) => lab.byId.get(id))
					.filter((p): p is Player => !!p)
			: []
	);
	const cost = $derived(team.reduce((s, p) => s + p.mv, 0));
	const value = $derived(team.reduce((s, p) => s + p.est, 0));
	// In a past season, what the players who still had a value a year later were then worth, against their cost
	const known = $derived(team.filter((p) => p.next));
	const growth = $derived(
		known.length ? known.reduce((s, p) => s + p.next, 0) / known.reduce((s, p) => s + p.mv, 0) : null
	);
	// Nobody is chosen until the visitor picks someone, and until then the panel lists the team
	const selected = $derived(team.find((p) => p.id === picked) ?? null);
	const LINES = ['GK', 'DEF', 'MID', 'FWD'];
	const squad = $derived([...team].sort((a, b) => LINES.indexOf(a.pos) - LINES.indexOf(b.pos) || b.est - a.est));

	function select(p: Player) {
		picked = p.id;
		if (phone.current) openSheet();
	}
	const season = (to: number) => showSeason(to, lab.meta.latest);
	function key(e: KeyboardEvent) {
		if (e.key === 'Escape' && !phone.current && !(e.target as Element).closest('input, select')) picked = null;
	}
</script>

<svelte:window onkeydown={key} />

<div class="layout">
	<section class="team">
		<div class="bar">
			<label class="budget">
				<span class="label">Budget</span>
				<strong class="num">{euros(budget * 1000)}</strong>
				<input
					type="range"
					min="0"
					max={(xi?.budgets.length ?? 1) - 1}
					step="1"
					value={step}
					oninput={(e) => xi && (wanted = xi.budgets[+e.currentTarget.value])}
					aria-label="Budget"
					aria-valuetext={euros(budget * 1000)}
				/>
			</label>
			{#if team.length}
				<div class="totals">
					<div class="value">
						<span class="key"><i class="ring"></i>Cost</span>
						<strong class="num">{euros(cost)}</strong>
					</div>
					<div class="value">
						<span class="key"><i class="disc {verdict(value / cost)}"></i>Model</span>
						<strong class="num">{euros(value)}</strong>
					</div>
					{#if lab.historic && growth !== null}
						<div class="value" title="Change in the market value of these players one year later">
							<span class="key"
								><i class="disc next"></i>Year later{#if known.length < team.length}<span class="of num"
										>{known.length}/{team.length}</span
									>{/if}</span
							>
							<strong class="num">{percent(growth)}</strong>
						</div>
					{/if}
					<div class="value ratio">
						<strong class="num"><Arrow dir={verdict(value / cost)} />{times(value / cost)}</strong>
					</div>
				</div>
			{/if}
			<div class="seg" role="group" aria-label="Age">
				<button aria-pressed={!young} onclick={() => (young = false)}>All</button>
				<button aria-pressed={young} onclick={() => (young = true)}>U{lab.meta.young}</button>
			</div>
		</div>

		{#if team.length}
			<Pitch {team} selected={selected?.id} onselect={select} />
		{:else if xi}
			<p class="empty">—</p>
		{/if}
	</section>

	<div class="detail">
		{#if selected && !phone.current}
			{#key selected.id}
				<PlayerCard
					player={selected}
					{lab}
					onselect={select}
					onseason={season}
					onclose={() => (picked = null)}
					tabbed={beside.current && !tall.current}
				/>
			{/key}
		{:else if team.length}
			<!-- The team as a list, which a phone keeps under the pitch -->
			<div class="card squad">
				{#each squad as p (p.id)}
					<PlayerRow player={p} selected={selected?.id === p.id} onselect={select} />
				{/each}
			</div>
		{/if}
	</div>
</div>

{#if phone.current && selected && page.state.sheet}
	<Sheet label={selected.name} onclose={closeSheet}>
		{#key selected.id}
			<PlayerCard player={selected} {lab} onselect={select} onseason={season} bare />
		{/key}
	</Sheet>
{/if}

<style>
	.layout {
		/* The widest sideways pitch whose height still fits the window below the header and controls */
		--pitch-width: max(520px, calc((100dvh - 160px) * 105 / 68));
		display: grid;
		grid-template-columns: minmax(0, var(--pitch-width)) 380px;
		justify-content: center;
		gap: 24px;
		align-items: start;
		padding-bottom: 24px;
	}
	.team {
		display: flex;
		flex-direction: column;
		gap: 14px;
		position: sticky;
		top: 12px;
	}
	.bar {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 12px 32px;
	}
	.seg {
		margin-left: auto;
	}
	.budget {
		flex: 1 1 280px;
		max-width: 440px;
		display: grid;
		grid-template-columns: auto 1fr;
		grid-template-areas: 'label label' 'value range';
		align-items: center;
		column-gap: 14px;
	}
	.budget .label {
		grid-area: label;
	}
	.budget strong {
		grid-area: value;
		font-size: 30px;
		font-weight: 800;
		min-width: 4.2ch;
		line-height: 1.1;
	}
	input[type='range'] {
		grid-area: range;
		width: 100%;
		accent-color: var(--chalk);
		cursor: pointer;
	}
	.totals {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 8px 22px;
	}
	.value {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.value strong {
		font-size: 22px;
		font-weight: 700;
	}
	.value.ratio strong {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		font-size: 18px;
	}
	.key {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		color: var(--ink-2);
		white-space: nowrap;
	}
	.of {
		color: var(--ink-3);
	}
	.ring,
	.disc {
		display: inline-block;
		width: 10px;
		height: 10px;
		border-radius: 50%;
	}
	.ring {
		border: 2px solid var(--chalk);
	}
	.disc.up {
		background: var(--up);
	}
	.disc.down {
		background: var(--down);
	}
	.disc.next {
		background: var(--chalk);
	}
	.empty {
		color: var(--ink-3);
	}
	.squad {
		padding: 6px;
	}
	.squad :global(.row) {
		padding-block: 6px;
	}
	@media (pointer: coarse) {
		input[type='range'] {
			height: 32px;
		}
	}
	@media (max-width: 1080px) {
		.layout {
			grid-template-columns: minmax(0, 1fr);
		}
		.team {
			position: static;
		}
	}
</style>
