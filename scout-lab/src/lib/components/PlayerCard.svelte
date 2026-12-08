<script module lang="ts">
	type Tab = 'why' | 'history' | 'similar';
	const TABS: [Tab, string][] = [
		['why', 'Why'],
		['history', 'History'],
		['similar', 'Similar']
	];
	// Shared by every card, so the open tab stays put from one player to the next
	const view = $state<{ tab: Tab }>({ tab: 'why' });
</script>

<script lang="ts">
	import {
		euros,
		loadDetails,
		loadHistory,
		times,
		verdict,
		type Details,
		type Lab,
		type Player,
		type Seasons
	} from '#lib/data.ts';
	import Arrow from './Arrow.svelte';
	import Drivers from './Drivers.svelte';
	import History from './History.svelte';
	import Outcome from './Outcome.svelte';
	import PlayerRow from './PlayerRow.svelte';
	import RangeStrip from './RangeStrip.svelte';

	type Props = {
		player: Player;
		lab: Lab;
		onselect: (p: Player) => void;
		/** Called with a season chosen on the history chart */
		onseason?: (season: number) => void;
		/** Called by the close button, which only shows when this is given */
		onclose?: () => void;
		/** Show the breakdown, the history and the alternatives one at a time, to stay short */
		tabbed?: boolean;
		/** Drop the frame, for a card that sits inside another panel */
		bare?: boolean;
	};
	let { player, lab, onselect, onseason, onclose, tabbed = false, bare = false }: Props = $props();

	// Kept with the season they belong to, so a new season never reads the old one's rows
	let loaded = $state.raw<{ lab: Lab; details: Details } | null>(null);
	let careers = $state.raw<Record<string, Seasons> | null>(null);
	$effect(() => {
		const season = lab;
		loadDetails(season).then((details) => (loaded = { lab: season, details }));
	});
	$effect(() => {
		loadHistory().then((all) => (careers = all));
	});
	const details = $derived(loaded?.lab === lab ? loaded.details : null);
	const effects = $derived(details?.r[player.i]?.map((part) => part / 1000));
	const similar = $derived((details?.s[player.i] ?? []).map((i) => lab.players[i]));
	const history = $derived(careers?.[player.id] ?? []);

	const v = $derived(verdict(player.ratio));
	const nationalities = $derived.by(() => {
		const seen = new Set<string>();
		return player.nat.flatMap((name, index) => {
			const key = name.trim().toLocaleLowerCase();
			if (!key || seen.has(key)) return [];
			seen.add(key);
			return [{ name: name.trim(), code: player.natCode[index] }];
		});
	});
	const hideBrokenImage = (event: Event) => {
		(event.currentTarget as HTMLImageElement).hidden = true;
	};
</script>

{#snippet why()}
	{#if effects}
		<Drivers {player} {effects} meta={lab.meta} row={tabbed ? 22 : 24} />
	{/if}
{/snippet}

{#snippet past(height: number)}
	{#if history.length > 1}
		<History {history} {height} current={lab.meta.season} onpick={onseason} />
	{:else}
		<p class="none">—</p>
	{/if}
{/snippet}

{#snippet alike()}
	<div class="similar">
		{#each similar as p (p.id)}
			<PlayerRow player={p} {onselect} />
		{:else}
			<p class="none">—</p>
		{/each}
	</div>
{/snippet}

<article class="player" class:card={!bare} class:bare class:tabbed>
	<header class:closable={!!onclose}>
		<img
			class="player-photo"
			src={player.photo}
			alt=""
			aria-hidden="true"
			loading="lazy"
			decoding="async"
			onerror={hideBrokenImage}
		/>
		<h2 title={player.name}>{player.name}</h2>
		{#if onclose}
			<button class="close" aria-label="Close" onclick={onclose}>
				<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1 1l8 8M9 1 1 9" /></svg>
			</button>
		{/if}
		<div class="who">
			<div class="line">
				<span class="pos">{player.sub || player.pos}</span>
				<span>Age {Math.floor(player.age)}</span>
				{#each nationalities as nationality (nationality.name)}
					<span class="identity">
						<img
							class="flag"
							src={`https://flagcdn.com/${nationality.code}.svg`}
							alt=""
							aria-hidden="true"
							loading="lazy"
							decoding="async"
							onerror={hideBrokenImage}
						/>
						{nationality.name}
					</span>
				{/each}
			</div>
			<div class="line">
				<span class="identity">
					<img
						class="club-logo"
						src={`https://tmssl.akamaized.net/images/wappen/small/${player.clubId}.png`}
						alt=""
						aria-hidden="true"
						loading="lazy"
						decoding="async"
						onerror={hideBrokenImage}
					/>
					{player.club}
				</span>
				<span class="dot" aria-hidden="true">·</span>
				<span>{player.league}</span>
			</div>
		</div>
		<dl class="stats num">
			<div><dt>Min</dt><dd>{player.min.toLocaleString('en')}</dd></div>
			<div><dt>G</dt><dd>{player.g}</dd></div>
			<div><dt>A</dt><dd>{player.a}</dd></div>
		</dl>
	</header>

	<div class="values num">
		<div class="value">
			<span class="key"><i class="ring"></i>Market</span>
			<strong>{euros(player.mv)}</strong>
		</div>
		<div class="value">
			<span class="key"><i class="disc {v}"></i>Model</span>
			<strong>{euros(player.est)}</strong>
		</div>
		{#if lab.historic}
			<div class="value">
				<span class="key"><i class="disc next"></i>Year later</span>
				<strong>{player.next ? euros(player.next) : '—'}</strong>
			</div>
		{/if}
		<div class="value ratio">
			<strong><Arrow dir={v} />{times(player.ratio)}</strong>
		</div>
	</div>
	{#if lab.historic}
		<Outcome {player} />
	{:else if player.hi}
		<RangeStrip {player} />
	{/if}

	{#if !details}
		<div class="pending" aria-busy="true"></div>
	{:else if tabbed}
		<div class="seg tabs" role="group" aria-label="Details">
			{#each TABS as [tab, name] (tab)}
				<button aria-pressed={view.tab === tab} onclick={() => (view.tab = tab)}>{name}</button>
			{/each}
		</div>
		<div class="panel">
			{#if view.tab === 'why'}
				{@render why()}
			{:else if view.tab === 'history'}
				{@render past(200)}
			{:else}
				{@render alike()}
			{/if}
		</div>
	{:else}
		<section class="block">{@render why()}</section>
		{#if history.length > 1}
			<section class="block">{@render past(150)}</section>
		{/if}
		{#if similar.length}
			<section class="block">
				<h3 class="label">Similar, cheaper</h3>
				{@render alike()}
			</section>
		{/if}
	{/if}
</article>

<style>
	.player {
		padding: 14px 16px 12px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.player.bare {
		padding: 0;
	}
	/* The name runs the full width, and the season's numbers sit beside the lines under it */
	header {
		display: grid;
		grid-template-columns: 44px minmax(0, 1fr) auto;
		grid-template-areas: 'photo name name' 'photo who stats';
		column-gap: 12px;
		row-gap: 3px;
		align-items: start;
	}
	header.closable {
		grid-template-areas: 'photo name close' 'photo who stats';
	}
	.close {
		grid-area: close;
		justify-self: end;
		display: grid;
		place-items: center;
		width: 24px;
		height: 24px;
		margin: -2px -4px 0 0;
		padding: 0;
		border: 0;
		border-radius: 50%;
		background: transparent;
		cursor: pointer;
	}
	.close path {
		fill: none;
		stroke: var(--ink-2);
		stroke-width: 1.6;
		stroke-linecap: round;
	}
	@media (hover: hover) {
		.close:hover {
			background: var(--surface-2);
		}
		.close:hover path {
			stroke: var(--ink);
		}
	}
	.player-photo {
		grid-area: photo;
		width: 44px;
		height: 56px;
		border: 1px solid var(--axis);
		border-radius: 8px;
		background: var(--surface-2);
		object-fit: cover;
		object-position: center top;
	}
	.who {
		grid-area: who;
		display: flex;
		flex-direction: column;
		gap: 3px;
		min-width: 0;
	}
	h2 {
		grid-area: name;
		margin: 0;
		font-size: 19px;
		line-height: 1.2;
		font-weight: 700;
		letter-spacing: -0.01em;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.line {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 2px 7px;
		color: var(--ink-2);
		font-size: 13px;
	}
	.identity {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		min-width: 0;
	}
	.club-logo,
	.flag {
		flex: 0 0 auto;
		object-fit: contain;
	}
	.club-logo {
		width: 16px;
		height: 16px;
	}
	.flag {
		width: 16px;
		height: 11px;
		border-radius: 1px;
		box-shadow: 0 0 0 1px rgb(255 255 255 / 0.12);
	}
	.dot {
		color: var(--ink-3);
	}
	.pos {
		display: inline-block;
		padding: 0 6px;
		border: 1px solid var(--axis);
		border-radius: 4px;
		font-size: 11px;
		font-weight: 700;
		letter-spacing: 0.06em;
		color: var(--ink);
	}
	.stats {
		grid-area: stats;
		display: flex;
		gap: 12px;
		margin: 0;
	}
	.stats div {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
	}
	.stats dt {
		font-size: 10px;
		font-weight: 600;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--ink-3);
	}
	.stats dd {
		margin: 0;
		font-weight: 600;
		font-size: 15px;
	}
	.values {
		display: flex;
		gap: 18px;
		align-items: flex-end;
	}
	.value {
		display: flex;
		flex-direction: column;
		gap: 1px;
	}
	.value strong {
		font-size: 23px;
		font-weight: 700;
		line-height: 1.1;
	}
	.value.ratio {
		margin-left: auto;
	}
	.value.ratio strong {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		font-size: 17px;
		color: var(--ink);
	}
	.key {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		color: var(--ink-2);
		white-space: nowrap;
	}
	.ring,
	.disc {
		display: inline-block;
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
	/* A later market value is chalk like the ring, filled in */
	.disc.next {
		background: var(--chalk);
	}
	.tabs {
		align-self: stretch;
	}
	.tabs button {
		flex: 1 1 0;
	}
	/* As tall as the breakdown, so the card keeps its size from tab to tab */
	.player.tabbed {
		gap: 10px;
	}
	.panel {
		min-height: 220px;
	}
	.block {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding-top: 12px;
		border-top: 1px solid var(--line);
	}
	h3 {
		margin: 0;
	}
	.similar {
		margin: 0 -10px;
	}
	.similar :global(.row) {
		padding-block: 3px;
	}
	.none {
		margin: 0;
		padding: 24px 0;
		color: var(--ink-3);
		text-align: center;
	}
	.pending {
		height: 280px;
	}
</style>
