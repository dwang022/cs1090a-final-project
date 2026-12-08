<script lang="ts">
	import '../app.css';
	import { goto } from '$app/navigation';
	import { asset, resolve } from '$app/paths';
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import { currency, setCurrency, type Currency } from '#lib/currency.svelte.ts';
	import { seasonLabel, withQuery } from '#lib/data.ts';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();
	const meta = $derived(data.lab.meta);
	const past = $derived(data.lab.historic);

	// Links keep the chosen season
	const keep = $derived(past ? `?s=${meta.season}` : '');
	const links = [
		{ href: resolve('/'), label: 'Market' },
		{ href: resolve('/xi'), label: 'Best XI' }
	];
	const here = $derived(page.url.pathname.replace(/\/$/, '') || '/');

	// The season on its way, so the control answers before its data arrives
	let wanted = $state<number | null>(null);
	const season = $derived(wanted ?? meta.season);
	const seasons = $derived([...meta.seasons].reverse());
	const step = (by: number) => (meta.seasons.includes(season + by) ? season + by : null);

	let calls = 0;
	async function go(to: number | null) {
		if (to === null || to === season) return;
		const call = ++calls;
		wanted = to;
		try {
			await goto(withQuery(page.url, { s: to === meta.latest ? null : to }), {
				replace: true,
				reset: false,
				state: page.state
			});
		} catch {
			// A newer choice replaced this one
		} finally {
			if (call === calls) wanted = null;
		}
	}

	onMount(() => {
		const saved = localStorage.getItem('scout-lab-currency');
		if (saved === 'EUR' || saved === 'USD') setCurrency(saved as Currency);
	});
</script>

<header class="top">
	<a class="brand" href={resolve('/') + keep} aria-label="Scout Lab">
		<img src={asset('favicon.svg')} alt="" width="26" height="26" />
		<span>Scout Lab</span>
	</a>
	<div class="season num" class:past class:busy={wanted !== null}>
		<button class="step" aria-label="Earlier season" disabled={step(-1) === null} onclick={() => go(step(-1))}>
			<svg width="7" height="10" viewBox="0 0 7 10" aria-hidden="true"><path d="M5.5 1 1.5 5l4 4" /></svg>
		</button>
		<select aria-label="Season" value={season} onchange={(e) => go(Number(e.currentTarget.value))}>
			{#each seasons as s (s)}
				<option value={s}>{seasonLabel(s)}</option>
			{/each}
		</select>
		<button class="step" aria-label="Later season" disabled={step(1) === null} onclick={() => go(step(1))}>
			<svg width="7" height="10" viewBox="0 0 7 10" aria-hidden="true"><path d="M1.5 1l4 4-4 4" /></svg>
		</button>
	</div>
	<nav>
		{#each links as link (link.href)}
			<a
				href={link.href + keep}
				aria-current={(link.href.replace(/\/$/, '') || '/') === here ? 'page' : undefined}>{link.label}</a
			>
		{/each}
	</nav>
	<div class="seg currency" role="group" aria-label="Currency">
		<button aria-pressed={currency.code === 'EUR'} onclick={() => setCurrency('EUR')}
			>€<span> EUR</span></button
		>
		<button aria-pressed={currency.code === 'USD'} onclick={() => setCurrency('USD')}
			>$<span> USD</span></button
		>
	</div>
</header>

<main>
	{@render children()}
</main>

<style>
	.top {
		display: flex;
		align-items: center;
		gap: 18px;
		max-width: 1640px;
		height: var(--top);
		margin: 0 auto;
		padding: 0 20px;
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		font-weight: 800;
		font-size: 16px;
		letter-spacing: -0.01em;
		white-space: nowrap;
	}

	/* The season sits by the name, and turns chalk while the site shows a past season */
	.season {
		flex: none;
		display: inline-flex;
		align-items: center;
		height: 32px;
		border: 1px solid var(--line);
		border-radius: 999px;
		background: var(--surface);
		transition:
			background 0.15s ease,
			color 0.15s ease;
	}
	.season.past {
		background: var(--chalk);
		border-color: var(--chalk);
		color: var(--bg);
	}
	.season.busy select {
		opacity: 0.55;
	}
	.season select {
		height: 100%;
		padding: 0 2px;
		border: 0;
		background: transparent;
		appearance: none;
		font-weight: 700;
		font-size: 13px;
		text-align: center;
		text-align-last: center;
		cursor: pointer;
	}
	.step {
		display: grid;
		place-items: center;
		width: 26px;
		height: 100%;
		padding: 0;
		border: 0;
		border-radius: 999px;
		background: transparent;
		cursor: pointer;
	}
	.step:disabled {
		opacity: 0.25;
		cursor: default;
	}
	.step path {
		fill: none;
		stroke: currentColor;
		stroke-width: 1.8;
		stroke-linecap: round;
		stroke-linejoin: round;
	}

	nav {
		display: flex;
		gap: 4px;
	}
	nav a {
		padding: 6px 12px;
		border-radius: 999px;
		color: var(--ink-2);
		font-weight: 600;
		white-space: nowrap;
	}
	nav a[aria-current='page'] {
		color: var(--ink);
		background: var(--surface-2);
	}
	@media (hover: hover) {
		nav a:hover {
			color: var(--ink);
		}
	}
	.currency {
		flex: none;
		margin-left: auto;
	}
	.currency button {
		padding-inline: 9px;
	}
	main {
		max-width: 1640px;
		margin: 0 auto;
		padding: 0 20px;
	}
	@media (pointer: coarse) {
		.season {
			height: 36px;
		}
		.step {
			width: 30px;
		}
		/* Phones zoom into a field whose text is smaller than this */
		.season select {
			font-size: 16px;
		}
	}
	@media (max-width: 560px) {
		.top {
			gap: 8px;
			padding: 0 12px;
		}
		main {
			padding: 0 12px;
		}
		.brand span,
		.currency button span {
			display: none;
		}
		nav {
			gap: 0;
		}
		nav a {
			padding: 6px 9px;
		}
		.currency button {
			padding-inline: 8px;
		}
	}
	@media (max-width: 380px) {
		.step {
			width: 22px;
		}
		nav a {
			padding: 6px 7px;
			font-size: 13px;
		}
	}
</style>
