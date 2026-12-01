<script lang="ts">
	import Arrow from '#lib/components/Arrow.svelte';
	import Pitch from '#lib/components/Pitch.svelte';
	import PlayerCard from '#lib/components/PlayerCard.svelte';
	import { euros, loadXI, times, verdict, type BestXI, type Player } from '#lib/data.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const lab = $derived(data.lab);

	let xi = $state<BestXI | null>(null);
	$effect(() => {
		loadXI().then((d) => (xi = d));
	});

	let budget = $state(50);
	let young = $state(false);
	let picked = $state<number | null>(null);

	const step = $derived(xi ? Math.max(xi.budgets.indexOf(budget), 0) : 0);
	const team = $derived(
		xi
			? (young ? xi.young : xi.all)[step]
					.map((id) => lab.byId.get(id))
					.filter((p): p is Player => !!p)
			: []
	);
	const cost = $derived(team.reduce((s, p) => s + p.mv, 0));
	const value = $derived(team.reduce((s, p) => s + p.est, 0));
	const selected = $derived(
		team.find((p) => p.id === picked) ?? [...team].sort((a, b) => b.est - a.est)[0] ?? null
	);

	function select(p: Player) {
		picked = p.id;
	}
</script>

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
					oninput={(e) => xi && (budget = xi.budgets[+e.currentTarget.value])}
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
		{#if selected}
			{#key selected.id}
				<PlayerCard player={selected} {lab} onselect={select} />
			{/key}
		{/if}
	</div>
</div>

<style>
	.layout {
		/* The widest sideways pitch whose height still fits the window below the header and controls */
		--pitch-width: max(520px, calc((100vh - 160px) * 105 / 68));
		display: grid;
		grid-template-columns: minmax(0, var(--pitch-width)) 380px;
		justify-content: center;
		gap: 24px;
		align-items: start;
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
		align-items: flex-end;
		gap: 22px;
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
	.empty {
		color: var(--ink-3);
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
