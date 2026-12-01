<script lang="ts">
	/** A small triangle in the up or down color, the mark that sits beside a ratio */
	let { dir }: { dir: 'up' | 'down' } = $props();
</script>

<svg class="arrow {dir}" width="8" height="8" viewBox="0 0 8 8" aria-hidden="true">
	{#if dir === 'up'}
		<path d="M4 0.5 L7.6 7 L0.4 7 Z" />
	{:else}
		<path d="M4 7.5 L7.6 1 L0.4 1 Z" />
	{/if}
</svg>

<style>
	.arrow {
		flex: none;
	}
	.up path {
		fill: var(--up);
	}
	.down path {
		fill: var(--down);
	}
</style>
