<script lang="ts">
	import { euros, verdict, type Player } from '#lib/data.ts';

	type Props = { player: Player; selected?: boolean; onselect: (p: Player) => void };
	let { player, selected = false, onselect }: Props = $props();
</script>

<button class="row" aria-pressed={selected} onclick={() => onselect(player)}>
	<span class="who">
		<span class="name">{player.name}</span>
		<span class="meta">{player.sub} · {Math.floor(player.age)} · {player.club}</span>
	</span>
	<span class="v market num"><i class="ring"></i>{euros(player.mv)}</span>
	<span class="v model num"><i class="disc {verdict(player.ratio)}"></i>{euros(player.est)}</span>
</button>

<style>
	.row {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 62px 66px;
		align-items: center;
		gap: 6px;
		width: 100%;
		padding: 8px 10px;
		border: 0;
		border-radius: 8px;
		background: transparent;
		text-align: left;
		cursor: pointer;
	}
	/* Only where a pointer can hover, so a row never stays lit after a tap */
	@media (hover: hover) {
		.row:hover {
			background: var(--surface-2);
		}
	}
	.row[aria-pressed='true'] {
		background: var(--surface-2);
		box-shadow: inset 2px 0 0 var(--chalk);
	}
	.who {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.name,
	.meta {
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.name {
		font-weight: 600;
	}
	.meta {
		font-size: 12px;
		color: var(--ink-3);
	}
	.v {
		display: inline-flex;
		align-items: center;
		justify-content: flex-end;
		gap: 5px;
		font-size: 13px;
	}
	.market {
		color: var(--ink-2);
	}
	.model {
		font-weight: 600;
	}
	.ring,
	.disc {
		flex: none;
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}
	.ring {
		border: 1.5px solid var(--chalk);
	}
	.disc.up {
		background: var(--up);
	}
	.disc.down {
		background: var(--down);
	}
</style>
