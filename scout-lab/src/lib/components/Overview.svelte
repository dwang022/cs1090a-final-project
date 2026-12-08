<script module lang="ts">
	export type Facet = 'league' | 'pos';
	const FACETS: [Facet, string][] = [
		['league', 'League'],
		['pos', 'Position']
	];
	// Shared, so the chosen breakdown is still there after a player card closes
	const view = $state<{ facet: Facet }>({ facet: 'league' });
</script>

<script lang="ts">
	import { percent, type Lab, type Player } from '#lib/data.ts';

	type Props = {
		lab: Lab;
		/** How many players the filters leave */
		count: number;
		/** The players each breakdown is drawn from, with every filter applied but its own */
		pools: Record<Facet, Player[]>;
		/** The value each filter is set to, or '' */
		active: Record<Facet, string>;
		onfilter: (facet: Facet, value: string) => void;
	};
	let { lab, count, pools, active, onfilter }: Props = $props();

	// The middle player of each group, as model value over market value on a log scale
	const groups = $derived.by(() => {
		const logs = new Map<string, number[]>();
		for (const p of pools[view.facet]) {
			const name = p[view.facet];
			if (!name) continue;
			if (!logs.has(name)) logs.set(name, []);
			logs.get(name)!.push(Math.log(p.ratio));
		}
		return [...logs]
			.filter(([, all]) => all.length >= 3)
			.map(([name, all]) => {
				all.sort((a, b) => a - b);
				const mid = all.length >> 1;
				return { name, n: all.length, v: all.length % 2 ? all[mid] : (all[mid - 1] + all[mid]) / 2 };
			})
			.sort((a, b) => b.v - a.v);
	});
	const reach = $derived(Math.max(0.05, ...groups.map((g) => Math.abs(g.v))));
</script>

<article class="card overview">
	<header>
		<h2 class="num">{lab.meta.label}</h2>
		<span class="count num">{count.toLocaleString('en')} players</span>
	</header>

	<p class="hint">
		<svg width="15" height="15" viewBox="0 0 15 15" aria-hidden="true">
			<circle cx="7.5" cy="7.5" r="5.5" />
			<circle class="mid" cx="7.5" cy="7.5" r="1.6" />
		</svg>
		Pick a player on the chart or in the list
	</p>

	<ul class="key">
		<li><i class="ring"></i>Market value</li>
		<li><i class="disc up"></i>Model higher</li>
		<li><i class="disc down"></i>Model lower</li>
		{#if lab.historic}<li><i class="disc next"></i>Year later</li>{/if}
	</ul>

	<section>
		<div class="head">
			<h3 class="label">Model against market</h3>
			<div class="seg" role="group" aria-label="Group by">
				{#each FACETS as [facet, name] (facet)}
					<button aria-pressed={view.facet === facet} onclick={() => (view.facet = facet)}>{name}</button>
				{/each}
			</div>
		</div>
		<div class="groups">
			{#each groups as g (g.name)}
				{@const on = active[view.facet] === g.name}
				{@const size = (Math.abs(g.v) / reach) * 50}
				<button
					class="group"
					aria-pressed={on}
					title="{g.n.toLocaleString('en')} players"
					onclick={() => onfilter(view.facet, on ? '' : g.name)}
				>
					<span class="name">{g.name}</span>
					<span class="track">
						<i class="bar {g.v >= 0 ? 'up' : 'down'}" style:left="{g.v >= 0 ? 50 : 50 - size}%" style:width="{size}%"></i>
					</span>
					<span class="value num">{percent(Math.exp(g.v))}</span>
				</button>
			{:else}
				<p class="none">—</p>
			{/each}
		</div>
	</section>
</article>

<style>
	.overview {
		display: flex;
		flex-direction: column;
		gap: 12px;
		padding: 14px 16px 12px;
	}
	header {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
	}
	h2 {
		margin: 0;
		font-size: 19px;
		line-height: 1.2;
		font-weight: 700;
		letter-spacing: -0.01em;
	}
	.count {
		color: var(--ink-2);
		font-size: 13px;
	}
	.hint {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 0;
		padding: 9px 12px;
		border: 1px dashed var(--axis);
		border-radius: 8px;
		color: var(--ink-2);
		font-size: 13px;
	}
	.hint svg {
		flex: none;
	}
	.hint circle {
		fill: none;
		stroke: var(--ink-2);
		stroke-width: 1.5;
	}
	.hint .mid {
		fill: var(--ink-2);
		stroke: none;
	}
	.key {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 16px;
		margin: 0;
		padding: 0;
		list-style: none;
		color: var(--ink-2);
		font-size: 12px;
	}
	.key li {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		white-space: nowrap;
	}
	.ring,
	.disc {
		flex: none;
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
	section {
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding-top: 12px;
		border-top: 1px solid var(--line);
	}
	.head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
	}
	h3 {
		margin: 0;
	}
	.seg {
		height: 26px;
		align-items: center;
	}
	.seg button {
		padding: 0 10px;
		font-size: 11px;
	}
	.groups {
		display: flex;
		flex-direction: column;
		margin: 0 -8px;
	}
	/* One row per group, and a press filters the page to it */
	.group {
		display: grid;
		grid-template-columns: 92px minmax(0, 1fr) 44px;
		align-items: center;
		gap: 8px;
		height: 21px;
		padding: 0 8px;
		border: 0;
		border-radius: 6px;
		background: transparent;
		color: var(--ink-2);
		font-size: 12px;
		text-align: left;
		cursor: pointer;
	}
	.group[aria-pressed='true'] {
		background: var(--surface-2);
		color: var(--ink);
		box-shadow: inset 2px 0 0 var(--chalk);
	}
	.name {
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.track {
		position: relative;
		height: 10px;
	}
	.track::before {
		content: '';
		position: absolute;
		left: 50%;
		top: -4px;
		bottom: -4px;
		width: 1px;
		background: var(--axis);
	}
	.bar {
		position: absolute;
		top: 0;
		bottom: 0;
		min-width: 2px;
		border-radius: 3px;
	}
	.bar.up {
		background: var(--up);
	}
	.bar.down {
		background: var(--down);
	}
	.value {
		text-align: right;
		font-weight: 600;
		color: var(--ink);
	}
	.none {
		margin: 0;
		padding: 16px 0;
		color: var(--ink-3);
		text-align: center;
	}
	@media (hover: hover) {
		.group:hover {
			background: var(--surface-2);
			color: var(--ink);
		}
	}
	@media (pointer: coarse) {
		.group {
			height: 32px;
		}
	}
</style>
