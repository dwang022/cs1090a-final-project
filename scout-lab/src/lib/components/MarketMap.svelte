<script lang="ts">
	import { Delaunay } from 'd3-delaunay';
	import { euros, verdict, type Player } from '#lib/data.ts';
	import { euroTicks, logScale } from '#lib/scale.ts';

	type Props = {
		points: Player[];
		domain: [number, number];
		selected?: Player | null;
		/** Take the height of the parent, in place of a height that follows the width */
		fill?: boolean;
		/** Plot the market value one year later, in place of the model value */
		later?: boolean;
		onselect: (p: Player) => void;
		/** Called when a click lands on no player, to let go of the chosen one */
		onclear?: () => void;
	};
	let { points, domain, selected = null, fill = false, later = false, onselect, onclear }: Props = $props();

	let width = $state(0);
	let box = $state(0);
	const height = $derived(fill ? box : Math.round(Math.min(Math.max(width * 0.86, 300), 640)));
	const narrow = $derived(width < 440);
	const L = $derived(narrow ? 46 : 54);
	const T = 28;
	const R = $derived(width - (narrow ? 10 : 16));
	const B = $derived(height - 44);
	const x = $derived(logScale(domain, [L, R]));
	const y = $derived(logScale(domain, [B, T]));
	const ticks = $derived(euroTicks(domain, narrow ? 4 : 5));

	let canvas = $state<HTMLCanvasElement>();
	let hovered = $state<Player | null>(null);
	let pointer = $state({ x: 0, y: 0 });

	/** The value on the vertical axis */
	const level = (p: Player) => (later ? p.next : p.est);
	const drawn = $derived(later ? points.filter((p) => p.next > 0) : points);
	const delaunay = $derived(
		Delaunay.from(
			drawn,
			(p) => x(p.mv),
			(p) => y(level(p))
		)
	);

	$effect(() => {
		if (!canvas || width === 0 || height <= 0) return;
		const style = getComputedStyle(canvas);
		const color = { up: style.getPropertyValue('--up').trim(), down: style.getPropertyValue('--down').trim() };
		const dpr = window.devicePixelRatio || 1;
		canvas.width = Math.round(width * dpr);
		canvas.height = Math.round(height * dpr);
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
		ctx.clearRect(0, 0, width, height);
		// Dots keep the order of the data, so neither color ends up on top where the two mix
		ctx.globalAlpha = later ? 0.7 : 0.82;
		for (const p of drawn) {
			ctx.fillStyle = color[verdict(p.ratio)];
			ctx.beginPath();
			ctx.arc(x(p.mv), y(level(p)), 2.2, 0, Math.PI * 2);
			ctx.fill();
		}
		ctx.globalAlpha = 1;
	});

	function spot(e: PointerEvent) {
		const rect = (e.currentTarget as SVGElement).ownerSVGElement!.getBoundingClientRect();
		return { x: e.clientX - rect.left, y: e.clientY - rect.top };
	}

	function playerAt(at: { x: number; y: number }, reach: number): Player | null {
		if (drawn.length === 0) return null;
		const p = drawn[delaunay.find(at.x, at.y)];
		return p && Math.hypot(x(p.mv) - at.x, y(level(p)) - at.y) <= reach ? p : null;
	}

	// A finger has no hover, so the hint that follows the pointer is for mice only
	function move(e: PointerEvent) {
		if (e.pointerType === 'touch') return;
		pointer = spot(e);
		hovered = playerAt(pointer, 24);
	}

	// Only a press and release in one place chooses a player, so a scroll or a drag never does
	let pressed: { x: number; y: number } | null = null;
	function release(e: PointerEvent) {
		const at = spot(e);
		const tap = pressed !== null && Math.hypot(at.x - pressed.x, at.y - pressed.y) < 10;
		pressed = null;
		if (!tap) return;
		const touch = e.pointerType === 'touch';
		const p = playerAt(at, touch ? 40 : 24);
		if (!p) {
			// A finger misses too easily for an empty tap to mean anything
			if (!touch) onclear?.();
			return;
		}
		hovered = touch ? null : p;
		onselect(p);
	}
</script>

{#snippet mark(p: Player, strong: boolean)}
	{@const cx = x(p.mv)}
	{@const fair = y(p.mv)}
	{@const cy = y(p.est)}
	{@const end = later ? (p.next ? y(p.next) : fair) : cy}
	{@const right = cx > R - 140}
	<g class="mark {verdict(p.ratio)}" class:strong>
		{#if later}
			<line class="moved" x1={cx} x2={cx} y1={fair} y2={end} />
			<circle class="market" {cx} cy={fair} r="4.5" />
			<circle class="model" {cx} {cy} r="4" />
			{#if p.next}<circle class="next" {cx} cy={end} r="6" />{/if}
		{:else}
			<line class="gap" x1={cx} x2={cx} y1={fair} y2={cy} />
			<circle class="market" {cx} cy={fair} r="4.5" />
			<circle class="model" {cx} {cy} r="6" />
		{/if}
		{#if strong}
			<text
				class="name"
				x={right ? cx - 11 : cx + 11}
				y={Math.min(Math.max(end, T + 8), B - 6) + 4}
				text-anchor={right ? 'end' : 'start'}>{p.name}</text
			>
		{/if}
	</g>
{/snippet}

<div class="map" class:fill bind:clientWidth={width} bind:clientHeight={box} style:height={fill ? null : `${height}px`}>
	{#if width > 0 && height > 120}
		<svg class="under" {width} {height} aria-hidden="true">
			{#if !later}
				<polygon class="wash up" points="{L},{B} {R},{T} {L},{T}" />
				<polygon class="wash down" points="{L},{B} {R},{B} {R},{T}" />
			{/if}
			{#each ticks as t (t)}
				<line class="grid" x1={x(t)} x2={x(t)} y1={T} y2={B} />
				<line class="grid" x1={L} x2={R} y1={y(t)} y2={y(t)} />
				<text class="tick num" x={x(t)} y={B + 17} text-anchor="middle">{euros(t)}</text>
				<text class="tick num" x={L - 8} y={y(t) + 4} text-anchor="end">{euros(t)}</text>
			{/each}
			<line class="fair" x1={L} y1={B} x2={R} y2={T} />
			<text class="zone" x={L + 12} y={T + 20}>{later ? 'Rose' : 'Undervalued'}</text>
			<text class="zone" x={R - 12} y={B - 12} text-anchor="end">{later ? 'Fell' : 'Overvalued'}</text>
			<text class="axis" x={R} y={height - 6} text-anchor="end">Market value →</text>
			<text class="axis" x={L - 8} y={T - 12}>↑ {later ? 'Value a year later' : 'Model value'}</text>
		</svg>
		<canvas bind:this={canvas} style:width="{width}px" style:height="{height}px"></canvas>
		<svg
			class="over"
			{width}
			{height}
			role="img"
			aria-label="{later ? 'Market value a year later' : 'Model value'} against market value for every player"
		>
			{#if selected}{@render mark(selected, true)}{/if}
			{#if hovered && hovered.id !== selected?.id}{@render mark(hovered, false)}{/if}
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<rect
				class="hit"
				x={L}
				y={T}
				width={Math.max(R - L, 0)}
				height={Math.max(B - T, 0)}
				onpointermove={move}
				onpointerleave={() => (hovered = null)}
				onpointerdown={(e) => (pressed = spot(e))}
				onpointerup={release}
				onpointercancel={() => (pressed = null)}
				style:cursor={hovered ? 'pointer' : 'default'}
			/>
		</svg>
		{#if hovered}
			<div
				class="tip"
				style:left="{Math.max(Math.min(pointer.x + 16, width - 224), 0)}px"
				style:top="{Math.max(pointer.y - 76, 4)}px"
			>
				<strong>{hovered.name}</strong>
				<span class="sub">{hovered.sub} · {Math.floor(hovered.age)} · {hovered.club}</span>
				<span class="vals num">
					<i class="ring"></i>{euros(hovered.mv)}
					<i class="dot {verdict(hovered.ratio)}"></i>{euros(hovered.est)}
					{#if hovered.next}<i class="dot next"></i>{euros(hovered.next)}{/if}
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
	.map.fill {
		height: 100%;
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
	.mark .gap,
	.mark .moved {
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
	/* The value a year later is the market's again, so it is chalk, filled in */
	.mark .moved {
		stroke: var(--chalk);
	}
	.mark .next {
		fill: var(--chalk);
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
		width: max-content;
		min-width: 184px;
		max-width: 224px;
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
	.dot.next {
		background: var(--chalk);
	}
</style>
