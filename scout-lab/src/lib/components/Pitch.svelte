<script lang="ts">
	import { euros, verdict, type Player } from '#lib/data.ts';

	type Props = { team: Player[]; selected?: number | null; onselect: (p: Player) => void };
	let { team, selected = null, onselect }: Props = $props();

	// Sideways on wide screens, attacking to the right, and upright on phones
	let width = $state(0);
	const wide = $derived(width >= 520);

	// A 4-3-3 attacking upwards, in percent of the upright pitch
	const SPOTS: Record<string, [number, number][]> = {
		GK: [[50, 90]],
		LB: [[14, 70]],
		CB: [
			[37, 75],
			[63, 75]
		],
		RB: [[86, 70]],
		MID: [
			[22, 48],
			[50, 53],
			[78, 48]
		],
		W: [
			[16, 29],
			[84, 29]
		],
		ST: [[50, 23]]
	};
	const SLOT: Record<string, string> = {
		GK: 'GK', CB: 'CB', LB: 'LB', RB: 'RB', DM: 'MID', CM: 'MID', AM: 'MID', LM: 'MID', RM: 'MID',
		LW: 'W', RW: 'W', CF: 'ST', SS: 'ST'
	};
	// Left-sided players go left and right-sided players go right
	const SIDE: Record<string, number> = { LM: 0, LW: 0, DM: 1, CM: 1, AM: 1, RM: 2, RW: 2 };

	const placed = $derived.by(() => {
		const out: { p: Player; x: number; y: number }[] = [];
		for (const [slot, spots] of Object.entries(SPOTS)) {
			const players = team
				.filter((p) => SLOT[p.sub] === slot)
				.sort((a, b) => (SIDE[a.sub] ?? 1) - (SIDE[b.sub] ?? 1));
			players.forEach((p, i) => {
				const [x, y] = spots[Math.min(i, spots.length - 1)];
				out.push({ p, x, y });
			});
		}
		return out;
	});

	const ARC = 7.31;

	// Surnames as on a team sheet, keeping particles such as De, van or dos
	const PARTICLES = new Set(['de', 'da', 'di', 'do', 'dos', 'das', 'del', 'della', 'van', 'von', 'der', 'den', 'ten', 'le', 'la', 'el', 'al', 'mac', 'st.']);
	function surname(name: string): string {
		const parts = name.split(' ');
		let i = parts.length - 1;
		while (i > 1 && PARTICLES.has(parts[i - 1].toLowerCase())) i -= 1;
		return parts.length > 1 ? parts.slice(i).join(' ') : name;
	}
</script>

<div class="frame" bind:clientWidth={width}>
<div class="pitch" class:wide>
	<svg viewBox={wide ? '0 0 105 68' : '0 0 68 105'} aria-hidden="true">
		<!-- The upright drawing, turned a quarter so the attack runs to the right -->
		<g transform={wide ? 'matrix(0 1 -1 0 105 0)' : undefined}>
		{#each Array(12) as _, i (i)}
			<rect class="stripe" class:alt={i % 2 === 1} x="0" y={(i * 105) / 12} width="68" height={105 / 12 + 0.05} />
		{/each}
		<g class="chalk">
			<rect x="0.6" y="0.6" width="66.8" height="103.8" />
			<line x1="0.6" x2="67.4" y1="52.5" y2="52.5" />
			<circle cx="34" cy="52.5" r="9.15" />
			<circle class="spot" cx="34" cy="52.5" r="0.45" />
			<rect x="13.84" y="0.6" width="40.32" height="15.9" />
			<rect x="24.84" y="0.6" width="18.32" height="4.9" />
			<circle class="spot" cx="34" cy="11" r="0.45" />
			<path d="M{34 - ARC},16.5 A9.15,9.15 0 0 0 {34 + ARC},16.5" />
			<rect x="13.84" y="88.5" width="40.32" height="15.9" />
			<rect x="24.84" y="99.5" width="18.32" height="4.9" />
			<circle class="spot" cx="34" cy="94" r="0.45" />
			<path d="M{34 - ARC},88.5 A9.15,9.15 0 0 1 {34 + ARC},88.5" />
		</g>
		</g>
	</svg>

	{#each placed as { p, x, y } (p.id)}
		<button
			class="token"
			style:left="{wide ? 100 - y : x}%"
			style:top="{wide ? x : y}%"
			aria-pressed={selected === p.id}
			onclick={() => onselect(p)}
		>
			<span class="disc {verdict(p.ratio)}">{p.sub}</span>
			<span class="name" title={p.name}>{surname(p.name)}</span>
			<span class="price num">{euros(p.mv)}</span>
		</button>
	{/each}
</div>
</div>

<style>
	.frame {
		width: 100%;
	}
	.pitch {
		position: relative;
		width: 100%;
		aspect-ratio: 68 / 105;
		border-radius: var(--radius);
		overflow: hidden;
	}
	/* Never taller than the window, so the whole XI fits on a laptop screen */
	.pitch.wide {
		aspect-ratio: 105 / 68;
		width: min(100%, var(--pitch-width, 100%));
		min-width: 520px;
		margin: 0 auto;
	}
	svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
	}
	.stripe {
		fill: #0c1f16;
	}
	.stripe.alt {
		fill: #0e2419;
	}
	.chalk {
		fill: none;
		stroke: var(--chalk);
		stroke-opacity: 0.22;
		stroke-width: 0.3;
	}
	.chalk .spot {
		fill: var(--chalk);
		fill-opacity: 0.3;
		stroke: none;
	}
	.token {
		position: absolute;
		transform: translate(-50%, -18px);
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1px;
		width: 104px;
		padding: 0;
		border: 0;
		background: transparent;
		cursor: pointer;
		transition:
			left 0.35s ease,
			top 0.35s ease;
	}
	.disc {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		border-radius: 50%;
		font-size: 11px;
		font-weight: 800;
		letter-spacing: 0.04em;
		color: #07100c;
		box-shadow:
			0 0 0 2px var(--bg),
			0 4px 12px rgb(0 0 0 / 0.4);
		transition: box-shadow 0.15s ease;
	}
	.disc.up {
		background: var(--up);
	}
	.disc.down {
		background: var(--down);
	}
	.token:hover .disc,
	.token[aria-pressed='true'] .disc {
		box-shadow:
			0 0 0 2px var(--bg),
			0 0 0 4px var(--chalk);
	}
	.name {
		margin-top: 5px;
		max-width: 100%;
		font-size: 12px;
		font-weight: 600;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		text-shadow: 0 1px 3px rgb(0 0 0 / 0.8);
	}
	.price {
		font-size: 11px;
		color: var(--ink-2);
		text-shadow: 0 1px 3px rgb(0 0 0 / 0.8);
	}
	@media (max-width: 520px) {
		.token {
			width: 76px;
			transform: translate(-50%, -14px);
		}
		.disc {
			width: 28px;
			height: 28px;
			font-size: 10px;
		}
		.name {
			font-size: 11px;
		}
	}
</style>
