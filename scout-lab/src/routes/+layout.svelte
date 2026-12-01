<script lang="ts">
	import '../app.css';
	import { asset, resolve } from '$app/paths';
	import { page } from '$app/state';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const links = [
		{ href: resolve('/'), label: 'Market' },
		{ href: resolve('/xi'), label: 'Best XI' }
	];
	const here = $derived(page.url.pathname.replace(/\/$/, '') || '/');
</script>

<header class="top">
	<a class="brand" href={resolve('/')}>
		<img src={asset('favicon.svg')} alt="" width="26" height="26" />
		<span>Scout Lab</span>
	</a>
	<nav>
		{#each links as link (link.href)}
			<a href={link.href} aria-current={(link.href.replace(/\/$/, '') || '/') === here ? 'page' : undefined}
				>{link.label}</a
			>
		{/each}
	</nav>
	<span class="season num">{data.lab.meta.label}</span>
</header>

<main>
	{@render children()}
</main>

<style>
	.top {
		display: flex;
		align-items: center;
		gap: 28px;
		max-width: 1480px;
		margin: 0 auto;
		padding: 14px 20px;
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		font-weight: 800;
		font-size: 16px;
		letter-spacing: -0.01em;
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
	}
	nav a:hover {
		color: var(--ink);
	}
	nav a[aria-current='page'] {
		color: var(--ink);
		background: var(--surface-2);
	}
	.season {
		margin-left: auto;
		color: var(--ink-3);
		font-weight: 600;
		font-size: 13px;
	}
	main {
		max-width: 1480px;
		margin: 0 auto;
		padding: 0 20px 40px;
	}
	@media (max-width: 560px) {
		.top {
			gap: 12px;
			padding: 12px 16px;
		}
		main {
			padding: 0 16px 32px;
		}
	}
</style>
