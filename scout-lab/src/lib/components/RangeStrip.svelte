<script lang="ts">
	import { euros, verdict, type Player } from '#lib/data.ts';
	import { logScale, padLog } from '#lib/scale.ts';

	let { player }: { player: Player } = $props();

	let width = $state(0);
	const H = 50;
	const CY = 22;
	const domain = $derived(
		padLog(Math.min(player.lo, player.mv), Math.max(player.hi, player.mv), 1.3)
	);
	const x = $derived(logScale(domain, [10, width - 10]));
	const v = $derived(verdict(player.ratio));
	const lo = $derived(x(player.lo));
	const hi = $derived(x(player.hi));
	const roomy = $derived(hi - lo > 84);
</script>

<div class="strip" bind:clientWidth={width}>
	{#if width > 0}
		<svg {width} height={H} role="img" aria-label="80% range {euros(player.lo)} to {euros(player.hi)}">
			<rect class="band" x={lo} y={CY - 6} width={Math.max(hi - lo, 2)} height="12" rx="6" />
			<text class="pct" x={lo + 2} y={CY - 12}>80%</text>
			{#if roomy}
				<text class="end num" x={lo} y={H - 2}>{euros(player.lo)}</text>
				<text class="end num" x={hi} y={H - 2} text-anchor="end">{euros(player.hi)}</text>
			{:else}
				<text class="end num" x={(lo + hi) / 2} y={H - 2} text-anchor="middle"
					>{euros(player.lo)} – {euros(player.hi)}</text
				>
			{/if}
			<line class="gap {v}" x1={x(player.mv)} x2={x(player.est)} y1={CY} y2={CY} />
			<circle class="market" cx={x(player.mv)} cy={CY} r="5.5" />
			<circle class="model {v}" cx={x(player.est)} cy={CY} r="6.5" />
		</svg>
	{/if}
</div>

<style>
	.strip {
		width: 100%;
		height: 50px;
	}
	.band {
		fill: var(--chalk);
		opacity: 0.13;
	}
	.pct,
	.end {
		fill: var(--ink-3);
		font-size: 11px;
	}
	.pct {
		font-weight: 600;
		letter-spacing: 0.06em;
	}
	.gap {
		stroke-width: 2;
	}
	.gap.up {
		stroke: var(--up);
	}
	.gap.down {
		stroke: var(--down);
	}
	.market {
		fill: var(--surface);
		stroke: var(--chalk);
		stroke-width: 2;
	}
	.model {
		stroke: var(--surface);
		stroke-width: 2;
	}
	.model.up {
		fill: var(--up);
	}
	.model.down {
		fill: var(--down);
	}
</style>
