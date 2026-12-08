<script lang="ts">
	import type { Snippet } from 'svelte';

	/** A panel that slides up over the page on a phone */
	let { label, onclose, children }: { label: string; onclose: () => void; children: Snippet } = $props();

	// The page behind stays where it is while the panel is open
	$effect(() => {
		const root = document.documentElement;
		const before = root.style.overflow;
		root.style.overflow = 'hidden';
		return () => {
			root.style.overflow = before;
		};
	});
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="shade" onclick={onclose}></div>
<div class="sheet" role="dialog" aria-modal="true" aria-label={label}>
	<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
	<div class="bar" onclick={onclose}>
		<span class="handle"></span>
		<button class="close" aria-label="Close">
			<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M1.5 1.5l9 9M10.5 1.5l-9 9" /></svg>
		</button>
	</div>
	<div class="body">
		{@render children()}
	</div>
</div>

<style>
	.shade {
		position: fixed;
		inset: 0;
		z-index: 20;
		background: rgb(0 0 0 / 0.6);
		animation: fade 0.18s ease;
	}
	.sheet {
		position: fixed;
		left: 0;
		right: 0;
		bottom: 0;
		z-index: 21;
		display: flex;
		flex-direction: column;
		/* No wider than a phone, so it stays a card on a tablet held upright */
		max-width: 560px;
		margin: 0 auto;
		max-height: 90dvh;
		background: var(--surface);
		border-top: 1px solid var(--axis);
		border-radius: 16px 16px 0 0;
		box-shadow: 0 -12px 40px rgb(0 0 0 / 0.5);
		animation: rise 0.2s ease;
	}
	.bar {
		position: relative;
		flex: none;
		height: 42px;
	}
	.handle {
		position: absolute;
		left: 50%;
		top: 9px;
		width: 40px;
		height: 4px;
		margin-left: -20px;
		border-radius: 2px;
		background: var(--axis);
	}
	.close {
		position: absolute;
		right: 10px;
		top: 6px;
		display: grid;
		place-items: center;
		width: 32px;
		height: 32px;
		padding: 0;
		border: 1px solid var(--line);
		border-radius: 50%;
		background: var(--surface-2);
		cursor: pointer;
	}
	.close path {
		fill: none;
		stroke: var(--ink);
		stroke-width: 1.8;
		stroke-linecap: round;
	}
	.body {
		min-height: 0;
		overflow-y: auto;
		overscroll-behavior: contain;
		padding: 2px 16px calc(20px + env(safe-area-inset-bottom));
	}
	@keyframes rise {
		from {
			transform: translateY(24px);
			opacity: 0;
		}
	}
	@keyframes fade {
		from {
			opacity: 0;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.shade,
		.sheet {
			animation: none;
		}
	}
</style>
