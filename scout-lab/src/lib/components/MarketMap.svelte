<script lang="ts">
	import { Delaunay } from 'd3-delaunay';
	import { euros, verdict, type Player } from '#lib/data.ts';
	import { euroTicks, logScale } from '#lib/scale.ts';

	type Props = {
		points: Player[];
		population: Player[];
		domain: [number, number];
		highlightShare?: number;
		selected?: Player | null;
		onselect: (p: Player) => void;
	};
	let { points, population, domain, highlightShare = 0, selected = null, onselect }: Props = $props();

	let width = $state(0);
	const height = $derived(Math.round(Math.min(Math.max(width * 0.86, 320), 640)));
	const m = { top: 28, right: 16, bottom: 44, left: 54 };
	const L = m.left;
	const T = m.top;
	const R = $derived(width - m.right);
	const B = $derived(height - m.bottom);
	const x = $derived(logScale(domain, [L, R]));
	const y = $derived(logScale(domain, [B, T]));
	const ticks = $derived(euroTicks(domain, 5));

	let canvas = $state<HTMLCanvasElement>();
	let hovered = $state<Player | null>(null);
	let pointer = $state({ x: 0, y: 0 });

	const delaunay = $derived(
		Delaunay.from(
			points,
			(p) => x(p.mv),
			(p) => y(p.est)
		)
	);

	const valueSide = (p: Player): 1 | -1 => (p.est >= p.mv ? 1 : -1);
	const signals = $derived.by(() => {
		const ranked = [...population].sort((a, b) => b.ratio - a.ratio);
		const count = highlightShare ? Math.max(1, Math.ceil(ranked.length * highlightShare)) : 0;
		const result = new Map<number, 1 | -1>();
		for (const p of ranked.slice(0, count)) result.set(p.id, 1);
		for (const p of ranked.slice(-count)) result.set(p.id, -1);
		return result;
	});
	const signal = (p: Player): 1 | -1 | 0 => signals.get(p.id) ?? 0;
	const pointVerdict = (p: Player): 'up' | 'down' | 'neutral' =>
		highlightShare && signal(p) === 0 ? 'neutral' : highlightShare ? (signal(p) === 1 ? 'up' : 'down') : verdict(p.ratio);

	$effect(() => {
		if (!canvas || width === 0) return;
		const style = getComputedStyle(canvas);
		const dpr = window.devicePixelRatio || 1;
		canvas.width = Math.round(width * dpr);
		canvas.height = Math.round(height * dpr);
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
		ctx.clearRect(0, 0, width, height);
		if (highlightShare) {
			// Highlight the selected global top and bottom shares while keeping
			// every other filtered player visible as a neutral reference point.
			for (const [flag, token, r, alpha] of [
				[0, '--neutral', 2.05, 0.62],
				[-1, '--down', 2.8, 0.98],
				[1, '--up', 2.8, 0.98]
			] as [number, string, number, number][]) {
				ctx.globalAlpha = alpha;
				ctx.fillStyle = style.getPropertyValue(token).trim();
				ctx.beginPath();
				for (const p of points) {
					if (signal(p) !== flag) continue;
					const px = x(p.mv);
					const py = y(p.est);
					ctx.moveTo(px + r, py);
					ctx.arc(px, py, r, 0, Math.PI * 2);
				}
				ctx.fill();
			}
		} else {
			// In the all-player view, show both valuation sides equally rather than
			// fading the side that is not selected in the list.
			for (const layerSide of [-1, 1] as (1 | -1)[]) {
				ctx.globalAlpha = 0.82;
				ctx.fillStyle = style.getPropertyValue(layerSide === 1 ? '--up' : '--down').trim();
				ctx.beginPath();
				for (const p of points) {
					if (valueSide(p) !== layerSide) continue;
					const px = x(p.mv);
					const py = y(p.est);
					ctx.moveTo(px + 2.2, py);
					ctx.arc(px, py, 2.2, 0, Math.PI * 2);
				}
				ctx.fill();
			}
		}
		ctx.globalAlpha = 1;
	});

	function playerAt(e: PointerEvent | MouseEvent): Player | null {
		const rect = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
		const mx = e.clientX - rect.left;
		const my = e.clientY - rect.top;
		if (points.length === 0) return null;
		const p = points[delaunay.find(mx, my)];
		return p && Math.hypot(x(p.mv) - mx, y(p.est) - my) <= 24 ? p : null;
	}

	function move(e: PointerEvent) {
		const rect = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
		const mx = e.clientX - rect.left;
		const my = e.clientY - rect.top;
		pointer = { x: mx, y: my };
		hovered = playerAt(e);
	}

	function choose(e: PointerEvent) {
		const p = playerAt(e);
		if (!p) return;
		hovered = p;
		onselect(p);
	}
</script>

{#snippet mark(p: Player, strong: boolean)}
	{@const cx = x(p.mv)}
	{@const fair = y(p.mv)}
	{@const cy = y(p.est)}
	{@const right = cx > R - 140}
	<g class="mark {pointVerdict(p)}" class:strong>
		<line class="gap" x1={cx} x2={cx} y1={fair} y2={cy} />
		<circle class="market" {cx} cy={fair} r="4.5" />
		<circle class="model" {cx} {cy} r="6" />
		{#if strong}
			<text class="name" x={right ? cx - 11 : cx + 11} y={cy + 4} text-anchor={right ? 'end' : 'start'}
				>{p.name}</text
			>
		{/if}
	</g>
{/snippet}

<div class="map" bind:clientWidth={width} style:height="{height}px">
	{#if width > 0}
		<svg class="under" {width} {height} aria-hidden="true">
			<polygon class="wash up" points="{L},{B} {R},{T} {L},{T}" />
			<polygon class="wash down" points="{L},{B} {R},{B} {R},{T}" />
			{#each ticks as t (t)}
				<line class="grid" x1={x(t)} x2={x(t)} y1={T} y2={B} />
				<line class="grid" x1={L} x2={R} y1={y(t)} y2={y(t)} />
				<text class="tick num" x={x(t)} y={B + 17} text-anchor="middle">{euros(t)}</text>
				<text class="tick num" x={L - 8} y={y(t) + 4} text-anchor="end">{euros(t)}</text>
			{/each}
			<line class="fair" x1={L} y1={B} x2={R} y2={T} />
			<text class="zone" x={L + 12} y={T + 20}>Undervalued</text>
			<text class="zone" x={R - 12} y={B - 12} text-anchor="end">Overvalued</text>
			<text class="axis" x={R} y={height - 6} text-anchor="end">Market value →</text>
			<text class="axis" x={L - 8} y={T - 12}>↑ Model value</text>
		</svg>
		<canvas bind:this={canvas} style:width="{width}px" style:height="{height}px"></canvas>
		<svg class="over" {width} {height} role="img" aria-label="Model value against market value for every player">
			{#if selected}{@render mark(selected, true)}{/if}
			{#if hovered && hovered.id !== selected?.id}{@render mark(hovered, false)}{/if}
			<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
			<rect
				class="hit"
				x={L}
				y={T}
				width={Math.max(R - L, 0)}
				height={Math.max(B - T, 0)}
				onpointermove={move}
				onpointerleave={() => (hovered = null)}
				onpointerup={choose}
				style:cursor={hovered ? 'pointer' : 'default'}
			/>
		</svg>
		{#if hovered}
			<div
				class="tip"
				style:left="{Math.min(pointer.x + 16, width - 200)}px"
				style:top="{Math.max(pointer.y - 76, 4)}px"
			>
				<strong>{hovered.name}</strong>
				<span class="sub">{hovered.sub} · {Math.floor(hovered.age)} · {hovered.club}</span>
				<span class="vals num">
					<i class="ring"></i>{euros(hovered.mv)}
					<i class="dot {pointVerdict(hovered)}"></i>{euros(hovered.est)}
				</span>
			</div>
		{/if}
	{/if}
</div>

<style>
	.map {
		position: relative;
		width: 100%;
	}
	svg,
	canvas {
		position: absolute;
		inset: 0;
	}
	.under {
		z-index: 0;
	}
	canvas {
		z-index: 1;
		pointer-events: none;
	}
	.over {
		z-index: 2;
	}
	.wash {
		opacity: 0.05;
	}
	.wash.up {
		fill: var(--up);
	}
	.wash.down {
		fill: var(--down);
	}
	.grid {
		stroke: var(--line);
		stroke-width: 1;
	}
	.fair {
		stroke: var(--chalk);
		stroke-opacity: 0.35;
		stroke-width: 1;
	}
	.tick {
		fill: var(--ink-3);
		font-size: 11px;
	}
	.zone {
		fill: var(--ink-3);
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.08em;
		text-transform: uppercase;
	}
	.axis {
		fill: var(--ink-2);
		font-size: 12px;
	}
	.hit {
		fill: transparent;
	}
	.mark {
		pointer-events: none;
	}
	.mark .gap {
		stroke-width: 2;
	}
	.mark .market {
		fill: var(--bg);
		stroke: var(--chalk);
		stroke-width: 2;
	}
	.mark .model {
		stroke: var(--surface);
		stroke-width: 2;
	}
	.mark.up .gap {
		stroke: var(--up);
	}
	.mark.up .model {
		fill: var(--up);
	}
	.mark.down .gap {
		stroke: var(--down);
	}
	.mark.down .model {
		fill: var(--down);
	}
	.mark.neutral .gap {
		stroke: var(--neutral);
	}
	.mark.neutral .model {
		fill: var(--neutral);
	}
	.mark:not(.strong) {
		opacity: 0.85;
	}
	.name {
		fill: var(--ink);
		font-size: 13px;
		font-weight: 600;
		paint-order: stroke;
		stroke: var(--bg);
		stroke-width: 4px;
		stroke-linejoin: round;
	}
	.tip {
		position: absolute;
		z-index: 3;
		display: flex;
		flex-direction: column;
		gap: 2px;
		width: 184px;
		padding: 8px 10px;
		background: var(--surface-2);
		border: 1px solid var(--axis);
		border-radius: 8px;
		pointer-events: none;
		box-shadow: 0 8px 24px rgb(0 0 0 / 0.35);
	}
	.tip strong {
		font-size: 13px;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.tip .sub {
		font-size: 12px;
		color: var(--ink-3);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.tip .vals {
		display: flex;
		align-items: center;
		gap: 5px;
		font-weight: 600;
	}
	.tip .vals .dot {
		margin-left: 8px;
	}
	.ring,
	.dot {
		display: inline-block;
		width: 9px;
		height: 9px;
		border-radius: 50%;
	}
	.ring {
		border: 2px solid var(--chalk);
	}
	.dot.up {
		background: var(--up);
	}
	.dot.down {
		background: var(--down);
	}
	.dot.neutral {
		background: var(--neutral);
	}
</style>
