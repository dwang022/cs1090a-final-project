<script lang="ts">
	import { euros, verdict, type Player } from '#lib/data.ts';
	import { logScale, padLog } from '#lib/scale.ts';

	/** For a past season: where the model pointed, and where the market went one year later */
	let { player }: { player: Player } = $props();

	let width = $state(0);
	const H = 46;
	const SAID = 12;
	const DID = 34;
	const domain = $derived.by(() => {
		const all = [player.mv, player.est, player.next || player.mv];
		return padLog(Math.min(...all), Math.max(...all), 1.3);
	});
	const x = $derived(logScale(domain, [10, width - 38]));
	const v = $derived(verdict(player.ratio));
	const from = $derived(x(player.mv));
	// Whether the market moved the way the model pointed, when it moved at all
	const called = $derived(
		!player.next || player.next === player.mv ? null : player.next > player.mv === player.est >= player.mv
	);
	const label = $derived(
		`Model ${euros(player.est)} against a market value of ${euros(player.mv)}` +
			(player.next ? `, and ${euros(player.next)} a year later` : '')
	);
</script>

<div class="strip" bind:clientWidth={width}>
	{#if width > 0}
		<svg {width} height={H} role="img" aria-label={label}>
			<line class="start" x1={from} x2={from} y1={SAID} y2={DID} />
			<line class="gap {v}" x1={from} x2={x(player.est)} y1={SAID} y2={SAID} />
			<circle class="market" cx={from} cy={SAID} r="5" />
			<circle class="model {v}" cx={x(player.est)} cy={SAID} r="6" />
			{#if player.next}
				<line class="moved" x1={from} x2={x(player.next)} y1={DID} y2={DID} />
				<circle class="market" cx={from} cy={DID} r="5" />
				<circle class="next" cx={x(player.next)} cy={DID} r="6" />
			{:else}
				<circle class="market" cx={from} cy={DID} r="5" />
			{/if}
			{#if called === true}
				<path class="called" d="M{width - 20} {H / 2} l4 4 l8 -9" />
			{:else if called === false}
				<path class="missed" d="M{width - 19} {H / 2 - 5} l10 10 m0 -10 l-10 10" />
			{/if}
		</svg>
	{/if}
</div>

<style>
	.strip {
		width: 100%;
		height: 46px;
	}
	.start {
		stroke: var(--axis);
		stroke-dasharray: 2 3;
	}
	.gap,
	.moved {
		stroke-width: 2;
	}
	.gap.up {
		stroke: var(--up);
	}
	.gap.down {
		stroke: var(--down);
	}
	.moved {
		stroke: var(--chalk);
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
	.next {
		fill: var(--chalk);
		stroke: var(--surface);
		stroke-width: 2;
	}
	.called,
	.missed {
		fill: none;
		stroke-width: 2;
		stroke-linecap: round;
		stroke-linejoin: round;
	}
	.called {
		stroke: var(--ink);
	}
	.missed {
		stroke: var(--ink-3);
	}
</style>
