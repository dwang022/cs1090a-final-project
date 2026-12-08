<script lang="ts">
	import { euros, times, verdict, type Meta, type Player } from '#lib/data.ts';
	import { logScale, padLog } from '#lib/scale.ts';

	/** row is the height of one line of the waterfall */
	type Props = { player: Player; effects: number[]; meta: Meta; row?: number };
	let { player, effects, meta, row: ROW = 24 }: Props = $props();

	/** Log10 euros to whole thousands of euros */
	const k = (log: number) => 10 ** (log - 3);

	// A waterfall from the average player to this player's estimate, biggest effect first
	const steps = $derived.by(() => {
		const items = meta.themes
			.map((name, i) => ({ name, v: effects[i] }))
			.sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
		let at = meta.base;
		return items.map((it) => {
			const from = at;
			at += it.v;
			return { ...it, from, to: at };
		});
	});

	let width = $state(0);
	const LABEL = 76;
	const VALUE = 54;
	const H = $derived((steps.length + 2) * ROW);
	const domain = $derived.by(() => {
		const all = [meta.base, ...steps.map((s) => s.to)].map(k);
		return padLog(Math.min(...all), Math.max(...all), 1.15);
	});
	const x = $derived(logScale(domain, [LABEL + 6, width - VALUE - 6]));
	const yOf = (i: number) => i * ROW + ROW / 2;
	const last = $derived(steps.length + 1);
</script>

<div class="drivers" bind:clientWidth={width} style:height="{H}px">
	{#if width > 0}
		<svg {width} height={H} role="img" aria-label="What moves the model value for {player.name}">
			<text class="theme" x="0" y={yOf(0) + 4}>Average</text>
			<circle class="start" cx={x(k(meta.base))} cy={yOf(0)} r="4.5" />
			<text class="value num" x={width} y={yOf(0) + 4} text-anchor="end">{euros(k(meta.base))}</text>

			{#each steps as s, i (s.name)}
				{@const row = i + 1}
				{@const a = x(k(Math.min(s.from, s.to)))}
				{@const b = x(k(Math.max(s.from, s.to)))}
				<line class="link" x1={x(k(s.from))} x2={x(k(s.from))} y1={yOf(row - 1)} y2={yOf(row)} />
				<text class="theme" x="0" y={yOf(row) + 4}>{s.name}</text>
				<rect
					class="bar {s.v >= 0 ? 'up' : 'down'}"
					x={a}
					y={yOf(row) - 5}
					width={Math.max(b - a, 2)}
					height="10"
					rx="3"
				/>
				<text class="value num" x={width} y={yOf(row) + 4} text-anchor="end">{times(10 ** s.v)}</text>
			{/each}

			<line
				class="link"
				x1={x(player.est)}
				x2={x(player.est)}
				y1={yOf(last - 1)}
				y2={yOf(last)}
			/>
			<text class="theme strong" x="0" y={yOf(last) + 4}>Model</text>
			<circle class="end {verdict(player.ratio)}" cx={x(player.est)} cy={yOf(last)} r="6" />
			<text class="value strong num" x={width} y={yOf(last) + 4} text-anchor="end"
				>{euros(player.est)}</text
			>
		</svg>
	{/if}
</div>

<style>
	.drivers {
		width: 100%;
	}
	.theme {
		fill: var(--ink-2);
		font-size: 12px;
	}
	.value {
		fill: var(--ink-2);
		font-size: 12px;
	}
	.strong {
		fill: var(--ink);
		font-weight: 600;
	}
	.link {
		stroke: var(--axis);
		stroke-width: 1;
	}
	.bar.up,
	.end.up {
		fill: var(--up);
	}
	.bar.down,
	.end.down {
		fill: var(--down);
	}
	.start {
		fill: var(--neutral);
		stroke: var(--surface);
		stroke-width: 2;
	}
	.end {
		stroke: var(--surface);
		stroke-width: 2;
	}
</style>
