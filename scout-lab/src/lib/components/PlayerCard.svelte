<script lang="ts">
	import { euros, loadDetails, times, verdict, type Detail, type Lab, type Player } from '#lib/data.ts';
	import Arrow from './Arrow.svelte';
	import Drivers from './Drivers.svelte';
	import History from './History.svelte';
	import PlayerRow from './PlayerRow.svelte';
	import RangeStrip from './RangeStrip.svelte';

	type Props = { player: Player; lab: Lab; onselect: (p: Player) => void };
	let { player, lab, onselect }: Props = $props();

	let all = $state<Record<string, Detail> | null>(null);
	$effect(() => {
		loadDetails().then((d) => (all = d));
	});
	const detail = $derived(all?.[player.id]);
	const similar = $derived(
		(detail?.s ?? []).map((id) => lab.byId.get(id)).filter((p): p is Player => !!p)
	);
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

<article class="card player">
	<header>
		<h2>{player.name}</h2>
		<img
			class="player-photo"
			src={player.photo}
			alt=""
			aria-hidden="true"
			loading="lazy"
			decoding="async"
			onerror={hideBrokenImage}
		/>
		<div class="meta">
			<div class="bio">
				<span class="pos">{player.sub || player.pos}</span>
				<span>Age {Math.floor(player.age)}</span>
			</div>
			<div class="affiliations">
				<div class="affiliation-line">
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
				<div class="affiliation-line nationalities">
					{#each nationalities as nationality, index (nationality.name)}
						{#if index > 0}<span class="dot" aria-hidden="true">·</span>{/if}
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
			</div>
		</div>
		<dl class="stats num">
			<div><dt>Min</dt><dd>{player.min.toLocaleString('en')}</dd></div>
			<div><dt>G</dt><dd>{player.g}</dd></div>
			<div><dt>A</dt><dd>{player.a}</dd></div>
		</dl>
	</header>

	<div class="values">
		<div class="value">
			<span class="key"><i class="ring"></i>Market</span>
			<strong>{euros(player.mv)}</strong>
		</div>
		<div class="value">
			<span class="key"><i class="disc {v}"></i>Model</span>
			<strong>{euros(player.est)}</strong>
		</div>
		<div class="value ratio">
			<strong class="num"><Arrow dir={v} />{times(player.ratio)}</strong>
		</div>
	</div>
	<RangeStrip {player} />

	{#if detail}
		<section class="block">
			<Drivers {player} effects={detail.r} meta={lab.meta} />
		</section>
		{#if detail.h.length > 1}
			<section class="block">
				<History history={detail.h} />
			</section>
		{/if}
		{#if similar.length}
			<section class="block">
				<h3 class="label">Similar, cheaper</h3>
				<div class="similar">
					{#each similar as p (p.id)}
						<PlayerRow player={p} {onselect} />
					{/each}
				</div>
			</section>
		{/if}
	{:else}
		<div class="pending" aria-busy="true"></div>
	{/if}
</article>

<style>
	.player {
		padding: 18px 18px 12px;
		display: flex;
		flex-direction: column;
		gap: 14px;
	}
	header {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 42px auto;
		grid-template-areas: 'name photo stats' 'meta meta meta';
		column-gap: 12px;
		row-gap: 7px;
	}
	h2 {
		grid-area: name;
		margin: 0;
		font-size: 22px;
		line-height: 1.2;
		font-weight: 700;
		letter-spacing: -0.01em;
	}
	.player-photo {
		grid-area: photo;
		width: 42px;
		height: 54px;
		margin-top: -3px;
		margin-bottom: -12px;
		border: 1px solid var(--axis);
		border-radius: 8px;
		background: var(--surface-2);
		object-fit: cover;
		object-position: center top;
	}
	.meta {
		grid-area: meta;
		margin: 0;
		color: var(--ink-2);
		font-size: 13px;
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 5px;
	}
	.bio,
	.affiliation-line {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 4px 6px;
	}
	.affiliations {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 4px;
	}
	.bio {
		color: var(--ink-2);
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
		margin-right: 4px;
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
		gap: 14px;
		margin: 0;
		align-self: start;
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
		gap: 22px;
		align-items: flex-end;
	}
	.value {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.value strong {
		font-size: 26px;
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
		font-size: 18px;
		color: var(--ink);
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
	.block {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding-top: 14px;
		border-top: 1px solid var(--line);
	}
	h3 {
		margin: 0;
	}
	.similar {
		margin: 0 -10px;
	}
	.pending {
		height: 240px;
	}
</style>
