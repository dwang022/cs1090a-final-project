// See https://svelte.dev/docs/kit/types#app.d.ts
// for information about these interfaces
declare global {
	namespace App {
		// interface Error {}
		// interface Locals {}
		// interface PageData {}
		interface PageState {
			/** True while the player card is open over the page on a phone */
			sheet?: boolean;
		}
		// interface Platform {}
	}
}

export {};
