<script lang="ts">
	import { euros, verdict } from '#lib/data.ts';
	import { euroTicks, linearScale, logScale, padLog, uid } from '#lib/scale.ts';

	/** [season, market value, model estimate] in whole thousands of euros */
	let { history }: { history: [number, number, number][] } = $props();

	let width = $state(0);
	const H = 150;
	const m = { top: 10, right: 12, bottom: 22, left: 44 };
	const seasons = $derived(history.map((h) => h[0]));
	const domain = $derived.by(() => {
		const all = history.flatMap((h) => [h[1], h[2]]);
		return padLog(Math.min(...all), Math.max(...all), 1.25);
	});
	const x = $derived(
		linearScale([seasons[0], seasons[seasons.length - 1]], [m.left + 6, width - m.right - 6])
	);
	const y = $derived(logScale(domain, [H - m.bottom, m.top]));
	const ticks = $derived(euroTicks(domain, 3));
	const every = $derived(Math.max(1, Math.ceil(seasons.length / Math.max(2, Math.floor(width / 70)))));

	const pts = (i: 1 | 2) => history.map((h) => `${x(h[0])},${y(h[i])}`);
	const market = $derived(pts(1));
	const model = $derived(pts(2));
	const x0 = $derived(x(seasons[0]));
	const x1 = $derived(x(seasons[seasons.length - 1]));
	// Areas above and below the market line, used to color the model line by which side it is on
	const above = $derived(`M${market.join('L')}L${x1},0L${x0},0Z`);
	const below = $derived(`M${market.join('L')}L${x1},${H}L${x0},${H}Z`);
	const between = $derived(`M${model.join('L')}L${[...market].reverse().join('L')}Z`);

	const id = uid('hist');
	const season = (s: number) => `${String(s % 100).padStart(2, '0')}/${String((s + 1) % 100).padStart(2, '0')}`;

	let hover = $state<number | null>(null);
	function move(e: PointerEvent) {
		const rect = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
		const mx = e.clientX - rect.left;
		let best = 0;
		history.forEach((h, i) => {
			if (Math.abs(x(h[0]) - mx) < Math.abs(x(history[best][0]) - mx)) best = i;
		});
		hover = best;
	}
</script>

<div class="history" bind:clientWidth={width}>
	{#if width > 0}
		<svg {width} height={H} role="img" aria-label="Market value and model value by season">
			<defs>
				<clipPath id="{id}-above"><path d={above} /></clipPath>
				<clipPath id="{id}-below"><path d={below} /></clipPath>
			</defs>
			{#each ticks as t (t)}
				<line class="grid" x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} />
				<text class="tick num" x={m.left - 6} y={y(t) + 4} text-anchor="end">{euros(t)}</text>
			{/each}
			{#each history as h, i (h[0])}
				{#if i % every === (history.length - 1) % every}
					<text class="tick num" x={x(h[0])} y={H - 4} text-anchor="middle">{season(h[0])}</text>
				{/if}
			{/each}

			<path class="area up" d={between} clip-path="url(#{id}-above)" />
			<path class="area down" d={between} clip-path="url(#{id}-below)" />
			<polyline class="line market" points={market.join(' ')} />
			<polyline class="line up" points={model.join(' ')} clip-path="url(#{id}-above)" />
			<polyline class="line down" points={model.join(' ')} clip-path="url(#{id}-below)" />

			{#if hover !== null}
				<line class="cross" x1={x(history[hover][0])} x2={x(history[hover][0])} y1={m.top} y2={H - m.bottom} />
			{/if}
			{#each history as h, i (h[0])}
				<circle class="dot market" cx={x(h[0])} cy={y(h[1])} r={hover === i ? 5 : 3.5} />
				<circle class="dot model {verdict(h[2] / h[1])}" cx={x(h[0])} cy={y(h[2])} r={hover === i ? 5.5 : 4} />
			{/each}

			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<rect
				class="hit"
				x={m.left}
				y="0"
				width={Math.max(width - m.left, 0)}
				height={H}
				onpointermove={move}
				onpointerleave={() => (hover = null)}
			/>
		</svg>
		{#if hover !== null}
			{@const h = history[hover]}
			<div class="readout num" style:left="{Math.min(Math.max(x(h[0]) - 70, 0), width - 140)}px">
				<span class="when">{season(h[0])}</span>
				<i class="ring"></i>{euros(h[1])}
				<i class="disc {verdict(h[2] / h[1])}"></i>{euros(h[2])}
			</div>
		{/if}
	{/if}
</div>

<style>
	.history {
		position: relative;
		width: 100%;
		height: 150px;
	}
	.grid {
		stroke: var(--line);
	}
	.tick {
		fill: var(--ink-3);
		font-size: 11px;
	}
	.area {
		opacity: 0.16;
	}
	.area.up {
		fill: var(--up);
	}
	.area.down {
		fill: var(--down);
	}
	.line {
		fill: none;
		stroke-width: 2;
		stroke-linejoin: round;
		stroke-linecap: round;
	}
	.line.market {
		stroke: var(--chalk);
	}
	.line.up {
		stroke: var(--up);
	}
	.line.down {
		stroke: var(--down);
	}
	.dot.market {
		fill: var(--surface);
		stroke: var(--chalk);
		stroke-width: 2;
	}
	.dot.model {
		stroke: var(--surface);
		stroke-width: 2;
	}
	.dot.model.up {
		fill: var(--up);
	}
	.dot.model.down {
		fill: var(--down);
	}
	.cross {
		stroke: var(--axis);
	}
	.hit {
		fill: transparent;
	}
	.readout {
		position: absolute;
		top: -6px;
		display: flex;
		align-items: center;
		gap: 5px;
		width: 140px;
		justify-content: center;
		padding: 3px 8px;
		font-size: 12px;
		font-weight: 600;
		background: var(--surface-2);
		border: 1px solid var(--axis);
		border-radius: 6px;
		pointer-events: none;
	}
	.when {
		color: var(--ink-3);
		margin-right: 4px;
	}
	.ring,
	.disc {
		display: inline-block;
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}
	.ring {
		border: 2px solid var(--chalk);
	}
	.disc {
		margin-left: 6px;
	}
	.disc.up {
		background: var(--up);
	}
	.disc.down {
		background: var(--down);
	}
</style>
